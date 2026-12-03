from pathlib import Path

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
