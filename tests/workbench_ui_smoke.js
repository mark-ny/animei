/* Optional Node-only behavior check of the trusted GENERATED workbench HTML.
 * Simulates DOM events and media timing; NOT a browser/layout/codec test.
 * Do not run this against externally supplied HTML. */
'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(process.argv[2],'utf8');
const payload=html.match(/<script type="application\/json" id="workbench-data">([\s\S]*?)<\/script>/)[1];
const code=html.match(/id="workbench-data">[\s\S]*?<\/script><script>([\s\S]*?)<\/script>/)[1];
const data=JSON.parse(payload),roots=new Map(),mediaLoads=[],downloads=[];
let downloadedBlob=null;
class Element {
  constructor(tag='div',id=''){this.tagName=tag.toUpperCase();this.id=id;this.children=[];this.style={};this.attributes={};this.listeners={};this._text='';this.disabled=false;this.value='';this.parent=null;this._src='';this.paused=true;this.ended=false;this.readyState=3;this.duration=(data.range.end-data.range.start)/data.fps;this._time=0;}
  set textContent(s){this._text=String(s);this.children=[]}get textContent(){return this._text+this.children.map(x=>x.textContent).join('')}
  set src(v){this._src=v;mediaLoads.push(v)}get src(){return this._src}
  set currentTime(v){this._time=v;this.emit('seeked')}get currentTime(){return this._time}
  append(...xs){for(const x of xs){x.parent=this;this.children.push(x)}}
  replaceChildren(...xs){this.children=[];this._text='';this.append(...xs)}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this)}
  setAttribute(k,v){this.attributes[k]=String(v)}getAttribute(k){return this.attributes[k]}
  addEventListener(name,fn){(this.listeners[name]??=[]).push(fn)}
  emit(name,event={}){return Promise.all((this.listeners[name]||[]).map(fn=>fn({target:this,...event})))}
  click(){if(this.disabled)return Promise.resolve();if(this.tagName==='A'&&this.download)downloads.push({name:this.download,href:this.href});return this.emit('click')}
  pause(){this.paused=true;this.emit('pause')}
  play(){this.paused=false;this.emit('play');return Promise.resolve()}
}
for(const m of html.matchAll(/<([a-z][a-z0-9]*)\b[^>]*\bid="([^"]+)"/g))roots.set(m[2],new Element(m[1],m[2]));
roots.get('workbench-data').textContent=payload;
const body=new Element('body');
function find(e,id){if(e.id===id)return e;for(const c of e.children){const found=find(c,id);if(found)return found}return null}
const document={body,getElementById(id){if(roots.has(id))return roots.get(id);for(const e of roots.values()){const result=find(e,id);if(result)return result}return null},createElement:tag=>new Element(tag),listeners:{},addEventListener(n,f){this.listeners[n]=f}};
const ctx=vm.createContext({document,console,Blob,URL:{createObjectURL(blob){downloadedBlob=blob;return 'blob:local-test'},revokeObjectURL(){}},setTimeout:fn=>fn()});
vm.runInContext(code,ctx,{timeout:3000});
const $=id=>document.getElementById(id),start=data.range.start,end=data.range.end;
const current=()=>Number($('scrub').value);
const sources=()=>vm.runInContext('contributors(current)',ctx);
(async()=>{
 assert.equal($('project-name').textContent,data.project);assert.equal($('shot-list').children.length,data.shots.length);assert.equal(current(),start);
 assert.equal($('player').src,'review.mp4');assert.equal($('artifact-list').children.length, data.artifacts.length||1);
 // Only the preselected local MP4 and normalized static image names are loaded.
 assert(mediaLoads.every(x=>x==='review.mp4'||/^artifact-\d\d\.png$/.test(x)));
 assert.equal($('previous-frame').disabled,true);
 if(end-start>1){await $('next-frame').click();assert.equal(current(),start+1);assert(Math.abs($('player').currentTime-(1.25/data.fps))<1e-9)}
 $('scrub').value=end-1;await $('scrub').emit('input');assert.equal(current(),end-1);assert.equal($('next-frame').disabled,true);
 await $('previous-frame').click();assert.equal(current(),Math.max(start,end-2));
 const firstAvailable=data.shots.findIndex(s=>s.timeline_start<end&&s.timeline_end>start);
 await $('shot-list').children[firstAvailable].click();assert.equal(current(),Math.max(start,data.shots[firstAvailable].timeline_start));
 for(const s of data.shots){if(s.dissolve&&s.timeline_start>=start&&s.timeline_start<end){$('scrub').value=s.timeline_start;await $('scrub').emit('input');const result=sources();assert.equal(result.length,2);assert.equal(result[0].num,result[0].den-1);assert.equal(result[1].num,1);assert.equal(result[1].den,s.dissolve+1);assert.equal($('shot-list').children.filter(x=>x.getAttribute('aria-current')==='true').length,1);assert.equal($('shot-list').children.filter(x=>x.getAttribute('data-active')==='true').length,2)}}
 // Keyboard page shortcuts, no interference with a focused text input.
 const before=current();document.listeners.keydown({target:$('note-text'),key:'ArrowRight',preventDefault(){throw Error('text input was intercepted')}});assert.equal(current(),before);
 document.listeners.keydown({target:body,key:'Home',preventDefault(){}});assert.equal(current(),start);
 document.listeners.keydown({target:body,key:'End',preventDefault(){}});assert.equal(current(),end-1);
 await $('play').click();assert.equal($('player').paused,false);assert.equal($('play').textContent,'Pause');await $('play').click();assert.equal($('player').paused,true);
 $('note-text').value='Review <img> at this frame';await $('add-note').click();assert.equal($('notes').children.length,1);assert.equal($('download-notes').disabled,false);await $('download-notes').click();const content=JSON.parse(await downloadedBlob.text());assert.equal(content.format,'animei-workbench-notes-1');assert.equal(content.revision,data.revision);assert.equal(content.notes[0].frame,end-1);assert.equal(content.notes[0].text,'Review <img> at this frame');assert.equal(downloads.at(-1).name,'review-notes.json');await $('notes').children[0].children[1].click();assert.equal($('notes').children.length,0);assert.equal($('download-notes').disabled,true);
 console.log(JSON.stringify({ok:true,project:data.project,shots:data.shots.length,range:data.range,artifactCount:data.artifacts.length,mediaLoads,scope:'Node DOM/media stub only, not browser playback or layout'}));
})().catch(e=>{console.error(e);process.exitCode=1});
