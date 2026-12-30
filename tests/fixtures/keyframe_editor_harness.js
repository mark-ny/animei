// Trusted optional Node >=18 harness, not a real browser. Exercises actual
// generated HTML's trusted handler code with a small in-memory DOM.
"use strict";
const fs=require("node:fs");
const vm=require("node:vm");
const assert=require("node:assert/strict");
const crypto=require("node:crypto");

function openEditor(html,expectedHash) {
  const dataMatch=html.match(/<script type="application\/json" id="editor-data">([\s\S]*?)<\/script>/);
  const codeMatch=html.match(/<script>([\s\S]*?)<\/script>/);
  if(!dataMatch||!codeMatch)throw Error("missing trusted editor script or data");
  if(!/^[0-9a-f]{64}$/.test(expectedHash||"")||crypto.createHash("sha256").update(codeMatch[1]).digest("hex")!==expectedHash)throw Error("Only the explicitly trusted generated template may run in this harness.");
  const d=JSON.parse(dataMatch[1]);
  const nodes=new Map();
  let saved=null,clicked=0;
  class Element {
    constructor(name){this.name=name;this.value="";this.textContent="";this.children=[];this.dataset={};this.events={};this.disabled=false;this.hidden=false;this.checked=false;this.attributes={};}
    appendChild(c){this.children.push(c);if(this.name==="select"&&this.children.length===1&&c.name==="option")this.value=c.value;return c;}
    replaceChildren(){this.children=[];}
    setAttribute(k,v){this.attributes[k]=v;}
    addEventListener(k,fn){this.events[k]=fn;}
    dispatch(k){if(this.events[k])return this.events[k]({target:this});}
    click(){if(this.disabled)return;if(this.name==="a"&&this.download){clicked++;return;}return this.dispatch("click");}
    remove(){}
    focus(){}
    select(){}
  }
  const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
  ids.forEach(id=>nodes.set(id,new Element(id==="track"||id==="action"||id==="easing"?"select":id)));
  nodes.get("editor-data").textContent=dataMatch[1];
  nodes.get("action").value="set";const keep=new Element("option");keep.value="";nodes.get("easing").appendChild(keep);nodes.get("easing").value="";nodes.get("value").value="";nodes.get("offset").value="0";nodes.get("blend").value="0";
  const doc={getElementById:id=>{if(!nodes.has(id))throw Error("missing "+id);return nodes.get(id);},createElement:n=>new Element(n),createElementNS:(ns,n)=>new Element(n),body:new Element("body")};
  const ctx={document:doc,Blob,URL:{createObjectURL:b=>{saved=b;return "blob:mock";},revokeObjectURL:()=>{}},setTimeout:()=>0};
  vm.createContext(ctx);
  // Expose the trusted pure model only in this test VM.
  vm.runInContext(codeMatch[1]+"\n;globalThis.model=AnimeiKeyframeModel;",ctx);
  function read(id){return doc.getElementById(id);}
  function set(id,v,event="change"){const n=read(id);n.value=String(v);n.dispatch(event);}
  function click(id){read(id).click();}
  async function download(){
    const before=clicked;click("download");if(clicked!==before+1||!saved)throw Error("download did not fire");
    return JSON.parse(await saved.text());
  }
  return {d,model:ctx.model,read,set,click,download,clicked:()=>clicked};
}
module.exports={openEditor};

if(require.main===module){
 (async()=>{
  const html=fs.readFileSync(process.argv[2],"utf8"),ui=openEditor(html,process.argv[5]),{d,model:M,read,set,click}=ui;
  const mode=process.argv[3];
  if(mode==="lockbox"){
    // Real user-equivalent interaction: choose track, range, sample earlier
    // value and smooth return, queue. Repeat for each light track.
    assert.equal(d.tracks.length,3);
    for(let i=0;i<d.tracks.length;i++){
      set("track",i);
      set("range-start",56);set("range-end",75);click("select-range");
      assert.equal(read("selection").textContent,"20 selected source keys");
      set("action","sample");set("offset",-6);set("blend",6);click("queue-action");
    }
    set("preview","54,62,68,78","input");
    assert.equal(read("download").disabled,false);
    assert.equal(ui.clicked(),0); // nothing downloads until explicit click
    const request=await ui.download();
    assert.equal(request.operations.length,57);
    assert.deepEqual(request,JSON.parse(read("result").value));
    fs.writeFileSync(process.argv[4],JSON.stringify(request,null,2)+"\n",{flag:"wx"});
  }else{
    // Fixture with x keys at f0/3/6/11. Two individually conflicting
    // operations form a valid intentional swap. Downloads remain disabled
    // until the complete queue is valid.
    set("track",0);set("range-start",3);set("range-end",3);click("select-range");
    set("action","move");set("offset",3);click("queue-action");
    assert.equal(read("download").disabled,true);
    assert.match(read("status").textContent,/occupied/);
    set("range-start",6);set("range-end",6);click("select-range");set("offset",-3);click("queue-action");
    assert.equal(read("download").disabled,false);
    set("preview","0,3,3","input");assert.equal(read("download").disabled,true);
    set("preview","0,3,6","input");assert.equal(read("download").disabled,false);
    assert.equal(ui.clicked(),0);
    const valid=await ui.download();assert.deepEqual(valid.operations.map(o=>[o.frame,o.to]),[[3,6],[6,3]]);
    click("clear-queue");assert.equal(read("download").disabled,true);
    // Malformed numeric text, no-op, invalid easing and out-of-range
    // destination: actual handlers refuse to queue or download.
    set("range-start",3);set("range-end",3);click("select-range");set("action","set");
    for(const v of ["NaN","Infinity","0x11","100001","8"]){
      set("value",v);click("queue-action");assert.equal(read("download").disabled,true);assert.match(read("status").textContent,/not queued/);
    }
    set("value","");set("easing","execute");click("queue-action");assert.match(read("status").textContent,/Invalid easing/);
    set("easing","");set("action","copy");set("offset",100000);click("queue-action");assert.equal(read("download").disabled,true);
    // Pure model checks supplement the user action harness.
    assert.throws(()=>M.preview(d,"1,1"),/distinct/);
    assert.throws(()=>M.preview(d,"1.5"),/integer/);
    assert.throws(()=>M.makeBatch(d,d.tracks[0],[0],"move",{delta:"1"}),/frame-zero/);
    assert.throws(()=>M.makeBatch(d,d.tracks[0],[3],"copy",{delta:"0"}),/nonzero/);
    assert.throws(()=>M.makeBatch(d,d.tracks[0],[3],"sample",{delta:"-4",blend:"0"}),/Sample frame/);
    assert.throws(()=>M.validate(d,Array(1001).fill(valid.operations[0]),[0]),/Queue/);
    assert.throws(()=>M.validate(d,[{...valid.operations[0],frame:true}],[0]),/integer/);
    assert.throws(()=>M.validate(d,[{...valid.operations[0],unknown:"bad"}],[0]),/Malformed/);
    assert.throws(()=>M.validate(d,[valid.operations[0],valid.operations[0]],[0]),/One operation/);
    const opacity={layer:"light",channel:"opacity",base:0,keys:[{frame:1,time:1/d.fps,value:.5,ease:"linear"}]};
    const bounded={...d,tracks:[opacity]};
    assert.throws(()=>M.makeBatch(bounded,opacity,[1],"set",{value:"1.001",ease:""}),/finite number/);
    assert.throws(()=>M.validate(bounded,[{op:"set",layer:"light",channel:"opacity",frame:1,value:NaN}],[0]),/finite number/);
    assert.equal(M.makeBatch(bounded,opacity,[1],"set",{value:".75",ease:"hold"})[0].value,.75);
    set("range-start",7);set("range-end",3);click("select-range");assert.equal(read("selection").textContent,"0 selected source keys");
    const y=d.tracks[1];assert.throws(()=>M.keyAt(y,4),/explicit integer-frame/);
    fs.writeFileSync(process.argv[4],JSON.stringify(valid,null,2)+"\n",{flag:"wx"});
  }
  console.log("Trusted generated DOM-handler simulation passed; no real browser claimed.");
 })().catch(e=>{console.error(e);process.exitCode=1;});
}
