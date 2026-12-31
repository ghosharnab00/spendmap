"""Backup and recovery tests. They use throwaway folders and a fake 'iCloud', never real data."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import server  # noqa: E402


def fake_tx(i):
    return {"id": f"t{i}", "date": "2026-12-01", "amount": 100.0 + i, "direction": "debit",
            "merchant": f"SHOP {i}", "bank": "TEST", "account": "0000", "raw": "fake", "category": None}


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.cloud = os.path.join(root, "icloud-backups")
        server.DATA_DIR = os.path.join(root, "data")
        server.STATE_PATH = os.path.join(server.DATA_DIR, "state.json")
        server.BACKUP_DIR = os.path.join(server.DATA_DIR, "backups")
        server.default_offsite = lambda: self.cloud
        server.OFFSITE_DISABLED = False
        server.BACKUP_STATUS.update(last_copy=None, folder=None, error=None, recovered=None)
        server.STATE = server.fresh_state()

    def tearDown(self):
        self.tmp.cleanup()

    def fill(self, n):
        for i in range(n):
            server.STATE["transactions"][f"t{i}"] = fake_tx(i)
        server.save_state()

    def test_second_copy_is_written(self):
        self.fill(25)
        for name in ("spendmap-latest.json",):
            self.assertTrue(os.path.exists(os.path.join(self.cloud, name)))
        names = os.listdir(self.cloud)
        self.assertTrue(any(n.endswith("-month.json") for n in names))
        self.assertIsNotNone(server.BACKUP_STATUS["last_copy"])

    def test_restores_when_data_folder_is_gone(self):
        self.fill(25)
        import shutil
        shutil.rmtree(server.DATA_DIR)
        server.STATE = server.fresh_state()
        server.load_state()
        self.assertEqual(len(server.STATE["transactions"]), 25)
        self.assertIn("no state.json", server.BACKUP_STATUS["recovered"])

    def test_restores_when_main_file_is_damaged(self):
        self.fill(25)
        with open(server.STATE_PATH, "w") as f:
            f.write("{ this is not json")
        server.STATE = server.fresh_state()
        server.load_state()
        self.assertEqual(len(server.STATE["transactions"]), 25)
        damaged = [n for n in os.listdir(server.DATA_DIR) if ".damaged-" in n]
        self.assertEqual(len(damaged), 1)  # the broken file is kept, not thrown away

    def test_good_copy_is_not_overwritten_by_a_near_empty_state(self):
        self.fill(25)
        server.STATE = server.fresh_state()
        server.STATE["transactions"]["only"] = fake_tx(99)
        server.save_state()
        with open(os.path.join(self.cloud, "spendmap-latest.json")) as f:
            self.assertEqual(len(json.load(f)["transactions"]), 25)
        self.assertTrue(any(n.startswith("spendmap-suspect-") for n in os.listdir(self.cloud)))
        self.assertIn("Skipped overwriting", server.BACKUP_STATUS["error"])

    def test_test_mode_never_touches_the_second_copy(self):
        server.OFFSITE_DISABLED = True
        self.fill(25)
        self.assertFalse(os.path.exists(self.cloud))

    def test_test_mode_never_reads_the_second_copy(self):
        self.fill(25)
        import shutil
        shutil.rmtree(server.DATA_DIR)
        server.OFFSITE_DISABLED = True  # what a demo build or a test run sets
        server.STATE = server.fresh_state()
        server.load_state()
        self.assertEqual(len(server.STATE["transactions"]), 0)

    def test_brand_new_install_starts_empty(self):
        server.load_state()
        self.assertEqual(len(server.STATE["transactions"]), 0)
        self.assertIsNone(server.BACKUP_STATUS["recovered"])


if __name__ == "__main__":
    unittest.main()
