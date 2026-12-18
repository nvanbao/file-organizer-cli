import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from cli import run


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = run(list(args))
        return code, buf.getvalue()

    def test_scan_command(self):
        (self.root / "photo.png").write_bytes(b"1234")
        code, out = self.run_cli("scan", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Images", out)
        self.assertIn("1 file", out)

    def test_scan_recursive_flag(self):
        sub = self.root / "sub"
        sub.mkdir()
        (sub / "pic.jpg").write_bytes(b"12345")
        code, out = self.run_cli("scan", str(self.root), "--recursive")
        self.assertEqual(code, 0)
        self.assertIn("Images", out)
        self.assertIn("1 file", out)

    def test_scan_top_limits_output(self):
        (self.root / "big.zip").write_bytes(b"1" * 100)
        (self.root / "small.txt").write_bytes(b"1")
        code, out = self.run_cli("scan", str(self.root), "--top", "1")
        self.assertEqual(code, 0)
        self.assertIn("Archives", out)
        self.assertNotIn("Documents", out)

    def test_scan_ext_filters_extensions(self):
        (self.root / "a.jpg").write_bytes(b"123")
        (self.root / "b.txt").write_bytes(b"123")
        code, out = self.run_cli("scan", str(self.root), "--ext", ".jpg")
        self.assertEqual(code, 0)
        self.assertIn("Images", out)
        self.assertNotIn("Documents", out)

    def test_scan_min_size_filters_small_files(self):
        (self.root / "big.zip").write_bytes(b"1" * 50)
        (self.root / "tiny.txt").write_bytes(b"1")
        code, out = self.run_cli("scan", str(self.root), "--min-size", "10")
        self.assertEqual(code, 0)
        self.assertIn("Archives", out)
        self.assertNotIn("Documents", out)

    def test_organize_dry_run_and_undo(self):
        (self.root / "doc.pdf").write_bytes(b"abc")
        code, out = self.run_cli("organize", str(self.root), "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("[DRY-RUN]", out)
        self.assertTrue((self.root / "doc.pdf").exists())

        code, out = self.run_cli("organize", str(self.root))
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "Documents" / "doc.pdf").exists())

        code, out = self.run_cli("undo", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Đã hoàn tác 1 file", out)
        self.assertTrue((self.root / "doc.pdf").exists())

    def test_duplicates_command(self):
        (self.root / "a.txt").write_bytes(b"same")
        (self.root / "b.txt").write_bytes(b"same")
        code, out = self.run_cli("duplicates", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Nhóm 1", out)

    def test_missing_directory_returns_exit_code_1(self):
        code, out = self.run_cli("scan", str(self.root / "missing"))
        self.assertEqual(code, 1)
        self.assertIn("không tồn tại", out)

    def test_ignore_flag_skips_extensions(self):
        (self.root / "setup.exe").write_bytes(b"bin")
        (self.root / "note.txt").write_bytes(b"txt")
        code, out = self.run_cli("organize", str(self.root), "--ignore", ".exe")
        self.assertEqual(code, 0)
        self.assertIn("Đã xử lý 1 file", out)
        self.assertTrue((self.root / "setup.exe").exists())
        self.assertTrue((self.root / "Documents" / "note.txt").exists())

    def test_scan_and_duplicates_json_output(self):
        (self.root / "a.txt").write_bytes(b"same")
        (self.root / "b.txt").write_bytes(b"same")

        code, out = self.run_cli("scan", str(self.root), "--json")
        self.assertEqual(code, 0)
        parsed = json.loads(out)
        self.assertEqual(parsed["Documents"]["count"], 2)

        code2, out2 = self.run_cli("duplicates", str(self.root), "--json")
        self.assertEqual(code2, 0)
        dups = json.loads(out2)
        self.assertEqual(len(dups), 1)
        self.assertEqual(len(dups[0]["files"]), 2)

    def test_duplicates_ext_flag(self):
        (self.root / "1.png").write_bytes(b"imgdata")
        (self.root / "2.png").write_bytes(b"imgdata")
        (self.root / "1.txt").write_bytes(b"txtdata")
        (self.root / "2.txt").write_bytes(b"txtdata")
        code, out = self.run_cli("duplicates", str(self.root), "--ext", ".png", "--json")
        self.assertEqual(code, 0)
        dups = json.loads(out)
        self.assertEqual(len(dups), 1)
        self.assertTrue(all(p.endswith(".png") for p in dups[0]["files"]))

    def test_clean_empty_command(self):
        (self.root / "empty_dir").mkdir()
        code, out = self.run_cli("clean-empty", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Đã xử lý 1 thư mục rỗng", out)
        self.assertFalse((self.root / "empty_dir").exists())


if __name__ == "__main__":
    unittest.main()
