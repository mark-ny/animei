"""Bounded lossless encoding, RGBA verification and complete MP4 frame hashes."""
from hashlib import sha256
import io
import json
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from PIL import Image
from anime_engine import lossless_master as master
from anime_engine import render_equivalence as equivalent
from anime_engine import raster_bytes
from anime_engine.rendering import render
from anime_engine.timeline import Project


class ShortSink:
    def __init__(self):
        self.digest=sha256();self.count=0;self.writes=0
    def write(self,data):
        n=min(len(data),7777)
        self.digest.update(data[:n]);self.count+=n;self.writes+=1
        return n


class ShortSource:
    def __init__(self,payload):
        self.payload=memoryview(payload);self.offset=0;self.requests=[]
    def read(self,requested):
        self.requests.append(requested)
        n=min(requested,13001,len(self.payload)-self.offset)
        data=self.payload[self.offset:self.offset+n]
        self.offset+=n
        return bytes(data)


class LosslessTransportTests(unittest.TestCase):
    def test_native_and_odd_raster_digest_and_short_writes(self):
        rng=random.Random(55)
        for size in ((1080,1920),(31,17),(1,1)):
            raw=bytearray(rng.randbytes(size[0]*size[1]*4))
            raw[3]=0
            raw[-1]=255 if size!=(1,1) else 0
            source=Image.frombytes("RGBA",size,raw)
            for mode,pixel in (("RGBA","rgba"),("RGB","rgb")):
                expected=source.tobytes() if mode=="RGBA" else source.convert("RGB").tobytes()
                writer=ShortSink()
                old=raster_bytes._pack_rgba
                packs=[]
                def tracked(image,requested_mode):
                    packs.append((image.size,requested_mode))
                    return old(image,requested_mode)
                with patch.object(raster_bytes,"_pack_rgba",side_effect=tracked):
                    reference=master._raster_digest(source,pixel,writer)
                    self.assertEqual(master._raster_digest(source,pixel),reference)
                self.assertEqual(reference,sha256(expected).hexdigest())
                self.assertEqual(writer.digest.hexdigest(),reference)
                self.assertEqual(writer.count,len(expected))
                self.assertTrue(all(w*h*4<=raster_bytes._STRIP_BYTES and requested==mode
                                    for (w,h),requested in packs))
                self.assertEqual(source.tobytes(),raw)
                if size==(1080,1920):self.assertGreater(len(packs),2)
        class Stopped:
            def write(self,data):return 0
        with self.assertRaises(BrokenPipeError):
            master._raster_digest(source,"rgba",Stopped())

    def test_bounded_short_reads_preserve_per_frame_and_stream_hash(self):
        size=1080*1920*3
        rng=random.Random(123)
        a=rng.randbytes(size)
        b=rng.randbytes(size)
        extra=b'!'
        stream=ShortSource(a+b+extra)
        aggregate=sha256()
        self.assertEqual(master._hash_exact(stream,size,aggregate),(size,sha256(a).hexdigest()))
        self.assertEqual(master._hash_exact(stream,size,aggregate),(size,sha256(b).hexdigest()))
        self.assertEqual(aggregate.hexdigest(),sha256(a+b).hexdigest())
        self.assertEqual(stream.read(1),extra)
        self.assertLessEqual(max(stream.requests),master.DECODE_CHUNK)
        truncated=ShortSource(a[:-1]);count,digest=master._hash_exact(truncated,size)
        self.assertEqual((count,digest),(size-1,sha256(a[:-1]).hexdigest()))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg required")
class NativeEntryPointTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        image=Image.new('RGBA',(64,64),(99,11,13,128))
        image.putpixel((19,20),(40,90,24,255))
        image.save(self.root/'art.png')
        for name,bg in (("a","#11223300"),("b","#233144")):
            doc={"version":1,"canvas":{"width":1080,"height":1920,"fps":29,
                    "duration":2/29,"background":bg},"layers":[{"id":"art","asset":"art.png",
                    "transform":{"x":300,"y":500},"keyframes":[{"t":1/29,"x":320}]}]}
            (self.root/f'{name}.json').write_text(json.dumps(doc))
        self.source=self.root/'project.json'
        self.source.write_text(json.dumps({"version":1,"canvas":{"width":1080,"height":1920,"fps":29},
                "shots":[{"id":"first","scene":"a.json"},{"id":"second","scene":"b.json"}],
                "audio":"test.wav"}))
        with wave.open(str(self.root/'test.wav'),'wb') as w:
            w.setparams((1,2,48000,0,'NONE',''));w.writeframes(bytes(20480))

    def test_native_lossless_export_and_reverify_never_read_a_full_packed_frame(self):
        target=self.root/'output'
        original=master._read_exact
        def bounded(stream,count):
            self.assertLessEqual(count,1024*1024,"unbounded legacy full-frame decoded allocation")
            return original(stream,count)
        with patch.object(master,"_read_exact",side_effect=bounded):
            receipt=master.export(self.source,target,start=0,end=4,pixel_format='rgba',cache_mib=16)
            self.assertTrue(master.verify(self.source,target,cache_mib=16)['valid'])
        self.assertEqual(receipt['verified']['decoded_frames'],4)
        project=Project(self.source)
        # Native expected bytes independently derived using legacy whole-image
        # pack only in the test; authored alpha and hidden RGB must survive.
        for i,row in enumerate(receipt['frames']):
            fresh=project.frame(i)
            self.assertEqual(row['sha256'],sha256(fresh.tobytes()).hexdigest())
            self.assertEqual(row['alpha_extrema'],list(fresh.getextrema()[3]))
        self.assertEqual(receipt['authored_nonopaque_frames'],2)

    def test_native_mp4_compare_never_read_a_full_packed_frame(self):
        baseline=self.root/'a.mp4';candidate=self.root/'b.mp4'
        render(Project(self.source),baseline,cache_mib=16)
        shutil.copyfile(baseline,candidate)
        original=equivalent._read_exact
        def bounded(stream,count):
            self.assertLessEqual(count,1024*1024,"unbounded legacy full-frame decoded allocation")
            return original(stream,count)
        with patch.object(equivalent,"_read_exact",side_effect=bounded):
            result=equivalent.compare(self.source,baseline,candidate,self.root/'compare.json')
        self.assertTrue(result['comparison']['equivalent'])
        self.assertEqual(result['baseline']['rgb']['bytes'],4*1080*1920*3)
        self.assertEqual(len(result['baseline']['rgb']['frames']),4)
        self.assertEqual(result['baseline']['rgb'],result['candidate']['rgb'])
        self.assertEqual(result['baseline']['pcm'],result['candidate']['pcm'])


if __name__=="__main__":
    unittest.main()
