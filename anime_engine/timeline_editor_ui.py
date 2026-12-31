"""Trusted static timeline request builder; embedded data is inert."""
from __future__ import annotations
import base64
import hashlib
import json
import re

CSS=r"""
:root{color-scheme:dark;--bg:#0d1520;--panel:#182637;--border:#3b5165;--text:#edf5f7;--muted:#aac0d0;--mint:#9fe0cd;--amber:#ffc47f;--error:#ffb5b5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,sans-serif}header{padding:24px clamp(12px,3vw,36px);border-bottom:1px solid var(--border)}h1,h2,h3,p{margin-top:0}h1{font-size:clamp(24px,3vw,36px);margin-bottom:5px}h2{font-size:18px;margin-bottom:12px}h3{font-size:15px;margin-bottom:4px}.eyebrow{color:var(--mint);text-transform:uppercase;letter-spacing:.14em;font-size:12px;font-weight:700}small,.muted{color:var(--muted)}.source,small{overflow-wrap:anywhere}.wrap{max-width:1300px;margin:auto;padding:20px clamp(12px,3vw,30px)}.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;align-items:start}.panel{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:16px;min-width:0}.panel+.panel{margin-top:14px}.shot-card{border:1px solid var(--border);border-radius:8px;padding:12px;margin:10px 0;min-width:0}.heading{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}.heading>div:first-child{min-width:0;overflow-wrap:anywhere}.row{display:flex;align-items:end;gap:8px;flex-wrap:wrap;margin:8px 0}.row>label{flex:1;min-width:90px}.field{display:flex;flex-direction:column;gap:4px;margin:8px 0}label{font-weight:600;font-size:13px}input,select,textarea,button{font:inherit;border:1px solid var(--border);background:#0e1b2a;color:var(--text);border-radius:6px;padding:8px;min-height:40px;max-width:100%}input,select{width:100%}input[type=checkbox]{width:18px;height:18px;min-height:0;accent-color:var(--mint)}button{cursor:pointer;font-weight:650}button:disabled{opacity:.5;cursor:not-allowed}button.primary{background:var(--mint);color:#102820;border-color:var(--mint)}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid var(--amber);outline-offset:2px}.notice{padding:10px;background:#0f1b2a;border-left:3px solid var(--mint);overflow-wrap:anywhere}.notice[data-error=true]{border-color:var(--error);color:var(--error)}.audio-ack{display:flex;align-items:start;gap:9px;padding:10px;border:1px solid var(--border);border-radius:8px;margin:12px 0}.audio-ack>input{flex:0 0 18px}.chart{width:100%;height:auto;display:block;background:#0d1a28;border:1px solid var(--border);border-radius:7px}.scroll{overflow:auto;max-height:350px;border:1px solid var(--border);border-radius:7px;margin:8px 0}table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:7px;text-align:left;border-bottom:1px solid #30465d;vertical-align:top;overflow-wrap:anywhere}th{position:sticky;top:0;background:#22374b}textarea{width:100%;min-height:180px;resize:vertical;font:12px/1.45 ui-monospace,monospace}.steps{padding-left:20px;color:var(--muted)}code{font:12px ui-monospace,monospace;overflow-wrap:anywhere}@media(max-width:850px){.grid{grid-template-columns:1fr}}@media(max-width:480px){.panel{padding:11px}.row>label{min-width:85px}.heading button{font-size:13px}table{font-size:12px}}
"""

MODEL=r"""
"use strict";
const AnimeiTimelineModel=(()=>{
 const err=m=>{throw new Error(m);};
 const integer=(v,min,max,label)=>{
  if(typeof v==="string"){if(!/^\d+$/.test(v.trim()))err(label+" must be a whole frame number.");v=Number(v);}
  if(!Number.isInteger(v)||v<min||v>max)err(label+" must be in ["+min+", "+max+"].");return v;
 };
 const initial=d=>d.shots.map(s=>({id:s.id,start:String(s.start),end:String(s.end),dissolve:String(s.dissolve),dissolve_alpha:s.dissolve_alpha}));
 const gcd=(a,b)=>{while(b){const t=a%b;a=b;b=t;}return a;};
 const frac=(a,b)=>{const g=gcd(a,b);return[a/g,b/g];};
 function sampleAt(frame,fps){
  const n=frame*48000,q=Math.floor(n/fps),r=n%fps;
  return q+(r*2>fps||(r*2===fps&&q%2===1)?1:0);
 }
 function timeline(d,rows){
  if(!Array.isArray(rows)||rows.length!==d.shots.length)err("Order must contain every existing shot.");
  const originals=new Map(d.shots.map(s=>[s.id,s])),seen=new Set(),out=[];
  let cursor=0;
  for(const row of rows){
   if(!row||!originals.has(row.id)||seen.has(row.id))err("Each existing shot must occur exactly once.");
   seen.add(row.id);
   const original=originals.get(row.id),name=row.id;
   const start=integer(row.start,0,original.source_frames-1,name+" source start");
   const end=integer(row.end,start+1,original.source_frames,name+" source end");
   const dissolve=integer(row.dissolve,0,d.limits.max_dissolve,name+" overlap");
   const mode=row.dissolve_alpha;
   if(!["straight","premultiplied"].includes(mode))err(name+" has invalid alpha mode.");
   const previous=out[out.length-1],length=end-start;
   if(dissolve){
    if(!previous)err("First shot cannot have an incoming dissolve.");
    if(previous.dissolve+dissolve>=previous.end-previous.start||dissolve>=length)
      err("Dissolve must leave pure frames of both shots; no triple overlap.");
   }
   const ts=cursor-dissolve,te=ts+length;
   if(te>d.limits.max_frames)err("Project exceeds the frame budget.");
   out.push({id:name,scene:original.scene,start,end,dissolve,dissolve_alpha:dissolve?mode:"straight",timeline_start:ts,timeline_end:te});
   cursor=te;
  }
  for(const c of d.audio.clips)if(c.timeline_end>cursor)err("Audio clip "+c.id+" ends at "+c.timeline_end+"; proposed project ends at "+cursor+". Edit audio separately or keep enough frames.");
  return {shots:out,frames:cursor};
 }
 function contributors(t,frame){
  if(frame<0||frame>=t.frames)return null;
  let lo=0,hi=t.shots.length;
  while(lo<hi){let m=(lo+hi)>>1;if(t.shots[m].timeline_end<=frame)lo=m+1;else hi=m;}
  const s=t.shots[lo],next=t.shots[lo+1],part=(shot,weight)=>({shot:shot.id,scene:shot.scene,source_frame:shot.start+frame-shot.timeline_start,weight});
  if(next&&next.timeline_start<=frame){
   const n=frame-next.timeline_start+1,den=next.dissolve+1;
   return {contributors:[part(s,frac(den-n,den)),part(next,frac(n,den))],alpha_mode:next.dissolve_alpha};
  }
  return {contributors:[part(s,[1,1])],alpha_mode:null};
 }
 function mappingRanges(a,b){
  const rows=[];
  for(let f=0;f<Math.max(a.frames,b.frames);f++){
   let x=contributors(a,f),y=contributors(b,f);
   const kind=x===null?"after_only":y===null?"before_only":JSON.stringify(x)===JSON.stringify(y)?"unchanged_mapping":"changed_mapping";
   const last=rows[rows.length-1];
   if(last&&last.kind===kind)last.end=f+1;else rows.push({kind,start:f,end:f+1});
  }
  return rows;
 }
 function reviewFrames(d,a,b,text){
  if(typeof text!=="string"||!text.trim())err("Enter native review frame numbers.");
  const f=text.split(",").map(x=>integer(x,0,Math.max(a.frames,b.frames)-1,"Review frame"));
  if(f.length>d.limits.review_frames||new Set(f).size!==f.length)err("Choose 1–8 distinct review frames.");
  f.sort((x,y)=>x-y);
  const count=f.reduce((n,x)=>n+Number(x<a.frames)+Number(x<b.frames),0);
  if(count*d.canvas[0]*d.canvas[1]>d.limits.review_pixels)err("Native review exceeds the combined pixel limit; choose fewer anchors.");
  return f;
 }
 function request(d,a,b,frames,ack,ranges=mappingRanges(a,b)){
  if(!ranges.some(r=>r.kind!=="unchanged_mapping"))err("No timeline mapping changes yet.");
  if(typeof ack!=="boolean"||d.audio.kind!=="silent"&&!ack)err("Acknowledge that audio remains at absolute project time.");
  const old=new Map(a.shots.map(s=>[s.id,s])),edits=[];
  for(const s of b.shots){
   const x=old.get(s.id),set={};
   for(const k of ["start","end","dissolve"])if(x[k]!==s[k])set[k]=s[k];
   if(s.dissolve>0&&x.dissolve_alpha!==s.dissolve_alpha)set.dissolve_alpha=s.dissolve_alpha;
   if(Object.keys(set).length)edits.push({id:s.id,set});
  }
  const output={version:1,edits,review_frames:frames.slice(),acknowledge_audio_timeline:ack};
  const order=b.shots.map(s=>s.id);
  if(order.some((id,i)=>id!==a.shots[i].id))output.order=order;
  if(!edits.length&&!output.order)err("No timeline edit to download.");
  return output;
 }
 return{initial,timeline,contributors,mappingRanges,reviewFrames,request,sampleAt};
})();
"""

DOM=r"""
(()=>{
 const d=JSON.parse(document.getElementById("editor-data").textContent),M=AnimeiTimelineModel;
 const el=id=>document.getElementById(id),make=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);return n;};
 const original=M.timeline(d,M.initial(d)),palette=["#5e9bb7","#9bbf98","#bf9c70","#a58bc8","#61b7b0","#bc8794"];
 let rows=M.initial(d),valid=null;
 const output=el("result"),download=el("download"),ack=el("ack");
 el("source").textContent=d.source+" · "+d.canvas.join(" × ")+" · "+d.fps+" fps · "+d.frames+" frames";
 el("fingerprint").textContent="Source revision SHA-256 "+d.source_revision_sha256;
 el("audio").textContent=d.audio.kind==="silent"?"Silent project":d.audio.kind==="master"?"Local master WAV remains at project time zero.":d.audio.clips.map(c=>c.id+" ["+c.timeline_start+", "+c.timeline_end+")").join(" · ");
 ack.disabled=d.audio.kind==="silent";ack.checked=false;
 const defaults=[0,...original.shots.slice(1).map(s=>s.timeline_start),original.frames-1];
 el("anchors").value=[...new Set(defaults)].slice(0,Math.min(8,Math.floor(d.limits.review_pixels/(2*d.canvas[0]*d.canvas[1])))).join(", ");
 const note=(text,error=false)=>{el("status").textContent=text;el("status").dataset.error=String(error);};
 function label(mapping){
  if(!mapping)return "Outside project";
  return mapping.contributors.map(c=>c.shot+" · F"+c.source_frame+" ("+c.weight.join("/")+")").join(" + ")+(mapping.alpha_mode?" · "+mapping.alpha_mode:"");
 }
 function table(body,rows){
  body.replaceChildren();
  for(const values of rows){const tr=make("tr");for(const value of values)tr.appendChild(make("td",value));body.appendChild(tr);}
 }
 function chart(after){
  const svg=el("chart");svg.replaceChildren();
  const width=720,padding=76,max=Math.max(original.frames,after?after.frames:0),scale=(width-padding-10)/max;
  const tag=(name,attrs,text)=>{const n=document.createElementNS("http://www.w3.org/2000/svg",name);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=String(text);svg.appendChild(n);};
  for(const [index,t] of [[0,original],[1,after]]){
   const y=14+index*50;
   tag("text",{x:8,y:y+19,fill:"#aac0d0","font-size":12},index?"Proposed":"Original");
   if(!t)continue;
   for(const s of t.shots){
    const i=d.shots.findIndex(v=>v.id===s.id),x=padding+s.timeline_start*scale,w=Math.max(.5,(s.timeline_end-s.timeline_start)*scale);
    tag("rect",{x,y,width:w,height:28,fill:palette[i%palette.length],stroke:"#0d1520","stroke-width":1});
    if(s.dissolve)tag("rect",{x,y,width:s.dissolve*scale,height:28,fill:"#ffc47f",opacity:.65});
    if(w>48)tag("text",{x:x+4,y:y+18,fill:"#101b29","font-size":11},s.id.slice(0,Math.floor(w/8)));
   }
  }
 }
 function sync(){
  valid=null;download.disabled=true;el("select-json").disabled=true;output.value="";
  let after;
  try{
   after=M.timeline(d,rows);
   const ranges=M.mappingRanges(original,after);
   el("duration").textContent=original.frames+" → "+after.frames+" frames · "+(original.frames/d.fps).toFixed(3)+" → "+(after.frames/d.fps).toFixed(3)+" s"+(d.audio.kind==="silent"?"":" · "+M.sampleAt(original.frames,d.fps)+" → "+M.sampleAt(after.frames,d.fps)+" audio timeline samples");
   chart(after);table(el("ranges"),ranges.map(r=>[r.kind.replaceAll("_"," "),r.start+"–"+r.end]));
   try{
    table(el("anchors-body"),[]);
    const frames=M.reviewFrames(d,original,after,el("anchors").value);
    table(el("anchors-body"),frames.map(f=>[f,label(M.contributors(original,f)),label(M.contributors(after,f))]));
    valid=M.request(d,original,after,frames,ack.checked,ranges);
    output.value=JSON.stringify(valid,null,2)+"\n";download.disabled=false;el("select-json").disabled=false;
    note("Structurally valid request against this snapshot. Run the guarded CLI for authoritative source, native frame and asset-budget validation.");
   }catch(e){note(e.message,true);}
  }catch(e){el("duration").textContent="Proposed timeline invalid";chart(null);table(el("ranges"),[]);table(el("anchors-body"),[]);note(e.message,true);}
 }
 function renderRows(){
  const list=el("shots");list.replaceChildren();
  rows.forEach((row,index)=>{
   const meta=d.shots.find(s=>s.id===row.id),card=make("article"),head=make("div"),title=make("div"),buttons=make("div");
   card.className="shot-card";head.className="heading";
   title.appendChild(make("h3",(index+1)+". "+row.id));const detail=make("small",meta.scene+" · "+meta.source_frames+" source frames");title.appendChild(detail);
   for(const [caption,offset] of [["Up",-1],["Down",1]]){
    const b=make("button",caption);b.type="button";b.disabled=index+offset<0||index+offset>=rows.length;
    b.setAttribute("aria-label","Move "+row.id+" "+caption.toLowerCase());
    b.addEventListener("click",()=>{const j=index+offset;if(j<0||j>=rows.length)return;[rows[index],rows[j]]=[rows[j],rows[index]];renderRows();sync();});buttons.appendChild(b);
   }
   head.appendChild(title);head.appendChild(buttons);card.appendChild(head);
   const fields=make("div");fields.className="row";
   const alpha=make("select");alpha.setAttribute("aria-label",row.id+" alpha mode");
   for(const value of ["straight","premultiplied"]){const o=make("option",value);o.value=value;alpha.appendChild(o);}alpha.value=row.dissolve_alpha;alpha.disabled=/^0+$/.test(row.dissolve.trim());
   alpha.addEventListener("change",()=>{row.dissolve_alpha=alpha.value;sync();});
   for(const [key,title,max] of [["start","Source start",meta.source_frames-1],["end","Source end (exclusive)",meta.source_frames],["dissolve","Incoming dissolve",d.limits.max_dissolve]]){
    const label=make("label",title),input=make("input");input.type="number";input.min="0";input.max=String(max);input.step="1";input.value=row[key];input.setAttribute("aria-label",row.id+" "+key);
    input.addEventListener("input",()=>{row[key]=input.value;if(key==="dissolve"){alpha.disabled=/^0+$/.test(input.value.trim());if(alpha.disabled){row.dissolve_alpha="straight";alpha.value="straight";}}sync();});
    label.appendChild(input);fields.appendChild(label);
   }
   const lab=make("label","Alpha mode");lab.appendChild(alpha);fields.appendChild(lab);card.appendChild(fields);list.appendChild(card);
  });
 }
 el("reset").addEventListener("click",()=>{rows=M.initial(d);ack.checked=false;renderRows();sync();});
 el("anchors").addEventListener("input",()=>{table(el("anchors-body"),[]);sync();});
 ack.addEventListener("change",sync);
 el("select-json").addEventListener("click",()=>{if(valid){output.focus();output.select();}});
 download.addEventListener("click",()=>{
  if(!valid)return;const blob=new Blob([JSON.stringify(valid,null,2)+"\n"],{type:"application/json"});
  const url=URL.createObjectURL(blob),a=make("a");a.href=url;a.download="timeline-edit-request.json";document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 });
 renderRows();sync();
})();
"""
JS=MODEL+"\n"+DOM
HTML=r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{{CSP}}"><title>Animei · Timeline request editor</title><style>{{CSS}}</style></head>
<body><header><p class="eyebrow">Animei / offline studio</p><h1>Timeline request editor</h1><p class="source" id="source"></p><small id="fingerprint"></small></header>
<main class="wrap"><div class="grid"><section class="panel"><h2>1. Arrange existing shots</h2><p class="muted">Trim in source frames, reorder with Up/Down and edit incoming dissolves. IDs and source artwork are read-only.</p><button id="reset" type="button">Restore original arrangement</button><div id="shots"></div></section>
<div><section class="panel"><h2>2. Inspect proposed timeline</h2><p id="duration" aria-live="polite"></p><svg id="chart" viewBox="0 0 720 108" class="chart" role="img" aria-label="Original and proposed timeline shot spans, amber indicates each incoming dissolve"></svg><p class="muted">Shot spans are structural previews, not rendered images. Amber marks incoming overlap.</p>
<div class="scroll"><table><thead><tr><th>Mapping</th><th>Project frames [start, end)</th></tr></thead><tbody id="ranges"></tbody></table></div>
<label class="field" for="anchors">Native review anchors (comma-separated project frames)<input id="anchors" inputmode="numeric"></label>
<div class="scroll"><table><thead><tr><th>Frame</th><th>Original contributors</th><th>Proposed contributors</th></tr></thead><tbody id="anchors-body"></tbody></table></div></section>
<section class="panel"><h2>3. Download request</h2><p id="audio"></p><label class="audio-ack" for="ack"><input type="checkbox" id="ack">I acknowledge that audio stays at absolute project time; changed visual mapping may desynchronize dialogue or action. No automatic audio retiming.</label>
<p id="status" class="notice" role="status" aria-live="polite"></p><label class="field" for="result">Request JSON<textarea id="result" readonly spellcheck="false"></textarea></label>
<div class="row"><button id="select-json" type="button" disabled>Select JSON</button><button id="download" class="primary" type="button" disabled>Download request JSON</button></div></section>
<section class="panel"><h2>4. Create and apply guarded plan</h2><ol class="steps"><li>Keep this snapshot's original project and assets.</li><li>Run <code>python -m anime_engine.timeline_edit plan PROJECT --request REQUEST.json --out NEW_PLAN_FOLDER</code>.</li><li>Inspect actual native before/after frames and source mapping. Then explicitly run <code>python -m anime_engine.timeline_edit apply PROJECT --request REQUEST.json --plan NEW_PLAN_FOLDER/plan.json --out NEW_PROJECT_FOLDER</code>.</li><li>Run <code>python -m anime_engine.timeline_edit verify NEW_PROJECT_FOLDER</code> and review actual video/audio playback.</li></ol><p class="muted">This offline page cannot modify or apply a project. The guarded CLI is authoritative for actual source revision, decoded asset budget and native pixel review.</p></section></div></div></main>
<script type="application/json" id="editor-data">{{DATA}}</script><script>{{JS}}</script></body></html>"""


def page(data):
    literal=json.dumps(data,ensure_ascii=True,separators=(",",":"),allow_nan=False)
    literal=literal.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    digest=base64.b64encode(hashlib.sha256(JS.encode()).digest()).decode()
    style=base64.b64encode(hashlib.sha256(CSS.encode()).digest()).decode()
    csp=f"default-src 'none'; script-src 'sha256-{digest}'; style-src 'sha256-{style}'; connect-src 'none'; img-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none';"
    parts={"CSP":csp,"CSS":CSS,"DATA":literal,"JS":JS}
    return re.sub(r"\{\{(CSP|CSS|DATA|JS)\}\}",lambda m:parts[m[1]],HTML)
