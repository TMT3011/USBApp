# Đề tài niên luận: Ứng dụng quản lý vùng lưu trữ ẩn trên USB

Đây là một ứng dụng Python chuyên dụng để quản lý các vùng ẩn (hidden zones) trên ổ USB. Ứng dụng cho phép tạo vùng lưu trữ ẩn, giấu file vào vùng đó và trích xuất file khi cần, sử dụng kỹ thuật ghi trực tiếp lên đĩa vật lý (raw disk access).

## Tổng Quan Hệ Thống

Ứng dụng sử dụng kiến trúc phân tầng với các thành phần chính:

### 1. Giao Diện Người Dùng (GUI)

- **File**: `GUI.py`
- **Chức năng**: Giao diện đồ họa chính sử dụng Tkinter
- **Lớp chính**: `USBSecretApp` - Quản lý toàn bộ giao diện và logic ứng dụng

### 2. Engine Kết Nối USB

- **Lớp**: `USBEngine`
- **Chức năng**:
  - Phát hiện và kết nối ổ USB
  - Phân tích cấu trúc phân vùng (layout) của đĩa
  - Sử dụng WMI để truy vấn thông tin ổ đĩa

### 3. Quản Lý Metadata

- **Lớp**: `MetadataManager`
- **Chức năng**:
  - Lưu trữ thông tin các vùng ẩn tại cuối ổ đĩa (1MB cuối)
  - Sử dụng định dạng nhị phân với checksum CRC32
  - Định dạng: Signature "SCRT_V1" + Checksum + JSON data

### 4. Hệ Thống File Nội Bộ

- **Lớp**: `HiddenZoneFS`
- **Chức năng**:
  - Quản lý file trong vùng ẩn sử dụng bảng FAT đơn giản
  - Mỗi entry file: Tên (64 bytes), Offset, Size, Status
  - Hỗ trợ tối đa 50 file/vùng ẩn
  - Căn chỉnh sector 4096 bytes

### 5. Đọc/Ghi Đĩa Vật Lý

- **Lớp**: `PhysicalDriveIO`
- **Chức năng**:
  - Đọc/ghi trực tiếp lên ổ đĩa vật lý qua `\\.\PhysicalDrive{N}`
  - Sử dụng file operations với buffering=0 và fsync()
  - Xử lý lỗi và đảm bảo tính toàn vẹn dữ liệu

## Cấu Trúc Lưu Trữ

### Cấu Trúc Đĩa

```
[ Phân Vùng Hiển Thị ] [ Vùng Trống ] [ Vùng Ẩn 1 ] [ Vùng Ẩn 2 ] ... [ Metadata (1MB cuối) ]
```

### Metadata Format

- **Vị trí**: total_disk_size - 1MB
- **Kích thước**: 4096 bytes
- **Nội dung**: JSON array chứa thông tin các vùng ẩn

### Vùng Ẩn Structure

```
[ FAT Table (4096 bytes) ] [ File Data 1 ] [ File Data 2 ] ... [ Padding ]
```

## Quy Trình Hoạt Động

### 1. Tạo Vùng Ẩn

1. Thu nhỏ phân vùng hiện có bằng `diskpart shrink`
2. Tìm vị trí trống phù hợp trong vùng unallocated
3. Khởi tạo FAT table
4. Cập nhật metadata

### 2. Giấu File

1. Chọn vùng ẩn đích
2. Đọc file từ hệ thống
3. Ghi dữ liệu vào vị trí trống tiếp theo
4. Cập nhật FAT entry

### 3. Trích Xuất File

1. Đọc FAT table
2. Tìm file theo tên
3. Đọc dữ liệu từ offset và size tương ứng
4. Lưu ra file hệ thống

## Yêu Cầu Hệ Thống

- **Python**: 3.6+
- **Thư viện**:
  - `tkinter` (built-in)
  - `wmi` (pip install wmi)
  - `pythoncom` (pip install pywin32)
- **Hệ điều hành**: Windows (sử dụng WMI và diskpart)
- **Quyền**: Administrator (để truy cập raw disk)

## Cài Đặt và Chạy

1. Cài đặt dependencies:

   ```bash
   pip install wmi pywin32
   ```

2. Chạy ứng dụng:
   ```bash
   python GUI.py
   ```

## Lưu Ý An Toàn

- Ứng dụng yêu cầu quyền Administrator
- Chỉ sử dụng trên ổ USB riêng (không dùng ổ hệ thống)
- Sao lưu dữ liệu quan trọng trước khi sử dụng
- Vùng ẩn có thể bị mất nếu format đĩa hoặc ghi đè metadata

## Kiến Trúc Mã Nguồn

- **main.py**: Entry point (hiện tại trống)
- **GUI.py**: Toàn bộ logic ứng dụng và giao diện
- **core/**: Thư mục chứa các phiên bản cũ hoặc module phụ (không sử dụng trong phiên bản hiện tại)

## Tính Năng Chính

- ✅ Phát hiện tự động ổ USB
- ✅ Hiển thị cấu trúc phân vùng
- ✅ Tạo vùng ẩn với dung lượng tùy chỉnh
- ✅ Giấu file vào vùng ẩn
- ✅ Trích xuất file từ vùng ẩn
- ✅ Quản lý nhiều vùng ẩn trên cùng ổ
- ✅ Bảo vệ dữ liệu bằng checksum
- ✅ Giao diện thân thiện bằng tiếng Việt
