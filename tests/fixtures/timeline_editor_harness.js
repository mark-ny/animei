// Trusted optional Node >=18 simulated DOM harness, not a browser.
"use strict";
const fs=require("node:fs");
const vm=require("node:vm");
const assert=require("node:assert/strict");
const crypto=require("node:crypto");

function openEditor(html,expectedHash){
 const dataMatch=html.match(/<script type="application\/json" id="editor-data">([\s\S]*?)<\/script>/);
 const codeMatch=html.match(/<script>([\s\S]*?)<\/script>/);
 if(!dataMatch||!codeMatch||!/^[0-9a-f]{64}$/.test(expectedHash||"")||
    crypto.createHash("sha256").update(codeMatch[1]).digest("hex")!==expectedHash)
    throw Error("Only explicitly trusted generated timeline template may execute.");
 const d=JSON.parse(dataMatch[1]),nodes=new Map();
 let saved=null,clicks=0;
 class Element{
   constructor(name){this.name=name;this.value="";this.textContent="";this.children=[];this.dataset={};this.attributes={};this.events={};this.disabled=false;this.checked=false;}
   appendChild(x){this.children.push(x);return x;}
   replaceChildren(){this.children=[];}
   setAttribute(k,v){this.attributes[k]=String(v);}
   addEventListener(k,fn){this.events[k]=fn;}
   dispatch(k){if(this.events[k])return this.events[k]({target:this});}
   click(){if(this.disabled)return;if(this.name==="a"&&this.download){assert.equal(this.download,"timeline-edit-request.json");assert.equal(this.href,"blob:mock");clicks++;return;}return this.dispatch("click");}
   remove(){}
   focus(){}
   select(){}
 }
 for(const m of html.matchAll(/\bid="([^"]+)"/g))nodes.set(m[1],new Element(m[1]));
 nodes.get("editor-data").textContent=dataMatch[1];
 const doc={getElementById:id=>{if(!nodes.has(id))throw Error("missing "+id);return nodes.get(id);},createElement:n=>new Element(n),
            createElementNS:(ns,n)=>{assert.equal(ns,"http://www.w3.org/2000/svg");return new Element(n);},body:new Element("body")};
 const ctx={document:doc,Blob,URL:{createObjectURL:b=>{saved=b;return "blob:mock";},revokeObjectURL:()=>{}},setTimeout:()=>0};
 vm.createContext(ctx);vm.runInContext(codeMatch[1]+"\n;globalThis.model=AnimeiTimelineModel;",ctx);
 function read(id){return doc.getElementById(id);}
 function find(label){
  const queue=[read("shots")];
  while(queue.length){const n=queue.shift();if(n.attributes["aria-label"]===label)return n;queue.push(...n.children);}
  throw Error("No element "+label);
 }
 function set(label,value,event="input"){const n=find(label);n.value=String(value);n.dispatch(event);}
 function anchors(value){const n=read("anchors");n.value=value;n.dispatch("input");}
 function ack(value){const n=read("ack");n.checked=value;n.dispatch("change");}
 async function download(){const old=clicks;read("download").click();if(clicks!==old+1||!saved)throw Error("download did not fire");return JSON.parse(await saved.text());}
 return{d,model:ctx.model,read,find,set,anchors,ack,download,clicks:()=>clicks};
}
module.exports={openEditor};

if(require.main===module){
(async()=>{
 const ui=openEditor(fs.readFileSync(process.argv[2],"utf8"),process.argv[5]),{d,model:M,read,set,anchors,ack,find}=ui;
 const mode=process.argv[3];
 if(mode==="hostile"){
   assert(read("source").textContent.startsWith(d.source));
   const card=read("shots").children[0];
   assert.equal(card.children[0].children[0].children[1].textContent,d.shots[0].scene+" · "+d.shots[0].source_frames+" source frames");
   assert(read("download").disabled);assert.equal(ui.clicks(),0);
   console.log("Hostile labels remained literal text in simulated DOM; no browser claim.");return;
 }
 const names=d.shots.map(s=>s.id),first=names[0],second=names[1];
 assert(read("download").disabled);read("download").click();assert.equal(ui.clicks(),0);
 if(mode==="fixture"||mode==="fixture-reorder"){
   assert.deepEqual(names,["a","b","c"]);
   // Initially shortening by the incoming overlap exceeds the clip's end.
   set("b dissolve",2);assert(read("download").disabled);assert.match(read("status").textContent,/Audio clip/);
   set("a end",6);assert(read("download").disabled);assert.match(read("status").textContent,/Acknowledge/);
   set("b alpha mode","premultiplied","change");
   ack(true);anchors("3,4,4");assert(read("download").disabled);assert.equal(read("anchors-body").children.length,0);
   anchors("3,4,5,6,11");assert.equal(read("download").disabled,false);
   assert.match(read("duration").textContent,/12 → 12 frames/);
   // Reorder controls are real DOM handlers, then explicitly restore order.
   find("Move c up").click();assert.equal(read("download").disabled,false);
   assert.deepEqual(JSON.parse(read("result").value).order,["a","c","b"]);
   find("Move c down").click();assert.equal("order" in JSON.parse(read("result").value),false);
   set("a end",0);assert(read("download").disabled);assert.match(read("status").textContent,/source end/);
   set("a end",6);assert.equal(read("download").disabled,false);
   set("a dissolve",1);assert(read("download").disabled);assert.match(read("status").textContent,/First shot/);
   set("a dissolve",0);assert.equal(read("download").disabled,false);
   set("b dissolve",0);assert.equal(find("b alpha mode").disabled,true);assert.equal(find("b alpha mode").value,"straight");
   set("b dissolve",2);set("b alpha mode","premultiplied","change");
   assert.equal(read("download").disabled,false);
   anchors("3,99");assert(read("download").disabled);anchors("3,4,5,6,11");
   if(mode==="fixture-reorder")find("Move c up").click();
 }else if(mode==="native"){
   assert.deepEqual(names,["attentive","front"]);
   set(first+" end",58);set(second+" dissolve",4);set(second+" alpha mode","premultiplied","change");
   anchors("52,54,55,57,58");assert(read("download").disabled);ack(true);
 }else throw Error("Unknown fixture mode.");
 assert.equal(read("download").disabled,false);
 assert.equal(ui.clicks(),0);
 const request=await ui.download();
 assert.deepEqual(request,JSON.parse(read("result").value));
 const a=M.timeline(d,M.initial(d)),proposed=M.initial(d);
 for(const edit of request.edits)Object.assign(proposed.find(r=>r.id===edit.id),edit.set);
 if(request.order)proposed.sort((a,b)=>request.order.indexOf(a.id)-request.order.indexOf(b.id));
 const b=M.timeline(d,proposed),ranges=M.mappingRanges(a,b);
 const expected={mapping_ranges:ranges,anchors:request.review_frames.map(f=>({frame:f,before:M.contributors(a,f),after:M.contributors(b,f)})),
                 before_frames:a.frames,after_frames:b.frames,before_samples:M.sampleAt(a.frames,d.fps),after_samples:M.sampleAt(b.frames,d.fps)};
 // Independent checks of authoritative rounding and invalid structural rows.
 assert.equal(M.sampleAt(1,29),1655);assert.equal(M.sampleAt(10,29),16552);
 const invalid=M.initial(d);invalid[0].start="1.5";assert.throws(()=>M.timeline(d,invalid),/whole frame/);
 assert.throws(()=>M.timeline(d,[...M.initial(d),M.initial(d)[0]]),/every existing/);
 assert.throws(()=>M.reviewFrames(d,a,b,"1,1"),/distinct/);
 // Existing nonzero dissolve: change alpha only, or remove overlap
 // without exporting a forbidden alpha field on zero overlap.
 const withDissolve={...d,frames:b.frames,shots:b.shots.map(s=>({...d.shots.find(z=>z.id===s.id),...s}))};
 const prior=M.timeline(withDissolve,M.initial(withDissolve));
 const alphaRows=M.initial(withDissolve),alphaRow=alphaRows.find(r=>r.id===second);
 alphaRow.dissolve_alpha="straight";
 const alphaOnly=M.request(withDissolve,prior,M.timeline(withDissolve,alphaRows),[0],true);
 assert.deepEqual(JSON.parse(JSON.stringify(alphaOnly.edits)),[{id:second,set:{dissolve_alpha:"straight"}}]);
 const zeroRows=M.initial(withDissolve);zeroRows.find(r=>r.id===second).dissolve="0";
 const removed=M.request(withDissolve,prior,M.timeline(withDissolve,zeroRows),[0],true);
 assert.deepEqual(JSON.parse(JSON.stringify(removed.edits)),[{id:second,set:{dissolve:0}}]);
 fs.writeFileSync(process.argv[4],JSON.stringify(request,null,2)+"\n",{flag:"wx"});
 if(process.argv[6])fs.writeFileSync(process.argv[6],JSON.stringify(expected,null,2)+"\n",{flag:"wx"});
 read("reset").click();assert(read("download").disabled);assert(!read("ack").checked);
 console.log("Trusted generated timeline DOM-handler simulation passed; no real browser claimed.");
})().catch(e=>{console.error(e);process.exitCode=1;});
}
