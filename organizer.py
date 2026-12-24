import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

LOG_FILENAME = ".organizer_log.json"

CATEGORY_MAP = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".ico"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".xlsx", ".xls", ".csv", ".pptx", ".ppt"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".webm"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".json", ".yml", ".yaml"},
}

EXTENSION_TO_CATEGORY = {
    ext: category
    for category, exts in CATEGORY_MAP.items()
    for ext in exts
}


def classify_file(path):
    """Phân loại file theo phần mở rộng, không phân biệt hoa thường."""
    ext = Path(path).suffix.lower()
    return EXTENSION_TO_CATEGORY.get(ext, "Others")


def format_size(num_bytes):
    """Chuyển số byte sang chuỗi dung lượng dễ đọc (B, KB, MB, GB)."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} GB"


def _validate_dir(target_dir):
    root = Path(target_dir)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Thư mục không tồn tại: {target_dir}")
    return root


def _should_ignore(path, ignore_exts=None):
    if not ignore_exts:
        return False
    normalized = {ext if ext.startswith(".") else f".{ext}" for ext in (e.lower().strip() for e in ignore_exts) if ext}
    return path.suffix.lower() in normalized


def scan_directory(target_dir, ignore_exts=None, recursive=False, include_exts=None, min_size=0):
    """Thống kê số lượng và tổng dung lượng file trong thư mục theo từng nhóm."""
    root = _validate_dir(target_dir)
    stats = {}
    include_set = (
        {ext if ext.startswith(".") else f".{ext}" for ext in (e.lower().strip() for e in include_exts) if ext}
        if include_exts
        else None
    )
    entries = root.rglob("*") if recursive else root.iterdir()
    for entry in entries:
        if not entry.is_file() or entry.name == LOG_FILENAME or _should_ignore(entry, ignore_exts):
            continue
        if include_set and entry.suffix.lower() not in include_set:
            continue
        size = entry.stat().st_size
        if size < min_size:
            continue
        category = classify_file(entry)
        if category not in stats:
            stats[category] = {"count": 0, "bytes": 0}
        stats[category]["count"] += 1
        stats[category]["bytes"] += size
    return dict(sorted(stats.items(), key=lambda item: (-item[1]["bytes"], item[0])))


def unique_destination(dest):
    """Nếu file đích đã tồn tại, tự động thêm (1), (2)... để tránh ghi đè."""
    if not dest.exists():
        return dest
    stem = dest.stem
    suffix = dest.suffix
    parent = dest.parent
    counter = 1
    while True:
        candidate = parent / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def organize_directory(target_dir, dry_run=False, by_date=False, ignore_exts=None):
    """Phân loại và di chuyển file vào thư mục con, hỗ trợ dry-run và lưu log undo."""
    root = _validate_dir(target_dir)
    planned = []
    reserved = set()

    for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file() or entry.name == LOG_FILENAME or _should_ignore(entry, ignore_exts):
            continue
        category = classify_file(entry)
        dest_dir = root / category
        if by_date:
            mtime = datetime.fromtimestamp(entry.stat().st_mtime)
            dest_dir = dest_dir / mtime.strftime("%Y-%m")

        candidate = unique_destination(dest_dir / entry.name)
        while candidate in reserved:
            candidate = unique_destination(
                candidate.with_name(f"{candidate.stem}_dup{candidate.suffix}")
            )
        reserved.add(candidate)
        planned.append((entry, candidate))

    if dry_run:
        return [(str(src), str(dst)) for src, dst in planned]

    moved = []
    for src, dst in planned:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        moved.append({"from": str(src), "to": str(dst)})

    if moved:
        log_path = root / LOG_FILENAME
        log_path.write_text(json.dumps(moved, ensure_ascii=False, indent=2), encoding="utf-8")

    return [(item["from"], item["to"]) for item in moved]


def undo_organize(target_dir):
    """Hoàn tác lần dọn dẹp gần nhất dựa trên file log .organizer_log.json."""
    root = _validate_dir(target_dir)
    log_path = root / LOG_FILENAME
    if not log_path.exists():
        return 0

    records = json.loads(log_path.read_text(encoding="utf-8"))
    restored = 0
    touched_dirs = []

    for item in reversed(records):
        src = Path(item["to"])
        dst = Path(item["from"])
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            restored += 1
            touched_dirs.append(src.parent)

    for folder in touched_dirs:
        current = folder
        while current != root and current.exists():
            try:
                current.rmdir()
                current = current.parent
            except OSError:
                break

    log_path.unlink(missing_ok=True)
    return restored


def file_sha256(path, chunk_size=65536):
    """Tính mã băm SHA-256 theo từng khối nhỏ để tiết kiệm RAM."""
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def find_duplicates(target_dir, min_size=0, include_exts=None):
    """Tìm các nhóm file trùng nội dung bằng cách lọc theo kích thước rồi băm SHA-256."""
    if min_size < 0:
        raise ValueError("min_size không được âm")
    allowed = None
    if include_exts:
        allowed = {
            ext if ext.startswith(".") else f".{ext}"
            for ext in (e.lower().strip() for e in include_exts)
            if ext
        }
    root = _validate_dir(target_dir)
    by_size = {}
    for entry in root.rglob("*"):
        if not entry.is_file() or entry.name == LOG_FILENAME:
            continue
        if allowed and entry.suffix.lower() not in allowed:
            continue
        size = entry.stat().st_size
        if size < min_size:
            continue
        by_size.setdefault(size, []).append(entry)

    duplicates = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = {}
        for p in paths:
            digest = file_sha256(p)
            by_hash.setdefault(digest, []).append(str(p))
        for digest, group in by_hash.items():
            if len(group) > 1:
                duplicates.append({"hash": digest, "size": size, "files": sorted(group)})

    return sorted(duplicates, key=lambda d: (-d["size"], d["hash"]))


def clean_empty_dirs(target_dir, dry_run=False):
    """Tìm và xóa các thư mục con rỗng (duyệt từ sâu nhất lên nông nhất)."""
    root = _validate_dir(target_dir)
    subdirs = sorted(
        (p for p in root.rglob("*") if p.is_dir()),
        key=lambda p: len(p.parts),
        reverse=True,
    )
    removed = []
    planned_empty = set()
    for d in subdirs:
        children = list(d.iterdir())
        if all(c in planned_empty for c in children):
            planned_empty.add(d)
            removed.append(str(d))
            if not dry_run:
                d.rmdir()
    return sorted(removed)


def largest_files(target_dir, limit=5, recursive=False):
    """Trả về danh sách tối đa `limit` file có dung lượng lớn nhất."""
    root = _validate_dir(target_dir)
    entries = root.rglob("*") if recursive else root.iterdir()
    files = [
        (entry, entry.stat().st_size)
        for entry in entries
        if entry.is_file() and entry.name != LOG_FILENAME
    ]
    files.sort(key=lambda item: (-item[1], item[0].name.lower()))
    return files[:limit]


def extension_summary(target_dir, recursive=False):
    """Thống kê số lượng và tổng dung lượng theo từng phần mở rộng file."""
    root = _validate_dir(target_dir)
    entries = root.rglob("*") if recursive else root.iterdir()
    summary = {}
    for entry in entries:
        if not entry.is_file() or entry.name == LOG_FILENAME:
            continue
        ext = entry.suffix.lower() or "(no ext)"
        if ext not in summary:
            summary[ext] = {"count": 0, "bytes": 0}
        summary[ext]["count"] += 1
        summary[ext]["bytes"] += entry.stat().st_size
    return dict(sorted(summary.items(), key=lambda item: (-item[1]["bytes"], item[0])))


def count_files(target_dir, recursive=False):
    """Đếm tổng số file (bỏ qua file log) trong thư mục."""
    root = _validate_dir(target_dir)
    entries = root.rglob("*") if recursive else root.iterdir()
    return sum(1 for e in entries if e.is_file() and e.name != LOG_FILENAME)
