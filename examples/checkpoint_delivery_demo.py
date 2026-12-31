"""Generate an original, deterministic 320-frame native checkpoint stress fixture."""
from __future__ import annotations

import argparse
import array
import json
import math
from pathlib import Path
import random
import sys
import wave

from PIL import Image, ImageDraw

FPS=29
SIZE=(1080,1920)
FRAMES=320


def build(folder):
    root=Path(folder).absolute()
    root.mkdir(mode=0o700)
    # Original authored geometric instrument plate, two palettes and stage
    # densities. This is a renderer calibration, not a character-film claim.
    for name, base, hue in (("teal",(10,29,40),(61,163,169)),
                            ("amber",(36,24,35),(226,151,72))):
        stage=Image.new("RGBA",SIZE)
        d=ImageDraw.Draw(stage)
        for y in range(SIZE[1]):
            fraction=y/(SIZE[1]-1)
            rgb=tuple(round(c*(0.68+0.64*fraction)) for c in base)
            d.line((0,y,SIZE[0],y),fill=(*rgb,255))
        for y in range(180,1750,72):
            d.line((64,y,1016,y),fill=(*base,255),width=1)
        for x in range(72,1010,72):
            d.line((x,160,x,1756),fill=(*base,255),width=1)
        d.rounded_rectangle((118,220,962,1700),radius=64,outline=(*hue,255),width=4)
        d.rounded_rectangle((140,242,940,1678),radius=46,outline=(*base,255),width=13)
        for i in range(4):
            r=330-i*56
            d.ellipse((540-r,960-r,540+r,960+r),outline=(*hue,255),width=3)
        for i in range(12):
            a=i*math.pi/6
            x=540+round(math.sin(a)*360);y=960+round(math.cos(a)*360)
            d.ellipse((x-7,y-7,x+7,y+7),fill=(*hue,255))
        # Small translucent perimeter shapes survive a native alpha dissolve.
        if name=="amber":
            d.rectangle((0,0,24,1919),fill=(0,0,0,0))
            d.rectangle((1055,0,1079,1919),fill=(0,0,0,0))
        stage.save(root/(name+".png"))
    plate=Image.new("RGBA",(460,460));d=ImageDraw.Draw(plate)
    d.ellipse((16,16,444,444),fill=(13,26,41,210),outline=(210,225,216,255),width=5)
    d.ellipse((44,44,416,416),outline=(55,175,190,250),width=8)
    d.arc((74,74,386,386),-90,12,fill=(248,184,98,255),width=15)
    d.polygon([(230,112),(280,260),(230,338),(180,260)],fill=(119,216,219,255))
    d.ellipse((206,206,254,254),fill=(252,244,207,255))
    plate.save(root/"plate.png")
    for name, sign in (("teal",1),("amber",-1)):
        scene={"version":1,"canvas":{"width":SIZE[0],"height":SIZE[1],"fps":FPS,
            "duration":165/FPS,"background":"#00000000"},
            "layers":[{"id":"stage","asset":name+".png"},
                      {"id":"dial","asset":"plate.png",
                       "transform":{"x":310,"y":730},
                       "keyframes":[{"t":41/FPS,"x":310+sign*86,"y":620},
                                    {"t":82/FPS,"x":310,"y":730},
                                    {"t":123/FPS,"x":310-sign*86,"y":835},
                                    {"t":164/FPS,"x":310,"y":730}]}]}
        (root/(name+".json")).write_text(json.dumps(scene,indent=2)+"\n")
    # Nonmusical, original short broadband diagnostic impulses positioned
    # around the dissolve, job boundary and end. No soundtrack or recording.
    rate=48000
    rng=random.Random(4957)
    pcm=array.array("h",[0])*(rate*12)
    for frame in (35,154,159,160,164,211,310):
        onset=round(frame*rate/FPS)-200
        for i in range(900):
            pcm[onset+i]=int(rng.randint(-12000,12000)*(900-i)/900)
    if sys.byteorder=="big":pcm.byteswap()
    with wave.open(str(root/"diagnostic.wav"),"wb") as wav:
        wav.setparams((1,2,rate,0,"NONE",""));wav.writeframes(pcm.tobytes())
    project={"version":1,"canvas":{"width":SIZE[0],"height":SIZE[1],"fps":FPS},
             "shots":[{"id":"teal","scene":"teal.json"},
                      {"id":"amber","scene":"amber.json","dissolve":10,
                       "dissolve_alpha":"premultiplied"}],
             "audio_clips":[{"id":"calibration","file":"diagnostic.wav","start":0,
                             "end":320,"timeline_start":0,"gain":0.8,
                             "fade_in":2,"fade_out":2}]}
    target=root/"project.json";target.write_text(json.dumps(project,indent=2)+"\n")
    return target


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("folder")
    print(build(p.parse_args().folder))
