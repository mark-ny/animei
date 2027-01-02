"""Direct scene source identity, including decoded cels and audio."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image

from anime_engine import core, rendering
from anime_engine.timeline import Project


def change_last_byte(path):
    """Change bytes in place and restore mtime, while retaining ctime evidence."""
    before=path.stat()
    with path.open("r+b") as stream:
        stream.seek(-1,os.SEEK_END)
        prior=stream.read(1)
        stream.seek(-1,os.SEEK_END)
        stream.write(bytes([prior[0]^1]))
    os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))
    after=path.stat()
    assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)==(
        after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)
    assert before.st_ctime_ns!=after.st_ctime_ns


class SceneIdentity(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.scene=self.root/"scene.json"
        self.art=self.root/"art.png"
        self.cel=self.root/"cel.png"
        self.mouth=self.root/"mouth.png"
        self.cues=self.root/"mouth.json"
        self.audio=self.root/"voice.wav"
        Image.new("RGBA",(32,32),(100,30,80,255)).save(self.art)
        Image.new("RGBA",(32,32),(20,230,110,255)).save(self.cel)
        Image.new("RGBA",(32,32),(110,130,230,100)).save(self.mouth)
        self.cues.write_text(json.dumps({"mouthCues":[{"start":0,"end":0.3,"value":"A"}]}))
        with wave.open(str(self.audio),"wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(48000)
            wav.writeframes(b"\x11\x02"*48000)
        self.doc={"version":1,"canvas":{"width":32,"height":32,"fps":12,"duration":1},
                  "audio":"voice.wav","layers":[
                      {"id":"body","asset":"art.png"},
                      {"id":"held","cels":[{"t":0,"asset":"art.png"},{"t":1,"asset":"cel.png"}]},
                      {"id":"mouth","mouths":{v:"mouth.png" for v in "ABCDEFGHX"},"cues":"mouth.json"}]}
        self.write()
        self.out=self.root/"out.mp4"

    def write(self):
        self.scene.write_text(json.dumps(self.doc))

    def test_captures_validated_dependency_set(self):
        s=core.Scene(self.scene)
        self.assertEqual(set(s._source_stamps),{
            self.scene,self.art,self.cel,self.mouth,self.cues,self.audio})
        s._guard_render_sources()

    def test_edit_after_validation_rejected_before_encoding(self):
        # Reopen independent valid scene per alteration; even cels outside
        # rendered interval and unchanged-duration cues count as source data.
        for path in (self.scene,self.art,self.cel,self.mouth,self.cues,self.audio):
            with self.subTest(path=path.name):
                original=path.read_bytes()
                s=core.Scene(self.scene)
                change_last_byte(path)
                with patch.object(rendering,"_encode") as encode:
                    with self.assertRaisesRegex(ValueError,"scene dependency changed"):
                        rendering.render(s,self.out,1)
                    encode.assert_not_called()
                self.assertFalse(self.out.exists())
                self.assertFalse(list(self.root.glob(".anime-render-*")))
                path.write_bytes(original)

    def test_detect_deleted_source_and_keep_existing_export(self):
        s=core.Scene(self.scene)
        self.out.write_bytes(b"previous valid export placeholder")
        self.art.unlink()
        with patch.object(rendering,"_encode") as encode:
            with self.assertRaisesRegex(ValueError,"scene dependency changed"):
                rendering.render(s,self.out)
            encode.assert_not_called()
        self.assertEqual(self.out.read_bytes(),b"previous valid export placeholder")

    def test_retargeted_original_art_alias_is_rejected(self):
        alias=self.root/"art-alias.png"
        alias.symlink_to(self.art)
        self.doc["layers"][0]["asset"]=alias.name
        self.write()
        s=core.Scene(self.scene)
        self.assertEqual(s._source_aliases[alias],self.art)
        # Both underlying decoded files remain exactly unchanged.
        alias.unlink()
        alias.symlink_to(self.cel)
        with self.assertRaisesRegex(ValueError,"dependency path changed"):
            s._guard_render_sources()

    def test_retargeted_manifest_alias_is_rejected(self):
        alias=self.root/"scene-alias.json"
        alternate=self.root/"other.json"
        alternate.write_bytes(self.scene.read_bytes())
        alias.symlink_to(self.scene)
        s=core.Scene(alias)
        alias.unlink()
        alias.symlink_to(alternate)
        with self.assertRaisesRegex(ValueError,"dependency path changed"):
            s._guard_render_sources()

    def test_art_changed_during_decode_does_not_adopt_new_stamp(self):
        original=Image.Image.convert
        changed=False
        def convert_and_change(im,*args,**kwargs):
            nonlocal changed
            result=original(im,*args,**kwargs)
            if not changed and args and args[0]=="RGBA":
                changed=True
                change_last_byte(self.art)
            return result
        with patch.object(Image.Image,"convert",convert_and_change):
            with self.assertRaisesRegex(ValueError,"changed during image decode"):
                core.Scene(self.scene)
        self.assertTrue(changed)

    def test_cues_changed_during_load_rejected(self):
        original=core.read_json
        def read_and_change(path):
            result=original(path)
            if path==self.cues:
                change_last_byte(self.cues)
            return result
        with patch.object(core,"read_json",read_and_change):
            with self.assertRaisesRegex(ValueError,"scene dependency changed"):
                core.Scene(self.scene)

    def test_project_rejects_alias_retarget_to_existing_dependency(self):
        alias=self.root/"art-alias.png"
        alias.symlink_to(self.art)
        self.doc["layers"][0]["asset"]=alias.name
        del self.doc["audio"]
        self.write()
        manifest=self.root/"project.json"
        manifest.write_text(json.dumps({"version":1,
            "canvas":{"width":32,"height":32,"fps":12},
            "shots":[{"id":"one","scene":"scene.json"}]}))
        project=Project(manifest)
        # Decode once so lazy reload cannot incidentally catch the change.
        project.frame(0)
        before=set(project._source_stamps[self.scene])
        self.assertIn(self.art,before)
        self.assertIn(self.cel,before)
        alias.unlink()
        alias.symlink_to(self.cel)
        with patch.object(rendering,"_encode") as encode:
            with self.assertRaisesRegex(ValueError,"dependency path changed"):
                rendering.render(project,self.out)
            encode.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_project_rejects_stale_scene_snapshot_before_stamping(self):
        del self.doc["audio"]
        self.write()
        manifest=self.root/"project.json"
        manifest.write_text(json.dumps({"version":1,
            "canvas":{"width":32,"height":32,"fps":12},
            "shots":[{"id":"one","scene":"scene.json"}]}))
        original=Project._load_checked
        def load_and_change(project,path):
            result=original(project,path)
            change_last_byte(self.art)
            return result
        with patch.object(Project,"_load_checked",load_and_change):
            with self.assertRaisesRegex(ValueError,"scene dependency changed"):
                Project(manifest)

    def test_edit_after_encoding_refuses_publication_even_with_valid_decode(self):
        s=core.Scene(self.scene)
        def fake_encode(args,*_):
            Path(args[-1]).write_bytes(b"unpublished encoded candidate")
        def verify_and_change(path,scene):
            self.assertTrue(path.is_file())
            change_last_byte(self.audio)
            return scene.frames,48000
        with patch.object(rendering,"_encode",fake_encode),patch.object(rendering,"_verify_mp4",verify_and_change):
            with self.assertRaisesRegex(ValueError,"scene dependency changed"):
                rendering.render(s,self.out)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob(".anime-render-*")))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg absent")
    def test_native_guard_after_real_encode_and_verification(self):
        s=core.Scene(self.scene)
        original=rendering._verify_mp4
        verified=False
        def verify_and_change(path,scene):
            nonlocal verified
            result=original(path,scene)
            verified=True
            change_last_byte(self.cues)
            return result
        with patch.object(rendering,"_verify_mp4",verify_and_change):
            with self.assertRaisesRegex(ValueError,"scene dependency changed"):
                rendering.render(s,self.out,1)
        self.assertTrue(verified)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.root.glob(".anime-render-*")))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg absent")
    def test_native_guard_before_encode_preserves_verified_existing_export(self):
        s=core.Scene(self.scene)
        result=rendering.render(s,self.out,1)
        self.assertEqual(result["decoded_frames"],s.frames)
        prior=self.out.read_bytes()
        change_last_byte(self.audio)
        with patch.object(rendering,"_encode") as encode:
            with self.assertRaisesRegex(ValueError,"scene dependency changed"):
                rendering.render(s,self.out,1)
            encode.assert_not_called()
        self.assertEqual(self.out.read_bytes(),prior)
        # Structural and complete decode checks still succeed on the preserved
        # native MP4 despite the now-stale input; verify_mp4 doesn't re-render.
        self.assertEqual(rendering.verify_mp4(self.out,s),s.frames)
        self.assertFalse(list(self.root.glob(".anime-render-*")))

if __name__=="__main__":
    unittest.main()
