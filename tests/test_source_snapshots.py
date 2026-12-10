import hashlib
from pathlib import Path
import tempfile
import unittest
from music_pipeline import knowledge

class SourceSnapshotTests(unittest.TestCase):
    def test_pinned_source_survives_live_skill_updates_but_not_snapshot_tampering(self):
        self.assertTrue(callable(getattr(knowledge,'_source_bytes',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);live=root/'live.md';live.write_bytes(b'updated live guidance')
            snapshot=root/'knowledge/sources/installed-skills/fixture.md';snapshot.parent.mkdir(parents=True);snapshot.write_bytes(b'reviewed pinned guidance')
            entry={'name':'fixture','source_path':str(live),'source_snapshot':'knowledge/sources/installed-skills/fixture.md','source_sha256':hashlib.sha256(snapshot.read_bytes()).hexdigest()}
            self.assertEqual(knowledge._source_bytes(entry,project_root=root),b'reviewed pinned guidance')
            snapshot.write_bytes(b'changed retained guidance')
            with self.assertRaises(ValueError):knowledge._source_bytes(entry,project_root=root)
