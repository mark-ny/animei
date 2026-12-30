import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from anime_engine import doctor as d


class DoctorTests(unittest.TestCase):
    def test_missing_requirements_and_optional_features(self):
        good={"ok":True}
        missing={"ok":False,"reason":"missing"}
        with patch.object(d,"_engine",return_value=good), \
                patch.object(d,"_module",side_effect=[good,missing]), \
                patch.object(d,"_tool",return_value=good), \
                patch.object(d,"_run_smoke") as smoke:
            report=d.doctor(check_only=True)
            self.assertEqual(report["status"],"dependencies_checked")
            self.assertEqual(report["smoke"]["status"],"not_run")
            self.assertFalse(smoke.called)
            self.assertNotIn("numpy",report["failed_checks"])
        with patch.object(d,"_engine",return_value=good), \
                patch.object(d,"_module",side_effect=[good,missing]), \
                patch.object(d,"_tool",return_value=good), \
                patch.object(d,"_run_smoke") as smoke:
            report=d.doctor(require_mesh=True)
            self.assertEqual(report["status"],"blocked")
            self.assertEqual(report["failed_checks"],["numpy"])
            self.assertTrue(any("NumPy" in action for action in report["actions"]))
            self.assertFalse(smoke.called)
        with patch.object(d,"_module",side_effect=[missing,missing]), \
                patch.object(d,"_tool",return_value=missing), \
                patch.object(d,"_run_smoke") as smoke:
            report=d.doctor()
            self.assertIn("pillow",report["failed_checks"])
            self.assertIn("ffmpeg",report["failed_checks"])
            self.assertIn("ffprobe",report["failed_checks"])
            self.assertFalse(smoke.called)

    def test_version_import_error_and_distribution_mismatch(self):
        self.assertEqual(d._release("10.4.0"),(10,4,0))
        self.assertEqual(d._release("2.3.5+local"),(2,3,5))
        self.assertIsNone(d._release("1.26.0rc1"))
        with patch.object(d.importlib,"import_module",side_effect=ImportError):
            self.assertFalse(d._module("PIL",(10,4,0),(14,0,0))["ok"])
        with patch.object(d.importlib.metadata,"version",return_value="0.1.0"):
            self.assertFalse(d._engine()["ok"])

    def test_rhubarb_explicit_path_check_never_executes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            marker=root/"executed"
            binary=root/"trusted-rhubarb"
            binary.write_text(f"#!/bin/sh\necho yes > '{marker}'\n")
            binary.chmod(0o700)
            got=d._rhubarb(str(binary))
            self.assertTrue(got["ok"])
            self.assertFalse(got["executed"])
            self.assertFalse(got["recognition_tested"])
            self.assertFalse(marker.exists())
            self.assertFalse(d._rhubarb("relative/path")["ok"])
            self.assertFalse(d._rhubarb(str(root/"missing"))["ok"])
            binary.chmod(0o600)
            self.assertFalse(d._rhubarb(str(binary))["ok"])
        with patch.object(d,"_run_smoke") as smoke:
            report=d.doctor(require_lipsync=True)
            self.assertEqual(report["status"],"blocked")
            self.assertIn("rhubarb",report["failed_checks"])
            self.assertFalse(smoke.called)

    def test_timeout_cleanup_and_invalid_timeout(self):
        fake=Mock()
        fake.wait.side_effect=subprocess.TimeoutExpired("worker",1)
        fake.poll.return_value=0  # simulated reaped worker after group stop
        with patch.object(d.subprocess,"Popen",return_value=fake) as launch, \
                patch.object(d,"_stop_worker") as stop:
            result=d._run_smoke(timeout=1)
            self.assertEqual(result["status"],"failed")
            self.assertIn("timed out",result["reason"])
            stop.assert_called_once_with(fake)
            root=Path(launch.call_args.kwargs["cwd"])
            self.assertFalse(root.exists())
        for timeout in (0,121,True):
            with self.assertRaisesRegex(ValueError,"timeout"):
                d.doctor(check_only=True,timeout=timeout)

    def test_actual_cli_missing_ffmpeg_has_actionable_status(self):
        with tempfile.TemporaryDirectory() as empty_path:
            env=dict(os.environ,PATH=empty_path)
            proc=subprocess.run([sys.executable,"-m","anime_engine.doctor","--check-only"],
                                env=env,capture_output=True,text=True,timeout=20)
            self.assertEqual(proc.returncode,2,proc.stderr)
            report=json.loads(proc.stdout)
            self.assertIn("ffmpeg",report["failed_checks"])
            self.assertIn("ffprobe",report["failed_checks"])
            self.assertTrue(any("FFmpeg" in action for action in report["actions"]))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires local FFmpeg")
    def test_actual_tiny_render_audio_decode_and_preflight(self):
        report=d._run_smoke(timeout=60)
        self.assertEqual(report["status"],"passed",report)
        self.assertEqual(report["decoded_frames"],4)
        self.assertEqual(report["size"],[64,96])
        self.assertEqual(report["audio_timeline_samples"],16000)
        self.assertGreaterEqual(report["decoded_audio_samples"],16000)
        self.assertLess(report["tracked_bytes"],16*1024**2)
        self.assertFalse(report["mesh_rendered"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires local FFmpeg")
    def test_actual_tiny_mesh_path(self):
        if not d._module("numpy",(1,26,0),(3,0,0))["ok"]:
            self.skipTest("requires optional NumPy")
        report=d._run_smoke(mesh=True,timeout=60)
        self.assertEqual(report["status"],"passed",report)
        self.assertTrue(report["mesh_rendered"])
        self.assertEqual(report["decoded_frames"],4)
        self.assertEqual(report["audio_timeline_samples"],16000)


if __name__=="__main__":
    unittest.main()
