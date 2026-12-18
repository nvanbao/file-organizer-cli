# file-organizer-cli

![Tests](https://github.com/nvanbao/file-organizer-cli/actions/workflows/tests.yml/badge.svg)

Công cụ dòng lệnh Python giúp dọn dẹp, phân loại thư mục lộn xộn (như `Downloads` hay `Desktop`), hỗ trợ xem trước (`--dry-run`), hoàn tác (`undo`) và phát hiện file trùng lặp theo nội dung bằng **SHA-256**. Không cần cài thêm thư viện ngoài.

## Tính năng
- **Thống kê (`scan`)**: Đếm số lượng và tổng dung lượng theo từng nhóm (`Images`, `Documents`, `Archives`, `Audio`, `Video`, `Code`, `Others`).
- **Dọn dẹp an toàn (`organize`)**:
  - Tự động phân loại file vào thư mục con theo định dạng, hoặc chia thêm theo tháng (`--by-date` -> `YYYY-MM`).
  - Hỗ trợ `--dry-run` để xem trước toàn bộ thao tác trước khi di chuyển thật.
  - Tự động đổi tên khi trùng tên ở thư mục đích (`pic (1).jpg`, `pic (2).jpg`), không bao giờ ghi đè mất dữ liệu.
- **Hoàn tác (`undo`)**: Khôi phục toàn bộ file về đúng vị trí ban đầu dựa trên `.organizer_log.json` và xóa các thư mục rỗng vừa tạo.
- **Tìm file trùng lặp (`duplicates`)**: Gom nhóm theo kích thước trước khi băm SHA-256 theo từng khối nhỏ (tối ưu tốc độ và bộ nhớ).

## Cách dùng

    python cli.py scan C:\Users\PC\Downloads --json
    python cli.py scan C:\Users\PC\Downloads --recursive
    python cli.py scan C:\Users\PC\Downloads --top 3
    python cli.py scan C:\Users\PC\Downloads --ext .jpg .png
    python cli.py scan C:\Users\PC\Downloads --min-size 1024
    python cli.py organize C:\Users\PC\Downloads --dry-run
    python cli.py organize C:\Users\PC\Downloads --by-date --ignore .exe .part
    python cli.py undo C:\Users\PC\Downloads
    python cli.py duplicates C:\Users\PC\Downloads --min-size 1024 --ext .jpg .png --json
    python cli.py clean-empty C:\Users\PC\Downloads --dry-run

## Chạy test

    python -m unittest discover -v

## Cấu trúc
- `organizer.py`: Xử lý nghiệp vụ thuần (phân loại, thống kê, di chuyển an toàn, hoàn tác, SHA-256)
- `cli.py`: Giao diện dòng lệnh dùng `argparse`
- `test_organizer.py`, `test_cli.py`: 18 unit test bằng `unittest` và `tempfile`
- `.github/workflows/tests.yml`: Tự động chạy test trên Python 3.10 & 3.12 qua GitHub Actions
