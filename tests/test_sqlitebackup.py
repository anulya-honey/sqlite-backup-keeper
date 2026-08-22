import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from sqlitebackup import main, prune_backups, run_backup


class BackupKeeperTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = self.root / 'app.db'
        conn = sqlite3.connect(self.db)
        try:
            conn.execute('CREATE TABLE events (id INTEGER PRIMARY KEY, payload TEXT)')
            conn.executemany('INSERT INTO events(payload) VALUES (?)', [('a',), ('b',), ('c',)])
            conn.commit()
        finally:
            conn.close()

    def tearDown(self):
        self.tmp.cleanup()

    def test_backup_creates_verified_copy(self):
        out = self.root / 'backups'
        result = run_backup(self.db, out, keep=3)
        self.assertEqual(result.integrity, 'ok')
        self.assertTrue(Path(result.backup).exists())
        self.assertGreater(result.bytes, 0)
        conn = sqlite3.connect(result.backup)
        try:
            count = conn.execute('SELECT COUNT(*) FROM events').fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(count, 3)

    def test_retention_keeps_newest(self):
        out = self.root / 'backups'
        out.mkdir()
        for idx in range(5):
            (out / f'app-20240101T00000{idx}Z.db').write_text('x', encoding='utf-8')
        result = prune_backups(out, 'app', keep=2)
        self.assertEqual(result.removed, [
            'app-20240101T000000Z.db',
            'app-20240101T000001Z.db',
            'app-20240101T000002Z.db',
        ])
        self.assertEqual(result.kept, [
            'app-20240101T000003Z.db',
            'app-20240101T000004Z.db',
        ])

    def test_cli_prints_json(self):
        out = self.root / 'backups'
        buffer = StringIO()
        with redirect_stdout(buffer):
            code = main([str(self.db), '--out', str(out), '--keep', '2'])
        self.assertEqual(code, 0)
        payload = json.loads(buffer.getvalue())
        self.assertEqual(payload['integrity'], 'ok')
        self.assertTrue(payload['backup'].endswith('.db'))

    def test_zero_keep_is_rejected(self):
        code = main([str(self.db), '--out', str(self.root / 'backups'), '--keep', '0'])
        self.assertEqual(code, 2)

    def test_missing_source_is_rejected(self):
        code = main([str(self.root / 'missing.db'), '--out', str(self.root / 'backups')])
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main()
