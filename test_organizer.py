import tempfile
import unittest
from pathlib import Path

from organizer import LOG_FILENAME, classify_file, format_size, scan_directory


class TestClassificationAndSize(unittest.TestCase):
    def test_classify_known_extensions_case_insensitive(self):
        self.assertEqual(classify_file(Path("photo.JPG")), "Images")
        self.assertEqual(classify_file(Path("report.pdf")), "Documents")
        self.assertEqual(classify_file(Path("backup.ZIP")), "Archives")
        self.assertEqual(classify_file(Path("song.mp3")), "Audio")
        self.assertEqual(classify_file(Path("clip.mp4")), "Video")
        self.assertEqual(classify_file(Path("main.PY")), "Code")

    def test_classify_unknown_or_missing_extension(self):
        self.assertEqual(classify_file(Path("README")), "Others")
        self.assertEqual(classify_file(Path("archive.unknown")), "Others")

    def test_format_size(self):
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(512), "512 B")
        self.assertEqual(format_size(1536), "1.5 KB")
        self.assertEqual(format_size(2 * 1024 * 1024), "2.0 MB")


class TestScanDirectory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_scan_empty_directory(self):
        self.assertEqual(scan_directory(self.root), {})

    def test_scan_mixed_files_and_ignores_subdirs_and_log(self):
        (self.root / "a.jpg").write_bytes(b"12345")
        (self.root / "b.png").write_bytes(b"123")
        (self.root / "doc.pdf").write_bytes(b"1234567890")
        (self.root / LOG_FILENAME).write_text("[]", encoding="utf-8")
        (self.root / "SubFolder").mkdir()

        stats = scan_directory(self.root)
        self.assertEqual(stats["Documents"], {"count": 1, "bytes": 10})
        self.assertEqual(stats["Images"], {"count": 2, "bytes": 8})
        self.assertNotIn("Code", stats)

    def test_scan_missing_directory_raises(self):
        with self.assertRaises(FileNotFoundError):
            scan_directory(self.root / "does_not_exist")


if __name__ == "__main__":
    unittest.main()
