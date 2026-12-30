"""Original silent expressive performance: notice, smile, wave, settle."""
import json
from pathlib import Path
import sys
from make_face_cels_demo import make as make_art

FPS=24

def make(out):
    out=Path(out)
    source=make_art(out)
    base=json.loads((source.parent/"face-rest.json").read_text())
    base["canvas"]["duration"]=4.5
    drawn={}
    for layer in base["layers"]:
        if "cels" in layer:
            cels=layer.pop("cels")
            layer["asset"]=cels[0]["asset"]
            drawn[layer["id"]]=list(dict.fromkeys(c["asset"] for c in cels))
    brow,mouth="Brows neutral","Mouth rested"
    states={brow:dict(zip(("rest","alert"),drawn[brow])),
            mouth:dict(zip(("rest","smile"),drawn[mouth]))}
    def pose(head, torso, wave):
        return {"head":{"rotation":head},"torso":{"rotation":torso},"wave":{"rotation":wave}}
    poses={
        "rest":pose(0,0,3),
        "notice":pose(-4,-1,5),
        "greet":pose(1.5,1,-5),
        "wave_out":pose(-1,1,-10),
        "wave_in":pose(0,1,2),
        "soften":pose(2,0,-2),
    }
    def cue(frame,name,blend,cels=None):
        op={"frame":frame,"pose":name,"blend_frames":blend}
        if cels: op["cels"]=cels
        return op
    recipe={"version":1, "poses":poses,
        "performance":{"states":states,"cues":[
            cue(0,"rest",0),
            cue(26,"notice",14,{brow:{"state":"alert","offset_frames":-6},
                               mouth:{"state":"smile","offset_frames":6}}),
            cue(38,"greet",12),
            cue(48,"wave_out",10),
            cue(58,"wave_in",10),
            cue(68,"wave_out",10),
            cue(78,"wave_in",10),
            cue(92,"soften",14,{brow:{"state":"rest","offset_frames":-4},
                                mouth:{"state":"rest","offset_frames":5}}),
            cue(104,"rest",12),
        ]},
        "blinks":[{"layer":name,"half":drawn[name][1],"closed":drawn[name][2],
                   "events":[{"frame":10},{"frame":82,"close_frames":1,"hold_frames":2,"open_frames":2}]}
                  for name in ("Left eye open","Right eye open")]}
    for name,data in (("base.json",base),("performance.json",recipe)):
        (out/name).write_text(json.dumps(data,indent=2))
    return out

if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/performance"))
