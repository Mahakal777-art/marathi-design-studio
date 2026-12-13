import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_additive_migrations import check

class AdditiveMigrationTests(unittest.TestCase):
    def test_accepts_create_index_and_add_column(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "0001.sql"
            path.write_text(
                "CREATE TABLE IF NOT EXISTS sample (id TEXT PRIMARY KEY);"
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_sample ON sample(id);"
                "ALTER TABLE sample ADD COLUMN label TEXT;"
                "INSERT OR IGNORE INTO schema_migrations(version,name,applied_at) VALUES(1,'sample',datetime('now'));",
                encoding="utf-8",
            )
            self.assertEqual(check([path]), [])

    def test_rejects_drop_table(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "0002.sql"
            path.write_text("DROP TABLE sample;", encoding="utf-8")
            self.assertTrue(any("not on the additive allow-list" in item for item in check([path])))

    def test_rejects_update_and_delete(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "0003.sql"
            path.write_text("UPDATE sample SET label='x'; DELETE FROM sample;", encoding="utf-8")
            self.assertEqual(len(check([path])), 2)

if __name__ == "__main__":
    unittest.main()
