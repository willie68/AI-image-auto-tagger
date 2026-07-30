import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from server import persist_tag_result


class PersistTagResultTests(unittest.TestCase):
    def test_persist_tag_result_uses_original_filename_json_suffix(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            source_path = Path(tmp_dir) / "input.jpg"
            source_path.write_bytes(b"img")
            output_dir = Path(tmp_dir) / "out"

            copied_path, json_path = persist_tag_result(
                str(source_path),
                {"status": "ok"},
                "input.jpg",
                output_dir,
            )

            self.assertTrue(copied_path.exists())
            self.assertTrue(json_path.exists())
            self.assertTrue(json_path.name.endswith("input.jpg.json"))

    def test_persist_tag_result_creates_date_folder(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            source_path = Path(tmp_dir) / "input.jpg"
            source_path.write_bytes(b"img")
            output_dir = Path(tmp_dir) / "out"

            persist_tag_result(
                str(source_path),
                {"status": "ok", "tags": ["cat", "cute"]},
                "input.jpg",
                output_dir,
            )

            today = datetime.now().strftime("%Y-%m-%d")
            self.assertTrue((output_dir / today).exists())
            self.assertTrue(any(path.name.endswith("input.jpg") for path in (output_dir / today).iterdir()))
            self.assertTrue(any(path.name.endswith("input.jpg.json") for path in (output_dir / today).iterdir()))


if __name__ == "__main__":
    unittest.main()
