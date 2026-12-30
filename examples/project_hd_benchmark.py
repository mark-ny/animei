"""Original native-HD layered project for rendering and A/V timing benchmarks."""
import argparse
from array import array
import json
from pathlib import Path
import random
import sys
import wave

from PIL import Image, ImageDraw

W,H,FPS=1080,1920,12


def _art(folder,name,zoom):
    # Direct native-pixel artwork: a stylized original robot in a windowed
    # workshop. A full-HD backdrop, translucent lighting, separate robot
    # layers and moving foreground all exercise real scene compositing.
    backdrop=Image.new("RGBA",(W,H),"#233746")
    d=ImageDraw.Draw(backdrop)
    for y in range(H):
        f=y/H
        d.line((0,y,W,y),fill=(20+int(25*f),34+int(30*f),48+int(30*f),255))
    d.rounded_rectangle((98,238,982,1180),90,fill="#253744",outline="#7C9998",width=8)
    for x in (260,540,820):
        d.line((x,250,x,1160),fill="#497075",width=6)
    for y in (510,820):
        d.line((110,y,970,y),fill="#497075",width=6)
    for i in range(19):
        x=(i*73+110)%W
        d.ellipse((x,300+(i*127)%680,x+10,310+(i*127)%680),fill="#F5C88B")
    d.rectangle((0,1430,W,H),fill="#263F4C")
    for i in range(-4,9):
        d.line((540,1430,180*i,H),fill="#557476",width=5)
    for y in (1490,1590,1740):d.line((0,y,W,y),fill="#557476",width=4)
    backdrop.save(folder/"background.png")

    body=Image.new("RGBA",(660,760));b=ImageDraw.Draw(body)
    b.ellipse((72,630,588,740),fill=(0,0,0,95))
    b.rounded_rectangle((145,390,515,670),100,fill="#8ABFB7",outline="#273E4F",width=13)
    b.rounded_rectangle((84,110,576,450),67,fill="#D2DDD5",outline="#273E4F",width=13)
    b.rounded_rectangle((125,165,535,370),44,fill="#183343",outline="#527B80",width=9)
    b.line((330,110,350,33),fill="#273E4F",width=17)
    b.ellipse((330,7,377,54),fill="#F6C07A",outline="#A87A4F",width=5)
    b.line((154,474,42,580),fill="#68948F",width=47)
    b.line((506,474,617,386),fill="#68948F",width=47)
    b.ellipse((590,353,650,420),fill="#D2DDD5",outline="#273E4F",width=8)
    b.rounded_rectangle((250,483,410,553),14,fill="#FFBB70",outline="#273E4F",width=8)
    b.line((230,668,195,718,111,718),fill="#273E4F",width=28)
    b.line((430,668,465,718,549,718),fill="#273E4F",width=28)
    body.save(folder/"body.png")
    eyes=Image.new("RGBA",body.size);e=ImageDraw.Draw(eyes)
    e.rounded_rectangle((208,236,280,284),19,fill="#FFD695")
    e.rounded_rectangle((380,236,452,284),19,fill="#FFD695")
    eyes.save(folder/"eyes.png")
    glow=Image.new("RGBA",(W,H));g=ImageDraw.Draw(glow)
    for k in range(360,0,-3):
        g.ellipse((250-k,508-k,250+k,508+k),fill=(255,170,72,round(36*(1-k/360)**2)))
    glow.save(folder/"glow.png")
    fg=Image.new("RGBA",(420,720));f=ImageDraw.Draw(fg)
    f.rounded_rectangle((0,55,420,720),50,fill=(35,61,70,230),outline="#76918E",width=6)
    for y in (140,260,380,500):
        f.rounded_rectangle((60,y,340,y+45),12,fill=(65,100,110,210))
    fg.save(folder/"foreground.png")
    base={"x":540,"y":1160 if name=="wide" else 1110,"scale":zoom}
    scene={"version":1,"canvas":{"width":W,"height":H,"fps":FPS,"duration":2,
                                   "background":"#233746"},
           "camera":{"keyframes":[{"t":0,"x":-12,"y":5,"scale":1.01},
                                    {"t":2,"x":15,"y":-10,"scale":1.045}]},
           "layers":[{"id":"background","asset":"background.png"},
                     {"id":"glow","asset":"glow.png","keyframes":[{"t":0,"opacity":.65},{"t":2,"opacity":.9}]},
                     {"id":"rig","pivot":[330,570],"transform":base,
                      "keyframes":[{"t":0,"rotation":-3},{"t":1,"rotation":2,"y":base["y"]-24},{"t":2,"rotation":1}]},
                     {"id":"body","parent":"rig","asset":"body.png"},
                     {"id":"eyes","parent":"rig","asset":"eyes.png",
                      "keyframes":[{"t":0,"opacity":1},{"t":1,"opacity":.78},{"t":2,"opacity":1}]},
                     {"id":"foreground","asset":"foreground.png","transform":{"x":850,"y":1390},
                      "keyframes":[{"t":0,"x":850},{"t":2,"x":930}]}]}
    (folder/"scene.json").write_text(json.dumps(scene,indent=2)+"\n")


def _noise(path,channels,seed):
    rng=random.Random(seed)
    samples=array("h")
    for i in range(48000*3):
        sample=rng.randrange(-18000,18000)
        if channels==1:samples.append(sample)
        else:samples.extend((0,sample))
    if sys.byteorder=="big":samples.byteswap()
    with wave.open(str(path),"wb") as out:
        out.setnchannels(channels);out.setsampwidth(2);out.setframerate(48000)
        out.writeframes(samples.tobytes())


def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    for name,zoom in (("wide",.95),("detail",1.43)):
        folder=root/name;folder.mkdir()
        _art(folder,name,zoom)
    _noise(root/"mono.wav",1,4)
    _noise(root/"right.wav",2,19)
    manifest={"version":1,"canvas":{"width":W,"height":H,"fps":FPS},
              "shots":[{"id":"establish","scene":"wide/scene.json","start":2,"end":18},
                       {"id":"close","scene":"detail/scene.json","start":3,"end":19,"dissolve":4},
                       {"id":"return","scene":"wide/scene.json","start":16,"end":24}],
              "audio_clips":[{"id":"primary","file":"mono.wav","start":2,"end":22,"timeline_start":2,
                              "gain":.5,"fade_in":2,"fade_out":3},
                             {"id":"secondary","file":"right.wav","start":3,"end":25,"timeline_start":14,
                              "gain":.5,"fade_in":2,"fade_out":3}]}
    path=root/"project.json";path.write_text(json.dumps(manifest,indent=2)+"\n")
    return path


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    print(build(parser.parse_args().folder))
