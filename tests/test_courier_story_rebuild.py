"""Clean-room courier recipe validation and atomic failure behavior."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from examples import courier_story_rebuild as rebuild

class CourierStoryRebuildTest(unittest.TestCase):
    def test_canonical_closure_and_reject_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);(p/"sub").mkdir()
            (p/"z.txt").write_bytes(b"z");(p/"sub"/"a.txt").write_bytes(b"a")
            rows,h=rebuild.closure_inventory(p)
            self.assertEqual([r["path"] for r in rows],["sub/a.txt","z.txt"])
            self.assertEqual(h,hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest())
            (p/"link").symlink_to(p/"z.txt")
            with self.assertRaises(ValueError):rebuild.closure_inventory(p)
    def test_existing_target_refused_before_dependency_discovery(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"existing";p.mkdir();marker=p/"marker";marker.write_text("preserve")
            with patch.object(rebuild,"local_dependencies") as discover:
                with self.assertRaises(ValueError):rebuild.build(p,render=False)
                discover.assert_not_called()
            self.assertEqual(marker.read_text(),"preserve")
    def test_failed_local_generator_leaves_no_output_or_stage(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);target=p/"fresh"
            with patch.object(rebuild,"local_dependencies",return_value=(p/"binary",{})), \
                 patch.object(rebuild,"run_step",side_effect=RuntimeError("bounded failure")):
                with self.assertRaises(RuntimeError):rebuild.build(target,render=False)
            self.assertFalse(target.exists())
            self.assertEqual(list(p.iterdir()),[])
    def test_wrong_pinned_binary_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"rhubarb";p.write_bytes(b"not trusted");p.chmod(0o700)
            with self.assertRaises(ValueError):rebuild.local_dependencies(p)
