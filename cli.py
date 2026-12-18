import argparse
import json
import sys
from pathlib import Path

from organizer import (
    clean_empty_dirs,
    find_duplicates,
    format_size,
    organize_directory,
    scan_directory,
    undo_organize,
)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="file-organizer",
        description="Công cụ dọn dẹp thư mục, hoàn tác và tìm file trùng lặp.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="Thống kê số lượng và dung lượng theo loại file")
    p_scan.add_argument("path", help="Đường dẫn thư mục cần quét")
    p_scan.add_argument("--ignore", nargs="*", default=[], help="Phần mở rộng cần bỏ qua (vd: .tmp .part)")
    p_scan.add_argument("--ext", nargs="*", default=[], help="Chỉ quét các đuôi file này (vd: .jpg .png)")
    p_scan.add_argument("-r", "--recursive", action="store_true", help="Quét cả các thư mục con")
    p_scan.add_argument("--top", type=int, default=0, help="Chỉ hiển thị N nhóm dung lượng lớn nhất")
    p_scan.add_argument("--min-size", type=int, default=0, help="Bỏ qua file nhỏ hơn N byte")
    p_scan.add_argument("--json", action="store_true", dest="as_json", help="Xuất kết quả dạng JSON")

    p_org = sub.add_parser("organize", help="Phân loại file vào thư mục con")
    p_org.add_argument("path", help="Đường dẫn thư mục cần dọn")
    p_org.add_argument("--dry-run", action="store_true", help="Xem trước, không di chuyển thật")
    p_org.add_argument("--by-date", action="store_true", help="Chia thêm theo thư mục YYYY-MM")
    p_org.add_argument("--ignore", nargs="*", default=[], help="Phần mở rộng cần bỏ qua (vd: .tmp .part)")

    p_undo = sub.add_parser("undo", help="Hoàn tác lần dọn dẹp gần nhất")
    p_undo.add_argument("path", help="Đường dẫn thư mục cần hoàn tác")

    p_dup = sub.add_parser("duplicates", help="Tìm các file trùng nội dung (SHA-256)")
    p_dup.add_argument("path", help="Đường dẫn thư mục cần kiểm tra")
    p_dup.add_argument("--min-size", type=int, default=0, help="Bỏ qua file nhỏ hơn N byte")
    p_dup.add_argument("--ext", nargs="*", default=[], help="Chỉ kiểm tra các đuôi file này (vd: .jpg .png)")
    p_dup.add_argument("--json", action="store_true", dest="as_json", help="Xuất kết quả dạng JSON")

    p_clean = sub.add_parser("clean-empty", help="Xóa các thư mục con rỗng")
    p_clean.add_argument("path", help="Đường dẫn thư mục cần kiểm tra")
    p_clean.add_argument("--dry-run", action="store_true", help="Xem trước, không xóa thật")

    return parser


def run(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "scan":
            stats = scan_directory(args.path, ignore_exts=args.ignore, recursive=args.recursive, include_exts=args.ext, min_size=args.min_size)
            if args.top > 0:
                stats = dict(list(stats.items())[: args.top])
            if args.as_json:
                print(json.dumps(stats, ensure_ascii=False, indent=2))
                return 0
            if not stats:
                print("Thư mục không có file nào để phân loại.")
                return 0
            for cat, info in stats.items():
                print(f"{cat:<12} {info['count']:>4} file  ({format_size(info['bytes'])})")

        elif args.command == "organize":
            actions = organize_directory(
                args.path,
                dry_run=args.dry_run,
                by_date=args.by_date,
                ignore_exts=args.ignore,
            )
            if not actions:
                print("Không có file nào cần di chuyển.")
                return 0
            prefix = "[DRY-RUN] " if args.dry_run else ""
            for src, dst in actions:
                print(f"{prefix}{Path(src).name} -> {dst}")
            print(f"{prefix}Đã xử lý {len(actions)} file.")

        elif args.command == "undo":
            restored = undo_organize(args.path)
            if restored == 0:
                print("Không có nhật ký dọn dẹp để hoàn tác.")
            else:
                print(f"Đã hoàn tác {restored} file về vị trí cũ.")

        elif args.command == "duplicates":
            groups = find_duplicates(args.path, min_size=args.min_size, include_exts=args.ext)
            if args.as_json:
                print(json.dumps(groups, ensure_ascii=False, indent=2))
                return 0
            if not groups:
                print("Không phát hiện file trùng lặp.")
                return 0
            for i, g in enumerate(groups, start=1):
                print(f"Nhóm {i} ({format_size(g['size'])}, sha256:{g['hash'][:8]}):")
                for file_path in g["files"]:
                    print(f"  - {file_path}")

        elif args.command == "clean-empty":
            removed = clean_empty_dirs(args.path, dry_run=args.dry_run)
            if not removed:
                print("Không có thư mục rỗng nào.")
                return 0
            prefix = "[DRY-RUN] " if args.dry_run else ""
            for d in removed:
                print(f"{prefix}Xóa: {d}")
            print(f"{prefix}Đã xử lý {len(removed)} thư mục rỗng.")
    except FileNotFoundError as err:
        print(err)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(run())
