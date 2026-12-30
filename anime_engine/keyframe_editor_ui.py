"""Trusted static HTML/CSS/JS, data-only embedded source keys, no remote code."""
from __future__ import annotations
import base64
import hashlib
import json

CSS=r"""
:root{color-scheme:dark;--bg:#0d1520;--panel:#182637;--border:#3b5165;--text:#edf5f7;--muted:#aac0d0;--mint:#9fe0cd;--amber:#ffc47f;--error:#ffb5b5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,sans-serif}header{padding:24px clamp(14px,3vw,42px);border-bottom:1px solid var(--border)}h1,h2,h3,p{margin-top:0}h1{font-size:clamp(24px,3vw,36px);margin-bottom:4px}h2{font-size:19px;margin-bottom:10px}h3{font-size:15px;margin:14px 0 8px}small,.muted{color:var(--muted)}.eyebrow{color:var(--mint);text-transform:uppercase;letter-spacing:.14em;font-size:12px;font-weight:700}.wrap{max-width:1350px;margin:auto;padding:20px clamp(12px,3vw,32px)}.grid{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:16px;align-items:start}.panel{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:16px;min-width:0}.panel+ .panel{margin-top:14px}.row{display:flex;align-items:end;gap:8px;flex-wrap:wrap;margin:10px 0}.row>label{flex:1;min-width:84px}.field{display:flex;flex-direction:column;gap:3px;margin:8px 0}label{font-weight:550;font-size:13px}input,select,textarea,button{font:inherit;border:1px solid var(--border);background:#0f1b2a;color:var(--text);border-radius:6px;padding:8px;max-width:100%;min-height:40px}input,select{width:100%}button{cursor:pointer;font-weight:600;white-space:normal}button:hover:not(:disabled){border-color:var(--mint)}button:disabled{opacity:.5;cursor:not-allowed}button.primary{background:var(--mint);color:#0d2a23;border-color:var(--mint)}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid var(--amber);outline-offset:2px}input[type=checkbox]{width:18px;height:18px;min-height:0;accent-color:var(--mint)}.chart{width:100%;display:block;height:auto;background:#0e1c2a;border:1px solid var(--border);border-radius:8px}.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;margin:5px 0 12px}.before{color:#8fb9f2}.after{color:var(--amber)}.keys{max-height:290px;overflow:auto;border:1px solid var(--border);border-radius:8px}.keys table{width:100%;border-collapse:collapse;table-layout:fixed;font-size:13px}.keys th,.keys td{padding:5px;text-align:left;border-bottom:1px solid #293f50;overflow-wrap:anywhere}.keys th{position:sticky;top:0;background:#22374b}.keys th:first-child{width:48px}.queue{max-height:270px;overflow:auto;padding-left:24px}.queue li{border-bottom:1px solid #35495e;padding:6px;overflow-wrap:anywhere}.queue li button{margin-left:8px;font-size:12px;padding:4px 8px;min-height:28px}.notice{padding:10px;background:#0f1b2a;border-left:3px solid var(--mint);overflow-wrap:anywhere}.notice[data-error=true]{border-color:var(--error);color:var(--error)}textarea{width:100%;min-height:150px;font:12px/1.4 ui-monospace,monospace;resize:vertical}.source{overflow-wrap:anywhere;margin-bottom:0}.source small{display:block}.steps{padding-left:20px;color:var(--muted)}code{font:12px ui-monospace,monospace;overflow-wrap:anywhere}[hidden]{display:none!important}@media(max-width:800px){.grid{grid-template-columns:1fr}}@media(max-width:480px){.panel{padding:12px}.row{gap:6px}.keys th,.keys td{font-size:12px}.row>button{flex:1}}
"""

# Pure model code is separated from DOM code to allow standalone Node
# tests without requiring a browser runtime. Only trusted static JS runs.
MODEL=r"""
"use strict";
const AnimeiKeyframeModel=(()=>{
 const eases=["linear","smooth","ease-in","ease-out","hold"];
 const err=m=>{throw new Error(m);};
 const int=(v,lo,hi,label)=>{if(!Number.isInteger(v)||v<lo||v>hi)err(label+" must be an integer in ["+lo+", "+hi+"].");return v;};
 const number=(v,lo,hi,label)=>{if(typeof v!=="number"||!Number.isFinite(v)||v<lo||v>hi)err(label+" must be a finite number in ["+lo+", "+hi+"].");return v;};
 const bounds=channel=>channel==="opacity"?[0,1]:channel==="scale"?[.01,16]:[-100000,100000];
 const curve=(name,t)=>name==="hold"?0:name==="smooth"?t*t*(3-2*t):name==="ease-in"?t*t:name==="ease-out"?1-(1-t)*(1-t):t;
 const keyAt=(track,f)=>{const a=track.keys.filter(k=>k.frame===f);if(a.length!==1)err("Select one explicit integer-frame source key at "+f+".");return a[0];};
 function trackAt(d,layer,channel){const t=d.tracks.find(k=>k.layer===layer&&k.channel===channel);if(!t)err("Unknown selected track.");return t;}
 function evaluate(track,keys,frame,fps){
   const time=frame/fps,rows=keys.slice();
   if(!rows.length||rows[0].time!==0)rows.unshift({time:0,value:track.base,ease:"linear"});
   let i=0;while(i+1<rows.length&&rows[i+1].time<=time)i++;
   const a=rows[i],b=rows[i+1];if(!b)return a.value;
   const p=curve(b.ease,Math.max(0,Math.min(1,(time-a.time)/(b.time-a.time))));
   return a.value+(b.value-a.value)*p;
 }
 function parseInteger(s,lo,hi,label){if(typeof s!=="string"||!/^[-+]?\d+$/.test(s.trim()))err(label+" must be an integer.");return int(Number(s),lo,hi,label);}
 function parseNumber(s,lo,hi,label){
   if(typeof s!=="string"||!/^[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?$/.test(s.trim()))err(label+" must be a number.");
   return number(Number(s),lo,hi,label);
 }
 function preview(d,text){
   if(typeof text!=="string"||!text.trim())err("Enter review frame numbers.");
   const fields=text.split(",").map(s=>parseInteger(s,0,d.frames-1,"Review frame"));
   if(fields.length>d.limits.preview_frames||new Set(fields).size!==fields.length)err("Choose 1–"+d.limits.preview_frames+" distinct review frames.");
   return fields;
 }
 function allKeys(o,required,allowed=required){
   if(!o||typeof o!=="object"||Array.isArray(o)||required.some(k=>!Object.prototype.hasOwnProperty.call(o,k))||Object.keys(o).some(k=>!allowed.includes(k)))err("Malformed operation.");
 }
 function validate(d,ops,frames){
   if(!Array.isArray(ops)||ops.length<1||ops.length>d.limits.operations)err("Queue 1–"+d.limits.operations+" operations.");
   if(!Array.isArray(frames)||frames.length<1||frames.length>d.limits.preview_frames||new Set(frames).size!==frames.length)err("Select distinct review frames.");
   frames.forEach(f=>int(f,0,d.frames-1,"Review frame"));
   const by=new Map(),seen=new Set();
   for(const o of ops){
     const common=["op","layer","channel","frame"];
     if(o&&["move","copy"].includes(o.op))allKeys(o,[...common,"to"]);
     else if(o&&o.op==="set"){allKeys(o,common,[...common,"value","ease"]);if(!("value" in o)&&!("ease" in o))err("Set needs a value or easing.");}
     else err("Unsupported operation.");
     const track=trackAt(d,o.layer,o.channel),id=JSON.stringify([o.layer,o.channel]),f=int(o.frame,0,d.frames,"Source frame");
     const old=keyAt(track,f),marker=JSON.stringify([id,f]);if(seen.has(marker))err("One operation per source key: "+o.layer+"."+o.channel+" frame "+f+".");seen.add(marker);
     const next={...old};
     if(o.op==="move"||o.op==="copy"){
       const to=int(o.to,0,d.frames,"Destination");
       if(to===f)err("Destination must differ from source.");
       if(o.op==="move"&&f===0)err("Cannot move a frame-zero key.");
       next.time=to/d.fps;next.frame=to;
     }else{
       if("value" in o)next.value=number(o.value,...bounds(track.channel),"Value");
       if("ease" in o){if(!eases.includes(o.ease))err("Invalid easing.");next.ease=o.ease;}
       if(next.value===old.value&&next.ease===old.ease)err("Set must change a value or easing.");
     }
     if(!by.has(id))by.set(id,{track,changes:[]});by.get(id).changes.push({old,next,op:o.op});
   }
   const results=new Map();
   for(const [id,{track,changes}] of by){
     const removed=new Set(changes.filter(c=>c.op!=="copy").map(c=>c.old));
     const after=track.keys.filter(k=>!removed.has(k));
     for(const c of changes){
       if(after.some(k=>Math.abs(k.time-c.next.time)*d.fps<=d.limits.epsilon))err(track.layer+"."+track.channel+" destination occupied at frame "+c.next.frame+".");
       after.push(c.next);
     }
     after.sort((a,b)=>a.time-b.time);results.set(id,after);
   }
   return results;
 }
 function makeBatch(d,track,selected,mode,fields){
   if(!Array.isArray(selected)||!selected.length||new Set(selected).size!==selected.length)err("Select at least one explicit key.");
   selected.forEach(f=>int(f,0,d.frames,"Source frame"));
   const [lo,hi]=bounds(track.channel);
   let delta=null,value=null,ease=null,blend=0;
   if(mode==="move"||mode==="copy"){delta=parseInteger(fields.delta,-d.frames,d.frames,"Frame offset");if(delta===0)err("Use a nonzero frame offset.");}
   else if(mode==="set"){
     if(fields.value.trim()!=="")value=parseNumber(fields.value,lo,hi,"Value");
     if(fields.ease!==""){if(!eases.includes(fields.ease))err("Invalid easing.");ease=fields.ease;}
     if(value===null&&ease===null)err("Enter a value or choose easing.");
   }else if(mode==="sample"){
     delta=parseInteger(fields.delta,-d.frames,d.frames,"Sample offset");
     if(delta===0)err("Use a nonzero sample offset.");
     blend=parseInteger(fields.blend,0,Math.max(...selected)-Math.min(...selected),"Return frames");
   }else err("Unsupported action.");
   const end=Math.max(...selected),out=[];
   for(const f of selected.slice().sort((a,b)=>a-b)){
     const old=keyAt(track,f);
     const op={op:mode==="sample"?"set":mode,layer:track.layer,channel:track.channel,frame:f};
     if(mode==="move"||mode==="copy"){
       op.to=int(f+delta,0,d.frames,"Destination");
       if(mode==="move"&&f===0)err("Cannot move a frame-zero key.");
     }else if(mode==="set"){
       if(value!==null&&value!==old.value)op.value=value;
       if(ease!==null&&ease!==old.ease)op.ease=ease;
       if(!("value" in op)&&!("ease" in op))continue;
     }else {
       const sample=int(f+delta,0,d.frames,"Sample frame");
       const earlier=evaluate(track,track.keys,sample,d.fps);
       const t=blend?Math.max(0,Math.min(1,(f-(end-blend))/blend)):0;
       const w=t*t*(3-2*t);
       const v=number(earlier+(old.value-earlier)*w,lo,hi,"Sampled value");
       if(Math.abs(v-old.value)<=1e-10)continue;
       op.value=v;
     }
     out.push(op);
   }
   if(!out.length)err("No selected key changes.");
   return out;
 }
 function request(d,ops,frames){validate(d,ops,frames);return{version:1,operations:ops.map(o=>({...o})),preview_frames:frames.slice()};}
 return{eases,bounds,parseInteger,parseNumber,preview,validate,makeBatch,evaluate,request,keyAt};
})();
"""

DOM=r"""
(()=>{
 const d=JSON.parse(document.getElementById("editor-data").textContent),M=AnimeiKeyframeModel;
 const el=id=>document.getElementById(id),create=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);return n;};
 const trackSelect=el("track"),rangeStart=el("range-start"),rangeEnd=el("range-end"),action=el("action"),result=el("result"),download=el("download");
 let selected=new Set(),ops=[],active=0,validRequest=null;
 el("source").textContent=d.source+" · "+d.size.join(" × ")+" · "+d.fps+" fps · "+d.frames+" frames";
 el("fingerprint").textContent="Source SHA-256 "+d.source_sha256;
 d.tracks.forEach((t,i)=>{const o=create("option",t.layer+" · "+t.channel+" ("+t.keys.length+" keys)");o.value=String(i);trackSelect.appendChild(o);});
 M.eases.forEach(e=>{const o=create("option",e);o.value=e;el("easing").appendChild(o);});
 el("preview").value=Array.from(new Set([0,Math.floor((d.frames-1)/2),d.frames-1])).slice(0,d.limits.preview_frames).join(", ");
 el("preview-hint").textContent="1–"+d.limits.preview_frames+" distinct actual frame indices (0–"+(d.frames-1)+").";
 const current=()=>d.tracks[active];
 function note(msg,err=false){el("status").textContent=msg;el("status").dataset.error=String(err);}
 function resetRange(){rangeStart.value="0";rangeEnd.value=String(d.frames);rangeStart.max=rangeEnd.max=String(d.frames);selected.clear();}
 function keyList(){
   const t=current(),counts=new Map();t.keys.forEach(k=>counts.set(k.frame,(counts.get(k.frame)||0)+1));
   let a=0,b=d.frames;
   try{a=M.parseInteger(rangeStart.value,0,d.frames,"Range start");b=M.parseInteger(rangeEnd.value,a,d.frames,"Range end");}
   catch(e){selected.clear();el("keys-body").replaceChildren();selection();el("row-hint").textContent="Invalid range; no source keys selected.";note(e.message,true);return;}
   const rows=t.keys.filter(k=>k.time*d.fps>=a-1e-7&&k.time*d.fps<=b+1e-7);
   const table=el("keys-body");table.replaceChildren();
   // All rows are bounded by the generator; show only a manageable window.
   const visible=rows.slice(0,300);
   for(const k of visible){
     const tr=create("tr"),td=create("td"),cb=create("input");cb.type="checkbox";
     cb.setAttribute("aria-label","Select source key "+(k.frame===null?"off-grid":k.frame));
     cb.disabled=k.frame===null||counts.get(k.frame)!==1;cb.checked=selected.has(k.frame);
     cb.addEventListener("change",()=>{if(cb.checked)selected.add(k.frame);else selected.delete(k.frame);selection();});
     td.appendChild(cb);tr.appendChild(td);
     tr.appendChild(create("td",k.frame===null?"off-grid "+k.time.toFixed(5)+"s":k.frame));
     tr.appendChild(create("td",Number(k.value).toPrecision(6)));tr.appendChild(create("td",k.ease));table.appendChild(tr);
   }
   el("row-hint").textContent=rows.length+" keys in visible range"+(rows.length>300?"; first 300 shown; range select includes all.":"; off-grid/ambiguous keys cannot be edited.");
   selection();
 }
 function selection(){el("selection").textContent=selected.size+" selected source keys";}
 function selectRange(){
   const a=M.parseInteger(rangeStart.value,0,d.frames,"Range start"),b=M.parseInteger(rangeEnd.value,a,d.frames,"Range end");
   const t=current(),counts=new Map();t.keys.forEach(k=>counts.set(k.frame,(counts.get(k.frame)||0)+1));
   selected=new Set(t.keys.filter(k=>k.frame!==null&&k.frame>=a&&k.frame<=b&&counts.get(k.frame)===1).map(k=>k.frame));
   keyList();
 }
 function actionFields(){
   const mode=action.value;
   el("set-fields").hidden=mode!=="set";
   el("offset-fields").hidden=mode==="set";
   el("sample-fields").hidden=mode!=="sample";
   el("offset-label").textContent=mode==="sample"?"Sample at frame + offset (−6 delays values)":"Destination = source frame + offset";
 }
 function plot(after){
   const svg=el("chart");svg.replaceChildren();
   const t=current(),key=t.keys,sets=after||key;
   const all=[...key,...sets].map(k=>k.value);all.push(t.base);
   let lo=Math.min(...all),hi=Math.max(...all);if(hi-lo<1e-9){lo-=.5;hi+=.5;}
   const x=f=>54+f/d.frames*880,y=v=>172-(v-lo)/(hi-lo)*144;
   const tag=(name,attrs,text)=>{const n=document.createElementNS("http://www.w3.org/2000/svg",name);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=String(text);svg.appendChild(n);return n;};
   for(let i=0;i<=4;i++){const f=Math.round(i*d.frames/4);tag("line",{x1:x(f),x2:x(f),y1:28,y2:172,stroke:"#334758"});tag("text",{x:x(f),y:192,fill:"#aac0d0","font-size":12,"text-anchor":"middle"},f);}
   tag("text",{x:5,y:29,fill:"#aac0d0","font-size":12},hi.toPrecision(4));tag("text",{x:5,y:172,fill:"#aac0d0","font-size":12},lo.toPrecision(4));
   const count=Math.min(d.frames,500);
   for(const [rows,col] of (after?[[key,"#8fb9f2"],[sets,"#ffc47f"]]:[[key,"#8fb9f2"]])){
     let points=[];for(let i=0;i<=count;i++){const f=i*d.frames/count;points.push(x(f)+","+y(M.evaluate(t,rows,f,d.fps)));}
     tag("polyline",{points:points.join(" "),fill:"none",stroke:col,"stroke-width":2});
     // Frame markers are bounded by the source track cap.
     for(const k of rows)tag("circle",{cx:x(k.time*d.fps),cy:y(k.value),r:2,fill:col});
   }
 }
 function sync(){
   const queue=el("queue");queue.replaceChildren();
   ops.forEach((o,i)=>{const s=o.op+" "+o.layer+"."+o.channel+" f"+o.frame+(("to" in o)?" → "+o.to:"")+(("value" in o)?" = "+Number(o.value).toPrecision(6):"")+(("ease" in o)?" · "+o.ease:"");
     const li=create("li",s),b=create("button","Remove");b.type="button";b.setAttribute("aria-label","Remove operation "+(i+1));b.addEventListener("click",()=>{ops.splice(i,1);sync();});li.appendChild(b);queue.appendChild(li);
   });
   el("queue-count").textContent=ops.length+" queued / "+d.limits.operations+" max";
   try{
     const frames=M.preview(d,el("preview").value);
     const request=M.request(d,ops,frames);const tracks=M.validate(d,ops,frames);
     validRequest=request;result.value=JSON.stringify(request,null,2)+"\n";download.disabled=false;el("select-json").disabled=false;
     note("Request valid against this snapshot. Download, then use the guarded CLI to create a plan.");
     plot(tracks.get(JSON.stringify([current().layer,current().channel])));
   }catch(e){validRequest=null;result.value="";download.disabled=true;el("select-json").disabled=true;note(ops.length?e.message:"Select source keys and queue an action.",ops.length>0);plot(null);}
 }
 trackSelect.addEventListener("change",()=>{active=Number(trackSelect.value);resetRange();keyList();sync();});
 el("show-range").addEventListener("click",()=>{keyList();});
 el("select-range").addEventListener("click",()=>{try{selectRange();}catch(e){selected.clear();keyList();note(e.message,true);}});
 el("clear-selection").addEventListener("click",()=>{selected.clear();keyList();});
 action.addEventListener("change",actionFields);
 el("queue-action").addEventListener("click",()=>{
   try{
     const batch=M.makeBatch(d,current(),Array.from(selected),action.value,{delta:el("offset").value,value:el("value").value,ease:el("easing").value,blend:el("blend").value});
     if(ops.length+batch.length>d.limits.operations)throw new Error("Operation budget exceeded.");
     const marks=new Set(ops.map(o=>JSON.stringify([o.layer,o.channel,o.frame])));
     if(batch.some(o=>marks.has(JSON.stringify([o.layer,o.channel,o.frame]))))throw new Error("A selected source key already has an operation; remove it first.");
     ops.push(...batch);sync();
   }catch(e){note("Action not queued: "+e.message+" Existing queue unchanged.",true);}
 });
 el("clear-queue").addEventListener("click",()=>{ops=[];sync();});
 el("preview").addEventListener("input",sync);
 el("select-json").addEventListener("click",()=>{if(validRequest){result.focus();result.select();}});
 download.addEventListener("click",()=>{
   if(!validRequest)return;
   const blob=new Blob([JSON.stringify(validRequest,null,2)+"\n"],{type:"application/json"});
   const url=URL.createObjectURL(blob),a=create("a");a.href=url;a.download="keyframe-edit-request.json";document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 });
 resetRange();actionFields();keyList();sync();
})();
"""

JS=MODEL+"\n"+DOM
HTML=r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{{CSP}}">
<title>Animei · Keyframe request editor</title><style>{{CSS}}</style></head>
<body><header><p class="eyebrow">Animei / offline studio</p><h1>Keyframe request editor</h1><p class="source" id="source"></p><small id="fingerprint"></small></header>
<main class="wrap"><div class="grid"><section class="panel"><h2>1. Select source keys</h2>
<label class="field" for="track">Control / channel<select id="track"></select></label>
<svg id="chart" class="chart" viewBox="0 0 960 205" role="img" aria-label="Sampled before and queued-after transform curves"></svg>
<div class="legend"><span class="before">● Original</span><span class="after">● Queued after (valid request)</span></div>
<div class="row"><label for="range-start">First frame<input id="range-start" type="number" min="0" step="1"></label><label for="range-end">Last frame (inclusive)<input id="range-end" type="number" min="0" step="1"></label><button type="button" id="show-range">Show range</button><button type="button" id="select-range">Select range</button><button type="button" id="clear-selection">Clear selection</button></div>
<p id="selection" class="muted"></p><small id="row-hint"></small>
<div class="keys"><table><thead><tr><th>Pick</th><th>Frame</th><th>Value</th><th>Easing</th></tr></thead><tbody id="keys-body"></tbody></table></div>
<h2>2. Queue an action</h2>
<label class="field" for="action">Action<select id="action"><option value="set">Set selected values / easing</option><option value="move">Move selected keys by frames</option><option value="copy">Copy selected keys by frames</option><option value="sample">Sample source values at frame offset</option></select></label>
<div id="set-fields" class="row"><label for="value">Value (blank keeps source)<input id="value" inputmode="decimal" placeholder="e.g. 0.5"></label><label for="easing">Easing<select id="easing"><option value="">Keep source</option></select></label></div>
<div id="offset-fields" hidden><label for="offset" id="offset-label"></label><input id="offset" type="number" step="1" value="0"></div>
<div id="sample-fields" hidden><label for="blend">Smooth return to source over final N frames (0 = none)</label><input id="blend" type="number" min="0" step="1" value="0"><small>Sampling creates explicit set-value operations. It does not move keys or infer other tracks.</small></div>
<div class="row"><button class="primary" type="button" id="queue-action">Queue selected action</button></div>
<p class="muted">All selections refer to original explicit keys. Move/copy conflicts are checked against the entire queue. A temporary collision is permitted while building a swap, but download stays disabled.</p></section>
<div><section class="panel"><h2>3. Review request</h2><p id="queue-count"></p><ol id="queue" class="queue"></ol><button type="button" id="clear-queue">Clear queue</button>
<label class="field" for="preview">Native review frames (comma separated)<input id="preview" inputmode="numeric"></label><small id="preview-hint"></small>
<p id="status" class="notice" role="status" aria-live="polite"></p><label class="field" for="result">Request JSON<textarea id="result" readonly spellcheck="false"></textarea></label>
<div class="row"><button type="button" id="select-json" disabled>Select JSON</button><button class="primary" type="button" id="download" disabled>Download request JSON</button></div></section>
<section class="panel"><h2>4. Apply only after review</h2><ol class="steps"><li>Keep the original scene and drawings. This page never writes them.</li><li>Use the downloaded request with <code>python -m anime_engine.keyframe_edit plan SCENE REQUEST --out plan.json</code>.</li><li>Review the bound plan, then explicitly run <code>python -m anime_engine.keyframe_edit apply SCENE plan.json --out NEW_FOLDER</code>.</li><li>Inspect the generated native before/after and render a preview. Retest any edited constraints.</li></ol><p class="muted">The page edits numeric request data only; it is not a live scene renderer. A visually correct curve does not establish correct grips, IK, contact or timing.</p></section></div></div></main>
<script type="application/json" id="editor-data">{{DATA}}</script><script>{{JS}}</script></body></html>"""


def page(data):
    # One-pass replacements: untrusted label text cannot introduce a
    # second template replacement or terminate the inert JSON block.
    literal=json.dumps(data,ensure_ascii=True,separators=(",",":"),allow_nan=False)
    literal=literal.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    digest=base64.b64encode(hashlib.sha256(JS.encode()).digest()).decode()
    style=base64.b64encode(hashlib.sha256(CSS.encode()).digest()).decode()
    csp=f"default-src 'none'; script-src 'sha256-{digest}'; style-src 'sha256-{style}'; connect-src 'none'; img-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none';"
    import re
    parts={"CSP":csp,"CSS":CSS,"DATA":literal,"JS":JS}
    return re.sub(r"\{\{(CSP|CSS|DATA|JS)\}\}",lambda m:parts[m[1]],HTML)
