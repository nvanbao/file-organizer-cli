import tempfile
import unittest
from pathlib import Path

from organizer import (
    LOG_FILENAME,
    classify_file,
    clean_empty_dirs,
    count_files,
    extension_summary,
    find_duplicates,
    format_size,
    largest_files,
    organize_directory,
    scan_directory,
    undo_organize,
)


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

    def test_scan_recursive_includes_subdirectories(self):
        (self.root / "a.jpg").write_bytes(b"123")
        sub = self.root / "nested"
        sub.mkdir()
        (sub / "b.png").write_bytes(b"12345")
        stats_flat = scan_directory(self.root)
        stats_rec = scan_directory(self.root, recursive=True)
        self.assertEqual(stats_flat["Images"]["count"], 1)
        self.assertEqual(stats_rec["Images"], {"count": 2, "bytes": 8})


class TestOrganizeAndUndo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_organize_moves_files_and_writes_log(self):
        (self.root / "anh.png").write_bytes(b"img")
        (self.root / "bao_cao.pdf").write_bytes(b"pdf")
        (self.root / "note.xyz").write_bytes(b"other")

        moved = organize_directory(self.root)
        self.assertEqual(len(moved), 3)
        self.assertTrue((self.root / "Images" / "anh.png").exists())
        self.assertTrue((self.root / "Documents" / "bao_cao.pdf").exists())
        self.assertTrue((self.root / "Others" / "note.xyz").exists())
        self.assertTrue((self.root / LOG_FILENAME).exists())

    def test_organize_dry_run_makes_no_changes(self):
        (self.root / "anh.png").write_bytes(b"img")
        planned = organize_directory(self.root, dry_run=True)
        self.assertEqual(len(planned), 1)
        self.assertTrue((self.root / "anh.png").exists())
        self.assertFalse((self.root / "Images").exists())
        self.assertFalse((self.root / LOG_FILENAME).exists())

    def test_organize_handles_name_collision_safely(self):
        (self.root / "Images").mkdir()
        (self.root / "Images" / "pic.jpg").write_bytes(b"old")
        (self.root / "pic.jpg").write_bytes(b"new")

        organize_directory(self.root)
        self.assertEqual((self.root / "Images" / "pic.jpg").read_bytes(), b"old")
        self.assertEqual((self.root / "Images" / "pic (1).jpg").read_bytes(), b"new")

    def test_organize_by_date_creates_year_month_subfolders(self):
        (self.root / "main.py").write_text("print(1)", encoding="utf-8")
        moved = organize_directory(self.root, by_date=True)
        self.assertEqual(len(moved), 1)
        dest_path = Path(moved[0][1])
        self.assertEqual(dest_path.parent.parent.name, "Code")
        self.assertRegex(dest_path.parent.name, r"^\d{4}-\d{2}$")

    def test_undo_restores_files_and_removes_empty_dirs(self):
        (self.root / "a.jpg").write_bytes(b"1")
        (self.root / "b.pdf").write_bytes(b"2")
        organize_directory(self.root)

        restored = undo_organize(self.root)
        self.assertEqual(restored, 2)
        self.assertTrue((self.root / "a.jpg").exists())
        self.assertTrue((self.root / "b.pdf").exists())
        self.assertFalse((self.root / "Images").exists())
        self.assertFalse((self.root / "Documents").exists())
        self.assertFalse((self.root / LOG_FILENAME).exists())

    def test_undo_without_log_returns_zero(self):
        self.assertEqual(undo_organize(self.root), 0)

    def test_organize_and_scan_with_ignore_exts(self):
        (self.root / "photo.jpg").write_bytes(b"img")
        (self.root / "downloading.part").write_bytes(b"tmp")

        stats = scan_directory(self.root, ignore_exts=[".part"])
        self.assertEqual(list(stats.keys()), ["Images"])

        moved = organize_directory(self.root, ignore_exts=["part"])
        self.assertEqual(len(moved), 1)
        self.assertTrue((self.root / "downloading.part").exists())
        self.assertTrue((self.root / "Images" / "photo.jpg").exists())


class TestFindDuplicates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_finds_duplicates_across_subdirectories(self):
        sub = self.root / "sub"
        sub.mkdir()
        (self.root / "copy1.txt").write_bytes(b"hello world")
        (sub / "copy2.txt").write_bytes(b"hello world")
        (self.root / "same_size_diff.txt").write_bytes(b"HELLO WORLD")
        (self.root / "unique.txt").write_bytes(b"unique")

        dups = find_duplicates(self.root)
        self.assertEqual(len(dups), 1)
        self.assertEqual(dups[0]["size"], 11)
        self.assertEqual(len(dups[0]["files"]), 2)

    def test_no_duplicates_returns_empty_list(self):
        (self.root / "a.txt").write_bytes(b"aaa")
        (self.root / "b.txt").write_bytes(b"bbb")
        self.assertEqual(find_duplicates(self.root), [])

    def test_min_size_filters_small_files(self):
        (self.root / "empty1.txt").write_bytes(b"")
        (self.root / "empty2.txt").write_bytes(b"")
        (self.root / "big1.bin").write_bytes(b"x" * 100)
        (self.root / "big2.bin").write_bytes(b"x" * 100)

        dups = find_duplicates(self.root, min_size=10)
        self.assertEqual(len(dups), 1)
        self.assertEqual(dups[0]["size"], 100)

    def test_negative_min_size_raises(self):
        with self.assertRaises(ValueError):
            find_duplicates(self.root, min_size=-1)

    def test_include_exts_filters_duplicates(self):
        (self.root / "a.jpg").write_bytes(b"same")
        (self.root / "b.jpg").write_bytes(b"same")
        (self.root / "c.txt").write_bytes(b"same")
        (self.root / "d.txt").write_bytes(b"same")

        dups = find_duplicates(self.root, include_exts=["jpg"])
        self.assertEqual(len(dups), 1)
        self.assertTrue(all(f.endswith(".jpg") for f in dups[0]["files"]))


class TestCleanEmptyDirs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_removes_nested_empty_dirs_and_keeps_non_empty(self):
        (self.root / "empty_parent" / "empty_child").mkdir(parents=True)
        keep_dir = self.root / "has_file"
        keep_dir.mkdir()
        (keep_dir / "keep.txt").write_text("ok", encoding="utf-8")

        dry = clean_empty_dirs(self.root, dry_run=True)
        self.assertEqual(len(dry), 2)
        self.assertTrue((self.root / "empty_parent" / "empty_child").exists())

        removed = clean_empty_dirs(self.root)
        self.assertEqual(len(removed), 2)
        self.assertFalse((self.root / "empty_parent").exists())
        self.assertTrue(keep_dir.exists())


if __name__ == "__main__":
    unittest.main()


class TestLargestFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_returns_largest_files_sorted_desc(self):
        (self.root / "a.txt").write_bytes(b"1" * 10)
        (self.root / "b.txt").write_bytes(b"1" * 50)
        (self.root / "c.txt").write_bytes(b"1" * 20)
        top2 = largest_files(self.root, limit=2)
        self.assertEqual([p.name for p, _ in top2], ["b.txt", "c.txt"])
        self.assertEqual([s for _, s in top2], [50, 20])


class TestExtensionSummary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_groups_by_lowercase_extension(self):
        (self.root / "a.JPG").write_bytes(b"123")
        (self.root / "b.jpg").write_bytes(b"12")
        (self.root / "README").write_bytes(b"1")
        res = extension_summary(self.root)
        self.assertEqual(res[".jpg"], {"count": 2, "bytes": 5})
        self.assertEqual(res["(no ext)"], {"count": 1, "bytes": 1})


class TestCountFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_counts_flat_and_recursive(self):
        (self.root / "a.txt").write_bytes(b"1")
        sub = self.root / "sub"
        sub.mkdir()
        (sub / "b.txt").write_bytes(b"2")
        self.assertEqual(count_files(self.root), 1)
        self.assertEqual(count_files(self.root, recursive=True), 2)
