import tempfile
import unittest
from pathlib import Path

from sqlitebackup import prune_backups


class RetentionOrderTest(unittest.TestCase):
    def test_keeps_newest_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for stamp in ('20240101T000000Z', '20240101T000001Z', '20240101T000002Z'):
                (out / f'app-{stamp}.db').write_text('x', encoding='utf-8')
            (out / 'other-20240101T000000Z.db').write_text('x', encoding='utf-8')
            result = prune_backups(out, 'app', keep=1)
            self.assertEqual(result.kept, ['app-20240101T000002Z.db'])
            self.assertEqual(result.removed, ['app-20240101T000000Z.db', 'app-20240101T000001Z.db'])
            self.assertTrue((out / 'other-20240101T000000Z.db').exists())

    def test_keep_larger_than_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'app-20240101T000000Z.db').write_text('x', encoding='utf-8')
            result = prune_backups(out, 'app', keep=5)
            self.assertEqual(result.removed, [])
            self.assertEqual(result.kept, ['app-20240101T000000Z.db'])

    def test_keep_zero_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                prune_backups(Path(tmp), 'app', keep=0)


if __name__ == '__main__':
    unittest.main()
