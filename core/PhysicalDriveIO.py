import os


class PhysicalDriveIO:
    @staticmethod
    def read_raw(path, offset, length):
        try:
            with open(path, "rb") as f:
                f.seek(offset)
                return f.read(length)
        except Exception as e:
            print(f"Lỗi đọc đĩa: {e}")
            return None
        
    @staticmethod
    def write_raw(path, offset, data):
        try:
            with open(path, "r+b", buffering=0) as f:
                f.seek(offset)
                f.write(data)
                f.flush()#Python -> OS
                os.fsync(f.fileno())# OS -> Disk
                return True
        except Exception as e:
            print(f"Lỗi ghi đĩa: {e}")    
            return False
    

