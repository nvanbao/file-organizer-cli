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


def scan_directory(target_dir):
    """Thống kê số lượng và tổng dung lượng file ở cấp 1 của thư mục theo từng nhóm."""
    root = _validate_dir(target_dir)
    stats = {}
    for entry in root.iterdir():
        if not entry.is_file() or entry.name == LOG_FILENAME:
            continue
        category = classify_file(entry)
        if category not in stats:
            stats[category] = {"count": 0, "bytes": 0}
        stats[category]["count"] += 1
        stats[category]["bytes"] += entry.stat().st_size
    return dict(sorted(stats.items(), key=lambda item: (-item[1]["bytes"], item[0])))
