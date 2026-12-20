import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import wmi
from core.PhysicalDriveIO import PhysicalDriveIO
from core.USBEngine import USBEngine
from core.MetadataManager import MetadataManager
from core.HiddenZoneFS import HiddenZoneFS
import pythoncom
import threading
import time
import subprocess
import os

class USBSecretApp:
    def __init__(self, root):
        self.root = root
        self.root.title("USB Hidden Zone Manager")
        self.root.geometry("900x650")
        self.engine = None
        self.setup_ui()
        self.scan_usbs()
    
    def setup_ui(self):
        # 1. Top Panel
        top = ttk.LabelFrame(self.root, text=" 1. Thiết bị ")
        top.pack(fill="x", padx=10, pady=5)
        self.usb_combo = ttk.Combobox(top, state="readonly")
        self.usb_combo.pack(side="left", padx=10, pady=10, expand=True, fill="x")
        ttk.Button(top, text="Quét lại", command=self.scan_usbs).pack(side="left", padx=5)
        ttk.Button(top, text="Kết nối", command=self.connect_usb).pack(side="left", padx=5)

        # 2. Main View
        mid = ttk.LabelFrame(self.root, text=" 2. Cấu trúc lưu trữ & File ẩn ")
        mid.pack(fill="both", expand=True, padx=10, pady=5)
        cols = ("type", "name", "size", "info")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings")
        self.tree.heading("type", text="Loại"); self.tree.column("type", width=100)
        self.tree.heading("name", text="Tên vùng/File"); self.tree.column("name", width=300)
        self.tree.heading("size", text="Dung lượng"); self.tree.column("size", width=120)
        self.tree.heading("info", text="Trạng thái"); self.tree.column("info", width=250)
        self.tree.pack(fill="both", expand=True, padx=5, pady=5)
        self.tree.bind("<<TreeviewSelect>>", self.on_selection)

        # 3. Control Panel
        bot = ttk.LabelFrame(self.root, text=" 3. Thao tác ")
        bot.pack(fill="x", padx=10, pady=5)
        self.btn_create = ttk.Button(bot, text="Tạo Vùng Ẩn", command=self.ui_create_zone, state="disabled")
        self.btn_create.pack(side="left", padx=10, pady=10)
        self.btn_write = ttk.Button(bot, text="Giấu File", command=self.ui_write_file, state="disabled")
        self.btn_write.pack(side="left", padx=10, pady=10)
        self.btn_read = ttk.Button(bot, text="Lấy File", command=self.ui_read_file, state="disabled")
        self.btn_read.pack(side="left", padx=10, pady=10)

    def scan_usbs(self):
        c = wmi.WMI()
        self.usb_list = [f"Disk {d.Index}: {d.Caption}" for d in c.Win32_DiskDrive() if "USB" in d.InterfaceType or "Removable" in str(d.MediaType)]
        self.usb_combo['values'] = self.usb_list
        if self.usb_list: self.usb_combo.current(0)

    def connect_usb(self):
        sel = self.usb_combo.get()
        if not sel: return
        idx = int(sel.split(":")[0].replace("Disk ", ""))
        self.engine = USBEngine(idx)
        self.refresh_tree()

    def refresh_tree(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        if not self.engine: return
        
        total, boundary, parts = self.engine.get_layout()
        meta_off = MetadataManager.get_metadata_offset(total)
        
        # Đọc Metadata từ cuối ổ
        raw_meta = PhysicalDriveIO.read_raw(self.engine.path, meta_off, MetadataManager.SIZE)
        zones = MetadataManager.unpack_metadata(raw_meta)
        
        # Hiển thị Visible
        for p in parts:
            self.tree.insert("", "end", values=("VISIBLE", f"Phân vùng {p['label']}", f"{p['size']/1e9:.2f} GB", "Sẵn sàng shrink"), tags=('vis',))
        
        # Hiển thị Hidden & Files
        used_hidden = 0
        for z in zones:
            z_id = self.tree.insert("", "end", values=("HIDDEN", z['name'], f"{z['size_bytes']/1e6:.1f} MB", "Vùng ẩn an toàn"), tags=('hid',))
            used_hidden += z['size_bytes']
            fs = HiddenZoneFS(self.engine.path, z)
            for f in fs.list_files():
                self.tree.insert(z_id, "end", values=("FILE", f"  ↳ {f['name']}", f"{f['size']/1024:.1f} KB", "Dữ liệu ẩn"))

        # Hiển thị Unallocated (Vùng trống giữa boundary và Metadata)
        free = meta_off - boundary - used_hidden
        if free > 1e6:
            self.tree.insert("", "end", values=("FREE", "Vùng trống", f"{free/1e6:.1f} MB", "Có thể tạo vùng ẩn"), tags=('free',))
        
        self.tree.tag_configure('hid', foreground='green', font=('Arial', 9, 'bold'))
        self.tree.tag_configure('free', foreground='blue')    

    def on_selection(self, event):
        sel = self.tree.focus()
        if not sel: return
        v = self.tree.item(sel)['values']
        self.btn_create.config(state="normal" if v[0] in ["VISIBLE", "FREE"] else "disabled")
        self.btn_write.config(state="normal" if v[0] == "HIDDEN" else "disabled")
        self.btn_read.config(state="normal" if v[0] == "FILE" else "disabled")

    def ui_create_zone(self):
        sel = self.tree.focus()
        v = self.tree.item(sel)['values']

        name = simpledialog.askstring("Vùng ẩn", "Tên vùng ẩn:")
        size_mb = simpledialog.askinteger("Dung lượng", "Dung lượng (MB):")
        if not name or not size_mb: return

        def task():
            pythoncom.CoInitialize()
            try:
                if v[0] == "VISIBLE":
                    self.root.after(0, lambda: self.btn_create.config(text="Đang thu nhỏ đĩa...", state="disabled"))
                    success_shrink = self.execute_shrink(v[1], size_mb)
                    if not success_shrink:
                        self.root.after(0, lambda: messagebox.showerror("Lỗi", "Không thể thu nhỏ phân vùng. Có thể đĩa đang bận hoặc file hệ thống không cho phép."))
                        return
                    time.sleep(2) # Chờ Windows cập nhật layout

                #Tính Gap va ghi Metadata
                # Logic Gap Filling & Register Metadata
                total, boundary, _ = self.engine.get_layout()
                meta_off = MetadataManager.get_metadata_offset(total)
                raw_meta = PhysicalDriveIO.read_raw(self.engine.path, meta_off, MetadataManager.SIZE)
                zones = MetadataManager.unpack_metadata(raw_meta)

                # Tìm chỗ trống
                ALIGN = 1024*1024
                occupied = [(0, boundary + ALIGN)]
                for z in zones: occupied.append((z['start_offset'], z['start_offset'] + z['size_bytes']))
                occupied.append((meta_off, total))
                occupied.sort()

                start_at = None
                size_b = size_mb * 1024 * 1024
                for i in range(len(occupied)):
                    cur_end = ((occupied[i][1] + ALIGN - 1) // ALIGN) * ALIGN
                    next_s = occupied[i+1][0] if i+1 < len(occupied) else meta_off
                    if next_s - cur_end >= size_b:
                        start_at = cur_end; break
                
                if start_at + size_b > meta_off:
                    self.root.after(0, lambda: messagebox.showerror("Lỗi", "Tràn vùng metadata!"))
                    return

                
                if start_at:
                    #khoi tao FAT
                    fat_init=b'\x00'*4096
                    if not PhysicalDriveIO.write_raw(self.engine.path, start_at, fat_init):
                        self.root.after(0, lambda: messagebox.showerror("Loi","khong the khoi tao FAT"))
                        return

                    zones.append({"name": name, "size_bytes": size_b, "start_offset": start_at})
                    final = MetadataManager.pack_metadata(zones)
                    if PhysicalDriveIO.write_raw(self.engine.path, meta_off, final):
                        self.root.after(0, self.refresh_tree)
                        self.root.after(0, lambda: messagebox.showinfo("Xong", "Đã tạo vùng ẩn!"))
                else:
                    self.root.after(0, lambda: messagebox.showerror("Lỗi", "Không đủ chỗ trống!"))
            finally: pythoncom.CoUninitialize()
        threading.Thread(target=task, daemon=True).start()

    def execute_shrink(self, drive_label, size_mb):
        letter = drive_label.split()[-1].replace(":", "")

        script = (
            f"select disk {self.engine.index}\n"
            f"select volume {letter}\n"
            f"shrink desired={size_mb}\n"
            f"exit\n"
        )

        try:
            res = subprocess.run(
                ["diskpart"],
                input=script,
                text=True,
                capture_output=True
            )

            print(res.stdout)

            if "successfully" in res.stdout.lower():
                return True

            return False

        except Exception as e:
            print("Diskpart error:", e)
            return False
        
    def ui_write_file(self):
        sel = self.tree.focus()
        z_name = self.tree.item(sel)['values'][1]
        path = filedialog.askopenfilename()
        if not path: return

        def task():
            total, boundary, _ = self.engine.get_layout()
            meta_off = MetadataManager.get_metadata_offset(total)
            zones = MetadataManager.unpack_metadata(PhysicalDriveIO.read_raw(self.engine.path, meta_off, MetadataManager.SIZE))
            z_info = next(z for z in zones if z['name'] == z_name)
            
            with open(path, "rb") as f: data = f.read()
            fs = HiddenZoneFS(self.engine.path, z_info)
            ok, msg = fs.add_file(os.path.basename(path), data)
            self.root.after(0, self.refresh_tree)
            self.root.after(0, lambda: messagebox.showinfo("KQ", msg))
        threading.Thread(target=task, daemon=True).start()

    def ui_read_file(self):
        sel = self.tree.focus()
        f_name = self.tree.item(sel)['values'][1].replace("  ↳ ", "").strip()
        p_sel = self.tree.parent(sel)
        z_name = self.tree.item(p_sel)['values'][1]
        
        save_p = filedialog.asksaveasfilename(initialfile=f_name)
        if not save_p: return

        def task():
            total, _, _ = self.engine.get_layout()
            meta_off = MetadataManager.get_metadata_offset(total)
            zones = MetadataManager.unpack_metadata(PhysicalDriveIO.read_raw(self.engine.path, meta_off, MetadataManager.SIZE))
            z_info = next(z for z in zones if z['name'] == z_name)
            
            fs = HiddenZoneFS(self.engine.path, z_info)
            files = fs.list_files()
            
            # Bổ sung nhanh hàm đọc data trực tiếp
            f_info = next(f for f in files if f['name'] == f_name)
            data = PhysicalDriveIO.read_raw(self.engine.path, f_info['offset'], f_info['size'])
            
            if data:
                with open(save_p, "wb") as f: f.write(data)
                self.root.after(0, lambda: messagebox.showinfo("Xong", "Đã trích xuất file!"))
        threading.Thread(target=task, daemon=True).start()
    