"""Trusted offline HTML artist workspace; only exported requests, never commands."""
from __future__ import annotations
import base64
import hashlib
import json

CSS = r"""
:root{color-scheme:dark;--bg:#10151d;--panel:#192531;--line:#3a5060;--text:#edf4f6;--muted:#b4c5d1;--mint:#a5e2cb;--amber:#f5c483;--error:#ffb5b5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}
header{padding:24px clamp(12px,4vw,40px);border-bottom:1px solid var(--line)}h1,h2,h3,p{margin-top:0;margin-bottom:10px}h1{font-size:clamp(23px,4vw,34px)}h2{font-size:19px}h3{font-size:15px}.eyebrow{color:var(--mint);text-transform:uppercase;font-weight:bold;font-size:12px;letter-spacing:.16em}.muted,small{color:var(--muted)}small,code,span,p{overflow-wrap:anywhere}code,textarea{font-family:ui-monospace,monospace}.wrap{max-width:1440px;margin:auto;padding:18px clamp(12px,3vw,30px)}.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:16px;align-items:start}.panel,.track{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px;min-width:0}.panel+.panel,.track{margin-top:12px}.track{background:#101d28}.row{display:flex;align-items:end;gap:8px;flex-wrap:wrap}.row>label{flex:1;min-width:110px}.field{display:flex;flex-direction:column;gap:5px;margin:8px 0}label{font-size:13px;font-weight:600}input,select,button,textarea{color:var(--text);background:#0d1823;border:1px solid var(--line);border-radius:7px;font:inherit;min-height:42px;padding:8px;max-width:100%}input,select,textarea{width:100%}input[type=checkbox]{width:20px;min-height:20px;accent-color:var(--mint)}textarea{resize:vertical;min-height:72px;font:13px/1.45 ui-monospace,monospace}button{cursor:pointer;font-weight:600}button.primary{background:var(--mint);color:#123227}button[disabled]{opacity:.5;cursor:not-allowed}button:focus-visible,input:focus-visible,textarea:focus-visible,select:focus-visible{outline:3px solid var(--amber);outline-offset:2px}
.notice{padding:10px;border-left:3px solid var(--mint);background:#0d1823;overflow-wrap:anywhere;margin:10px 0}.notice[data-error=true]{color:var(--error);border-color:var(--error)}.picture{width:100%;max-height:480px;object-fit:contain;background:repeating-conic-gradient(#b7b8b3 0% 25%,#d5d7d2 0% 50%) 50%/24px 24px;border-radius:7px;border:1px solid var(--line);display:block}figure{margin:8px 0;min-width:0}figcaption{font-size:12px;margin-top:5px;color:var(--muted);overflow-wrap:anywhere}.triptych,.pair{display:grid;gap:8px;grid-template-columns:repeat(3,minmax(0,1fr))}.pair{grid-template-columns:repeat(2,minmax(0,1fr))}.triptych .picture{max-height:180px}.checkbox{display:flex;align-items:center;gap:8px}.table{max-height:230px;overflow:auto;border:1px solid var(--line);border-radius:6px}table{width:100%;border-collapse:collapse;font-size:12px}th,td{padding:6px;border-bottom:1px solid var(--line);text-align:left;overflow-wrap:anywhere;vertical-align:top}th{position:sticky;top:0;background:#233543}.chip{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:3px 8px;color:var(--mint);font-size:12px}.steps{padding-left:19px;color:var(--muted)}.steps li{margin-bottom:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#0c1823;padding:10px;border-radius:7px;font-size:12px}#result{min-height:150px}.sample-nav{display:flex;flex-wrap:wrap;gap:5px;margin:10px 0}.sample-nav button[aria-pressed=true]{background:var(--mint);color:#123227}.changed{color:var(--amber)}[hidden]{display:none!important}
@media(max-width:900px){.grid{grid-template-columns:1fr}}@media(max-width:480px){.panel,.track{padding:10px}.triptych{grid-template-columns:1fr 1fr}.pair{grid-template-columns:1fr}.picture{max-height:410px}}
"""

MODEL = r"""
"use strict";
const AnimeiArtistModel=(()=>{
 const error=m=>{throw new Error(m);};
 function integer(value,low,high,name){
   if(typeof value==="string"){if(!/^\d+$/.test(value.trim()))error(name+" must be a whole frame or coordinate.");value=Number(value.trim());}
   if(!Number.isInteger(value)||value<low||value>high)error(name+" must be between "+low+" and "+high+".");
   return value;
 }
 function getShot(d,id){const s=d.shots.find(s=>s.id===id);if(!s)error("Select a shot.");return s;}
 function getScene(d,s){const scene=d.scenes.find(x=>x.scene===s.scene);if(!scene)error("Source scene not found.");return scene;}
 function interval(d,s,a,b){
   const scene=getScene(d,s);
   const minStart=Math.max(1,s.timeline_start,s.timeline_start+1-s.start);
   const maxEnd=Math.min(d.frames-1,s.timeline_end,s.timeline_start+scene.frames-1-s.start);
   a=integer(a,minStart,maxEnd-1,"Project start");b=integer(b,a+1,Math.min(maxEnd,a+d.limits.interval),"Project end");
   if(2*d.canvas[0]*d.canvas[1]*(b-a+2)>d.limits.pixels)error("Native review pixel budget exceeded; shorten the range.");
   return {start:a,end:b,source_start:s.start+a-s.timeline_start,source_end:s.start+b-s.timeline_start};
 }
 const held=(bank,frame)=>{let selected=null;for(const event of bank){if(event.frame>frame)break;selected=event.asset;}return selected;};
 function parsePins(text,size){
   if(typeof text!=="string")error("Enter explicit artist pins.");
   const lines=text.trim().split(/\r?\n/).filter(x=>x.trim());
   if(lines.length<1||lines.length>16)error("Enter 1–16 artist-chosen solid pins, one per line.");
   const ids=new Set(),points=new Set(),out=[];
   for(const line of lines){
     const m=line.match(/^\s*([A-Za-z0-9_.-]{1,64})\s*:\s*(\d+)\s*,\s*(\d+)\s*$/);
     if(!m)error("Pins use anchor-name: x,y with a unique name.");
     const x=integer(m[2],1,size[0]-2,"Pin x"),y=integer(m[3],1,size[1]-2,"Pin y"),p=x+","+y;
     if(ids.has(m[1])||points.has(p))error("Duplicate pin ID or point.");
     ids.add(m[1]);points.add(p);out.push({id:m[1],point:[x,y]});
   }
   return out;
 }
 function request(d,shotId,start,end,rows){
   const shot=getShot(d,shotId),scene=getScene(d,shot),i=interval(d,shot,start,end);
   if(!Array.isArray(rows)||rows.length<1||rows.length>4||new Set(rows.map(x=>x.layer)).size!==rows.length)error("Choose one to four distinct registered held layers.");
   const assets=new Map(d.assets.map(x=>[x.path,x]));
   const layers=rows.map(row=>{
     const layer=scene.layers.find(l=>l.id===row.layer);
     if(!layer||!layer.eligible)error("Unsupported layer: "+row.layer);
     const before=held(layer.bank,i.source_start-1),after=held(layer.bank,i.source_end);
     if(!before||!after||before===after||assets.get(before).sha256===assets.get(after).sha256)error("Choose distinct neighboring drawings for "+row.layer+".");
     return {layer:row.layer,pins:parsePins(row.pins,layer.size)};
   });
   return {format:"animei-artist-workspace-request-1",source:d.source,
       request:{version:1,shot:shotId,start:i.start,end:i.end,layers}};
 }
 function defaults(d,s){
   const scene=getScene(d,s);
   const low=Math.max(1,s.timeline_start,s.timeline_start+1-s.start);
   const high=Math.min(d.frames-1,s.timeline_end,s.timeline_start+scene.frames-1-s.start);
   for(const l of scene.layers.filter(l=>l.eligible)){
     for(const b of l.bank.slice(1)){
       const p=s.timeline_start+b.frame-s.start;
       const a=Math.max(low,p-1),end=Math.min(high,p);
       if(a<end){try{interval(d,s,a,end);return[a,end];}catch(_){}}
     }
   }
   return [low,Math.min(high,low+1)];
 }
 return {getShot,getScene,interval,held,parsePins,request,defaults};
})();
"""

DOM = r"""
(()=>{
 const d=JSON.parse(document.getElementById("workspace-data").textContent),M=AnimeiArtistModel;
 const el=id=>document.getElementById(id),make=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);return n;};
 const set=(host,...children)=>host.replaceChildren(...children);
 function image(url,alt){const img=make("img");img.className="picture";img.alt=alt;
   // Generated PNG thumbnails only, never paths or arbitrary external URLs.
   if(typeof url!=="string"||!url.startsWith("data:image/png;base64,"))return make("p","No embedded thumbnail. Open the named local source or native PNG.");
   img.src=url;return img;
 }
 function figure(url,label){const f=make("figure");f.append(image(url,label),make("figcaption",label));return f;}
 const details=r=>r.map(c=>c.shot+" / source "+(c.source_frame??c.frame)+" · "+c.weight.join("/")).join(" | ");
 function note(msg,error=false){el("status").textContent=msg;el("status").dataset.error=String(error);}
 function download(name,value){const blob=new Blob([value],{type:"application/json"});const url=URL.createObjectURL(blob);const a=make("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 if(d.mode==="review"){
   el("title").textContent="Review the cel pass";
   el("source").textContent=d.request.shot+" · native "+d.canvas.join(" × ")+" · project ["+d.request.start+", "+d.request.end+")";
   el("select-mode").hidden=true;el("review-mode").hidden=false;
   el("fingerprint").textContent="Archived plan SHA-256 "+d.plan_sha256;
   el("plan-sha").value=d.plan_sha256;
   const nav=el("review-nav"),buttons=[];
   let index=0,toggle=false;
   function show(){
     const r=d.samples[index];buttons.forEach((b,i)=>b.setAttribute("aria-pressed",String(i===index)));
     el("frame-label").textContent="Project F"+r.frame+" · "+(r.changed?"Changed pixels":"Exact pixels")+" · "+details(r.before.contributors);
     el("frame-label").className=r.changed?"changed":"muted";
     el("review-info").textContent="Native files: "+r.before.file+" / "+r.after.file+". They are full-size PNGs; images below are scaled previews.";
     const pair=el("before-after");
     if(toggle){set(pair,figure(r.after.preview,"Candidate / "+r.after.file));}else{set(pair,figure(r.before.preview,"Original / "+r.before.file),figure(r.after.preview,"Candidate / "+r.after.file));}
     el("toggle").textContent=toggle?"Compare side by side":"Candidate only";
     el("previous").disabled=index===0;el("next").disabled=index===d.samples.length-1;
   }
   d.samples.forEach((r,i)=>{const b=make("button","F"+r.frame+(r.changed?" •":""));buttons.push(b);b.addEventListener("click",()=>{index=i;show();});nav.append(b);});
   el("previous").addEventListener("click",()=>{if(index>0){index--;show();}});
   el("next").addEventListener("click",()=>{if(index<d.samples.length-1){index++;show();}});
   el("toggle").addEventListener("click",()=>{toggle=!toggle;show();});
   show();
   return;
 }
 el("source").textContent=d.source.manifest+" · "+d.canvas.join(" × ")+" · "+d.fps+" fps · "+d.frames+" frames";
 el("fingerprint").textContent="Source closure SHA-256 "+d.source.sha256;
 const sel=el("shot"),start=el("start"),end=el("end"),output=el("result"),save=el("download"),states=new Map(),assets=new Map(d.assets.map(a=>[a.path,a]));
 let current=null,valid=null,chosenSample=null;
 d.shots.forEach(s=>{const o=make("option",s.id+" · F"+s.timeline_start+"–"+(s.timeline_end-1));o.value=s.id;sel.append(o);});
 function stateFor(id){if(!states.has(id))states.set(id,{on:false,pins:""});return states.get(id);}
 function layerCard(layer,shot){
   const state=stateFor(layer.id),card=make("section");card.className="track";
   const lab=make("label"),check=make("input");check.type="checkbox";check.checked=state.on;
   check.disabled=!layer.eligible;lab.className="checkbox";lab.append(check,make("span",layer.id+" · "+layer.kind));
   card.append(lab,make("small",layer.eligible?"Local "+layer.size.join(" × ")+" px":layer.route));
   const area=make("div");area.hidden=!state.on;
   if(layer.eligible){
     const l=make("label","Artist pins (local original pixels)"),pins=make("textarea");
     pins.value=state.pins;pins.placeholder="anchor: 123,75";l.append(pins);area.append(l,make("small","Enter pins on solid 3×3 overlap. Preparation checks real alpha; do not guess coordinates from the preview."));
     const trip=make("div");trip.className="triptych";area.append(trip);
     const shared=make("p");shared.className="muted";area.append(shared);
     const tabhost=make("div");tabhost.className="table";const table=make("table"),head=make("tr");
     ["Project range","Source range","Selected drawing"].forEach(x=>head.append(make("th",x)));table.append(head);
     const track=shot.tracks.find(t=>t.layer===layer.id);
     for(const span of track.spans){const tr=make("tr");tr.append(make("td","["+span.timeline.join(", ")+")"),make("td","["+span.source.join(", ")+")"),make("td",span.asset));table.append(tr);}
     tabhost.append(table);area.append(tabhost);
     state.preview=()=>{
       if(!state.on)return;
       try{
         const i=M.interval(d,shot,start.value,end.value);
         const paths=[M.held(layer.bank,i.source_start-1),M.held(layer.bank,i.source_start),M.held(layer.bank,i.source_end)];
         const labels=["Previous source F"+(i.source_start-1),"First replaced source F"+i.source_start,"Following source F"+i.source_end];
         set(trip,...paths.map((p,k)=>figure(assets.get(p)?.preview,labels[k]+": "+p)));
         const uses=new Set(paths.flatMap(p=>(assets.get(p)?.uses||[]).filter(u=>u.shot!==shot.id||u.layer!==layer.id).map(u=>u.shot+"/"+u.layer)));
         shared.textContent=uses.size?"These selected drawings also appear in "+[...uses].join(", ")+". The prepared pass isolates the chosen shot.":"No other selected uses of these three drawings in current trims.";
       }catch(e){set(trip,make("p",e.message));shared.textContent="";}
     };
     check.addEventListener("change",()=>{state.on=check.checked;area.hidden=!state.on;update();});
     pins.addEventListener("input",()=>{state.pins=pins.value;update();});
   }
   card.append(area);return card;
 }
 function update(){
   valid=null;save.disabled=true;output.value="";
   try{const i=M.interval(d,current,start.value,end.value);
     el("mapping").textContent="Source ["+i.source_start+", "+i.source_end+") · project ["+i.start+", "+i.end+") · both neighboring frames required.";
   }catch(e){el("mapping").textContent=e.message;}
   for(const s of states.values())if(s.preview)s.preview();
   try{
     const rows=[...states].filter(([,v])=>v.on).map(([layer,v])=>({layer,pins:v.pins}));
     valid=M.request(d,current.id,start.value,end.value,rows);
     output.value=JSON.stringify(valid,null,2)+"\n";save.disabled=false;
     note("Request ready to download. CLI preparation still checks exact source, actual artwork and pin coverage.");
   }catch(e){note(e.message,true);}
 }
 function renderSample(){
   const r=chosenSample;if(!r){set(el("shot-image"),make("p","No actual native sample from this shot. Rebuild with an explicit --frame."));el("sample-info").textContent="";return;}
   set(el("shot-image"),figure(r.preview,"Actual project F"+r.frame+" · "+r.file));
   el("sample-info").textContent=details(r.contributors)+" · Selected sample only; not a dynamically rendered frame.";
 }
 function choose(){
   current=M.getShot(d,sel.value);states.clear();const scene=M.getScene(d,current);
   [start.value,end.value]=M.defaults(d,current).map(String);
   el("shot-info").textContent="Scene "+current.scene+" · trim ["+current.start+", "+current.end+")";
   el("shared").textContent=scene.shots.length>1?"Shared source with: "+scene.shots.filter(x=>x!==current.id).join(", ")+". New pass isolates this shot.":"This source has one shot in this project.";
   const samples=d.samples.filter(r=>r.contributors.some(c=>c.shot===current.id));
   chosenSample=samples[0]||null;
   set(el("sample-nav"),...samples.map(r=>{const b=make("button","F"+r.frame);b.addEventListener("click",()=>{chosenSample=r;renderSample();});return b;}));
   renderSample();
   const eligible=scene.layers.filter(l=>l.eligible),other=scene.layers.filter(l=>!l.eligible);
   set(el("tracks"),...eligible.map(l=>layerCard(l,current)));
   set(el("other-tracks"),...other.map(l=>layerCard(l,current)));
   if(!eligible.length)el("tracks").append(make("p","No eligible standalone registered held banks in this shot."));
   update();
 }
 el("coverage").textContent=d.thumbnail_count+" of "+d.thumbnail_candidates+" eligible source drawings embedded. "+d.samples.length+" actual project samples; additional frames may be requested with --frame.";
 sel.addEventListener("change",choose);start.addEventListener("input",update);end.addEventListener("input",update);
 save.addEventListener("click",()=>{if(valid)download("artist-request.json",JSON.stringify(valid,null,2)+"\n");});
 choose();
})();
"""

BODY = """
<header><div class="eyebrow">Animei / Artist workspace</div><h1 id="title">Find the drawing. Review the change.</h1><p id="source"></p><small id="fingerprint"></small></header>
<main class="wrap">
<div id="select-mode" class="grid"><div>
<section class="panel"><h2>01 · Select a shot</h2><label class="field">Project shot<select id="shot"></select></label>
<p id="shot-info"></p><p id="shared" class="notice"></p><p id="coverage" class="muted"></p>
<div id="sample-nav" class="sample-nav"></div><div id="shot-image"></div><small id="sample-info"></small></section>
<section class="panel"><h2>02 · Choose the exposure interval</h2><div class="row"><label>First new project frame<input id="start" inputmode="numeric" type="number" min="0" step="1"></label><label>First restored frame<input id="end" inputmode="numeric" type="number" min="1" step="1"></label></div>
<p id="mapping"></p><small>Half-open interval; choose up to six changed frames. Original local surrounding drawings must differ.</small></section>
<section class="panel"><h2>04 · Prepare registered art</h2><p id="status" role="status" class="notice"></p><button id="download" class="primary" disabled>Download request JSON</button><textarea id="result" aria-label="Exact generated request JSON" readonly></textarea>
<ol class="steps"><li>In your local project directory run the explicit guarded preparation:</li></ol><pre>python -m anime_engine.artist_workspace prepare project.json artist-request.json --out pass</pre>
<ol class="steps" start="2"><li>Open pass/handoff/START-HERE.txt. Paint on copies of the layered ORAs. Export numbered PNGs to a separate drawings folder; hide guides.</li><li>Generate and inspect the actual before/after project plan.</li></ol>
<pre>python -m anime_engine.project_cels plan project.json pass/request.json pass/handoff drawings --out review
python -m anime_engine.artist_workspace review review --out visual-review</pre>
<p class="muted">Open visual-review/index.html. Only after real artist review, apply the exact accepted plan using the existing guarded CLI. No changes are made here.</p></section>
</div><div><section class="panel"><h2>03 · Choose one to four new drawing layers</h2><p class="muted">Inspect the source banks and explicit local pin coordinates. This is not a paint tool. Only standalone held PNG cels are supported.</p>
<div id="tracks"></div><details><summary>Other tracks (inspect only)</summary><div id="other-tracks"></div></details></section></div></div>
<section id="review-mode" hidden><div class="panel"><h2>Actual archived review frames</h2><p class="muted">Compare every archived frame, including adjacent and sampled shared-use frames. Pixel equality does not prove art quality. This viewer checks archived bytes and RGBA hashes; the guarded apply command independently re-renders and checks candidate drawings, sources, and review artifacts.</p>
<div id="review-nav" class="sample-nav"></div><p id="frame-label" role="status"></p><p id="review-info" class="muted"></p>
<div class="row"><button id="previous">Previous frame</button><button id="next">Next frame</button><button id="toggle">Candidate only</button></div><div class="pair" id="before-after"></div></div>
<div class="panel"><h2>Explicit approval only after visual inspection</h2><label class="field">Exact plan SHA-256<input id="plan-sha" readonly></label><p>Do not accept if the artwork, timing or continuity are wrong. Keep the original source and archived review untouched. The HTML never applies or approves a pass.</p>
<pre>python -m anime_engine.project_cels apply project.json pass/request.json pass/handoff drawings review --accept EXACT_PLAN_SHA256 --out revised-project
python -m anime_engine.shot_replace verify revised-project</pre></div></section>
</main>
"""


def _hash(text):
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def page(data):
    # Escape HTML raw-text terminators and keep data out of executable JS.
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    script = MODEL + DOM
    csp = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
           "connect-src 'none'; object-src 'none'; img-src data:; "
           "script-src 'sha256-" + _hash(script) + "'; style-src 'sha256-" + _hash(CSS) + "';")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta http-equiv="Content-Security-Policy" content="{csp}">'
            '<title>Animei artist workspace</title><style>' + CSS + '</style></head><body>'
            + BODY + '<script type="application/json" id="workspace-data">' + payload
            + '</script><script>' + script + '</script></body></html>')
