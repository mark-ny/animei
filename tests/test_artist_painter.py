"""Guarded paint handoff and actual generated pointer-event tests on a native Canvas backend.

The optional Node @napi-rs/canvas path exercises real raster operations/PNG
encoding with a small DOM adapter, not actual browser layout or input devices.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from anime_engine import artist_painter, project_cels, shot_replace
from anime_engine.artist_painter_ui import page, CSS, SCRIPT
from anime_engine.project_history import _digest
from anime_engine.timeline import Project

HARNESS = r"""
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict"),crypto=require("node:crypto");
const {createCanvas,Image}=require("@napi-rs/canvas");
const [path,out,mode,recipePath,expected]=process.argv.slice(1),html=fs.readFileSync(path,"utf8");
const dataText=html.match(/<script type="application\/json" id="painter-data">([\s\S]*?)<\/script>/)[1],d=JSON.parse(dataText);
const script=html.match(/<\/script><script>([\s\S]*?)<\/script>/)[1];
assert.equal(crypto.createHash("sha256").update(script).digest("hex"),expected);
const ids=new Map(),urls=new Map();let download=null,displayScale=.5,displayLeft=10,displayTop=20;
class Element{
 constructor(tag){this.tagName=tag.toUpperCase();this.value="";this.textContent="";this.dataset={};this.events={};this.attrs={};this.style={};this.hidden=false;this.checked=false;this.disabled=false;this.children=[];this.scrollLeft=0;this.scrollTop=0;this.clientLeft=1;this.clientTop=1;this.clientWidth=24;this.clientHeight=24;if(tag==="canvas"){this.canvas=createCanvas(1,1);this.capture=null;}}
 append(...items){this.children.push(...items);}
 setAttribute(k,v){this.attrs[k]=v;}
 addEventListener(k,cb){this.events[k]=cb;}
 emit(k,opts={}){if(this.events[k])return this.events[k]({target:this,preventDefault(){},...opts});}
 click(){if(this.tagName==="A"&&this.download){download={name:this.download,blob:urls.get(this.href)};return;}if(!this.disabled)return this.emit("click");}
 set width(x){this.canvas.width=x;}get width(){return this.canvas.width;}
 set height(x){this.canvas.height=x;}get height(){return this.canvas.height;}
 getContext(...a){return this.canvas.getContext(...a);}
 getBoundingClientRect(){return this.canvas?{left:displayLeft,top:displayTop,width:this.width*displayScale,height:this.height*displayScale}:{left:0,top:0,width:26,height:26};}
 setPointerCapture(i){this.capture=i;}hasPointerCapture(i){return this.capture===i;}
 releasePointerCapture(i){this.capture=null;}
 toBlob(...a){return this.canvas.toBlob(...a);}
}
for(const m of html.matchAll(/<([a-z]+)[^>]* id="([^"]+)"[^>]*>/g)){
 const n=new Element(m[1]);n.value=m[0].match(/\bvalue="([^"]*)"/)?.[1]??"";n.disabled=/\bdisabled\b/.test(m[0]);n.checked=/\bchecked\b/.test(m[0]);n.hidden=/\bhidden\b/.test(m[0]);ids.set(m[2],n);
}
ids.get("painter-data").textContent=dataText;const document={getElementById:id=>{assert(ids.has(id));return ids.get(id);},createElement:tag=>{const n=new Element(tag);
 // Offscreen reference canvas argument must be the actual native canvas so
 // CanvasRenderingContext2D.drawImage operates on real raster storage.
 return tag==="canvas"?n.canvas:n;},addEventListener(){}};
class LocalImage extends Image {set src(v){if(v.startsWith("blob:")){const b=urls.get(v);b.arrayBuffer().then(raw=>super.src=Buffer.from(raw)).catch(e=>this.onerror(e));}else super.src=v;}}
 let urlCount=0;
 const context={document,Image:LocalImage,Blob,atob,CompressionStream,DecompressionStream,console,URL:{createObjectURL:blob=>{const key="blob:"+(++urlCount);urls.set(key,blob);return key;},revokeObjectURL:key=>urls.delete(key)},setTimeout:fn=>fn()};
const get=id=>document.getElementById(id),art=get("art"),[w,h]=d.entry.size;
const pixels=()=>Buffer.from(art.getContext("2d").getImageData(0,0,w,h).data);
const rgba=(x,y)=>Array.from(art.getContext("2d").getImageData(x,y,1,1).data);
const pointer=(action,x,y,other={})=>art.emit(action,{clientX:displayLeft+x*displayScale,clientY:displayTop+y*displayScale,pointerId:1,pointerType:"mouse",isPrimary:true,button:0,pressure:.5,...other});
function stroke(points){pointer("pointerdown",...points[0]);for(const p of points.slice(1))pointer("pointermove",...p);pointer("pointerup",...points.at(-1));}
function paint(color,width,points){get("brush").click();get("color").value=color;get("size").value=String(width);stroke(points);}
 async function waitDownload(){for(let i=0;i<100&&!download;i++)await new Promise(r=>global.setTimeout(r,10));assert(download,get("status").textContent);}
(async()=>{
 // Napi Image decodes data PNG asynchronously; wait for all original
 // references to finish before dispatching trusted event handlers.
 await vm.runInNewContext(script,context,{timeout:10000});
 assert.equal(get("status").dataset.error,"false",get("status").textContent);
 assert.equal(get("download").disabled,true);
 const initial=pixels(),onion=get("onion").getContext("2d"),pinctx=get("pins").getContext("2d");
 assert(onion.getImageData(0,0,w,h).data.some((v,i)=>i%4===3&&v>0));
 assert(pinctx.getImageData(0,0,w,h).data.some((v,i)=>i%4===3&&v>0));
 get("previous").checked=false;get("previous").emit("change");get("following").checked=false;get("following").emit("change");
 get("pin-guides").checked=false;get("pin-guides").emit("change");
 assert(onion.getImageData(0,0,w,h).data.every(v=>v===0));
 assert(pinctx.getImageData(0,0,w,h).data.every(v=>v===0));
 assert(initial.equals(pixels()),"display overlays changed actual candidate");
 get("previous").checked=true;get("previous").emit("change");get("following").checked=true;get("following").emit("change");
 get("pin-guides").checked=true;get("pin-guides").emit("change");
 if(mode==="small"){
   // Verify actual brush geometry, erasure, undo, redo, and color pick.
   paint("#88ccee",3,[[8.5,20.5],[14.5,20.5]]);
   const painted=pixels();assert(!initial.equals(painted));assert.deepEqual(rgba(12,20),[136,204,238,255]);
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(painted.equals(pixels()));
   get("pick").click();pointer("pointerdown",12.5,20.5);assert.equal(get("color").value,"#88ccee");assert.equal(get("brush").attrs["aria-pressed"],"true");
   get("eraser").click();get("size").value="7";stroke([[12.5,20.5]]);
   assert.equal(rgba(12,20)[3],0);get("undo").click();assert(painted.equals(pixels()));
   get("brush").click();pointer("pointerdown",8.5,22);pointer("pointermove",15.5,22);pointer("pointercancel",15.5,22);
   assert(painted.equals(pixels()),"Canceled stroke was retained");
   // Wipe a required registration pin and require explicit rejection.
   get("eraser").click();get("size").value="8";const [x,y]=d.pins[0].point;stroke([[x+.5,y+.5]]);
   await get("download").click();assert.equal(download,null);assert.match(get("status").textContent,/Registration pin/);
   // Unfinished art can be safely exported under a different draft filename,
   // then explicitly reopened later without mutating original project.
   const unfinished=pixels();await get("draft").click();await waitDownload();assert.equal(download.name,""+d.entry.slot+"-draft.png");
   const draft=download.blob;download=null;get("undo").click();assert(painted.equals(pixels()));
   get("reopen").files=[draft];await get("reopen").emit("change");assert.equal(get("status").dataset.error,"false",get("status").textContent);
   assert.equal(rgba(x,y)[3],0);assert(unfinished.equals(pixels()),"draft reopen changed registered work");
   await get("download").click();assert.equal(download,null);assert.match(get("status").textContent,/Registration pin/);
   get("undo").click();assert(painted.equals(pixels()));
   get("reopen").files=[new Blob([createCanvas(3,4).toBuffer("image/png")],{type:"image/png"})];
   await get("reopen").emit("change");assert.match(get("status").textContent,/exact registered native/);assert(painted.equals(pixels()));
   const bogus=Buffer.from(await draft.arrayBuffer()),where=bogus.indexOf(Buffer.from("IDAT"));assert(where>0);
   bogus.write("acTL",where);get("reopen").files=[new Blob([bogus],{type:"image/png"})];await get("reopen").emit("change");
   assert.match(get("status").textContent,/Animated PNG/);assert(painted.equals(pixels()));
   // Source-copy seed is not a distinct candidate.
   get("seed-following").click();await get("download").click();assert.equal(download,null);assert.match(get("status").textContent,/identical/);
   get("undo").click();assert(painted.equals(pixels()));
 }else if(mode==="opacity"){
   // A single 50% stroke crossing itself must never produce darker interior
   // merely because the pointer supplied more samples or retraced a section.
   get("opacity").value="50";
   paint("#88ccee",4,[[10.5,20.5],[15.5,20.5]]);
   const sparse=rgba(12,20);assert(sparse[3]>=127&&sparse[3]<=128,sparse);
   get("undo").click();assert(initial.equals(pixels()));
   paint("#88ccee",4,[[10.5,20.5],[11.5,20.5],[12.5,20.5],[13.5,20.5],[14.5,20.5],[15.5,20.5],[12.5,20.5],[15.5,20.5]]);
   assert.deepEqual(rgba(12,20),sparse,"repeated samples darkened a translucent stroke");
   const brush=pixels();paint("#88ccee",4,[[12.5,20.5],[15.5,20.5]]);
   assert(rgba(12,20)[3]>sparse[3],"separate intentional strokes should composite");
   get("undo").click();assert(brush.equals(pixels()));
   get("eraser").click();get("size").value="4";stroke([[10.5,12.5],[14.5,12.5],[12.5,12.5],[14.5,12.5]]);
   assert(rgba(12,12)[3]>=127&&rgba(12,12)[3]<=128,"eraser coverage repeated within one stroke: "+rgba(12,12));
   get("undo").click();assert(brush.equals(pixels()));
   get("brush").click();pointer("pointerdown",12.5,20.5);pointer("pointermove",16.5,20.5);pointer("pointercancel",16.5,20.5);
   assert(brush.equals(pixels()),"cancel of translucent preview did not restore pixels");
 }else if(mode==="recolor"){
   const checkAlpha=(before,after)=>{for(let i=3;i<before.length;i+=4)assert.equal(after[i],before[i],"silhouette alpha changed at "+((i-3)/4));};
   get("lock-alpha").checked=true;get("opacity").value="50";
   paint("#56789a",4,[[.5,10.5],[9.5,10.5],[23.5,10.5],[9.5,10.5],[23.5,10.5]]);
   const locked=pixels();assert(!initial.equals(locked));checkAlpha(initial,locked);
   assert.deepEqual(rgba(12,10),[126,111,111,255]);assert.equal(rgba(23,10)[3],0);
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(locked.equals(pixels()));
   get("eraser").click();stroke([[12.5,10.5]]);assert(locked.equals(pixels()));assert.match(get("status").textContent,/Turn it off to erase/);
   get("brush").click();pointer("pointerdown",12.5,10.5);pointer("pointermove",16.5,10.5);pointer("pointercancel",16.5,10.5);
   assert(locked.equals(pixels()));get("undo").click();assert(initial.equals(pixels()));
   // A locked brush can recolor antialiased or very low-alpha existing ink,
   // but can't enlarge the silhouette. Undo restores its exact display.
   get("opacity").value="100";paint("#fdbb88",3,[[1.5,1.5]]);
   const edge=pixels();checkAlpha(initial,edge);assert(!initial.equals(edge));
   assert.equal(rgba(0,1)[3],1);assert.equal(rgba(1,1)[3],13);assert.equal(rgba(0,0)[3],0);
   get("undo").click();assert(initial.equals(pixels()));
   // Fill over a single seed's connected visible region, deliberately
   // excluding transparent void, a same-color disconnected island, and a
   // near-color pixel until tolerance is increased.
   get("lock-alpha").checked=false;get("opacity").value="100";get("color").value="#445566";get("fill").click();
   get("tolerance").value="0";pointer("pointerdown",8.5,6.5);const exactFill=pixels();checkAlpha(initial,exactFill);
   assert.deepEqual(rgba(8,6),[68,85,102,255]);assert.deepEqual(rgba(9,7),[168,103,69,255]);
   assert.deepEqual(rgba(1,15),[165,102,68,255]);assert.deepEqual(rgba(13,9),[220,200,180,255]);
   get("undo").click();assert(initial.equals(pixels()));
   get("tolerance").value="4";get("opacity").value="50";pointer("pointerdown",8.5,6.5);const fill=pixels();checkAlpha(initial,fill);
   assert.deepEqual(rgba(8,6),[117,94,85,255]);assert.deepEqual(rgba(9,7),[118,94,86,255]);
   assert.deepEqual(rgba(1,15),[165,102,68,255]);assert.deepEqual(rgba(13,9),[220,200,180,255]);
   pointer("pointerdown",23.5,23.5);assert(fill.equals(pixels()));assert.match(get("status").textContent,/cannot paint transparent/);
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(fill.equals(pixels()));
   // Reopen actual draft and export again while preserving every alpha byte.
   await get("draft").click();await waitDownload();const draft=download.blob;download=null;
   get("reopen").files=[draft];await get("reopen").emit("change");checkAlpha(initial,pixels());assert(fill.equals(pixels()));
 }else if(mode==="navigation"){
   // Display navigation must not allocate or mutate paint history/selection.
   get("marquee").click();stroke([[7.2,8.1],[16.8,14.7]]);
   const sel=get("selection-status").textContent;
   get("pan").click();assert.equal(art.dataset.tool,"pan");
   const sc=get("stage-scroll");sc.scrollLeft=40;sc.scrollTop=70;
   pointer("pointerdown",8,9);assert.equal(art.dataset.panning,"true");assert(get("zoom").disabled);
   pointer("pointermove",4,5,{pointerId:2});assert.equal(sc.scrollLeft,40);assert.equal(sc.scrollTop,70);
   pointer("pointermove",4,5);assert.equal(sc.scrollLeft,42);assert.equal(sc.scrollTop,72);
   get("zoom").value="z300";get("zoom").emit("change");assert.equal(get("zoom").value,"");
   pointer("pointercancel",4,5);assert.equal(sc.scrollLeft,40);assert.equal(sc.scrollTop,70);
   assert.equal(art.dataset.panning,"false");assert.equal(get("selection-status").textContent,sel);
   pointer("pointerdown",8,9);pointer("pointermove",2,3);pointer("pointerup",0,1);
   assert.equal(sc.scrollLeft,44);assert.equal(sc.scrollTop,74);
   assert(initial.equals(pixels()));assert(get("download").disabled);assert(get("undo").disabled);
   get("zoom").value="zNative";get("zoom").emit("change");assert.equal(get("stage").className,"stage zNative");
   get("zoom").value="";get("zoom").emit("change");
   paint("#2878dc",5,[[5.5,10.5],[20.5,10.5]]);
   const painted=pixels();assert(!initial.equals(painted));assert.deepEqual(rgba(10,10),[40,120,220,255]);
   get("undo").click();assert(initial.equals(pixels()));assert(!get("redo").disabled);
   get("pan").click();pointer("pointerdown",12,12);pointer("pointerup",8,5);assert(!get("redo").disabled);
   get("redo").click();assert(painted.equals(pixels()));assert.equal(get("selection-status").textContent,sel);
 }else if(mode==="mirror"){
   const mirror=get("mirror"),stage=get("stage"),sc=get("stage-scroll");
   // Mirror on non-symmetric art. Sample through the display, not overlays.
   mirror.click();assert.equal(mirror.attrs["aria-pressed"],"true");assert.equal(stage.dataset.mirrored,"true");
   assert(initial.equals(pixels()));assert(get("download").disabled&&get("undo").disabled);
   get("pick").click();pointer("pointerdown",w-11.5,6.5);
   assert.equal(get("color").value,"#a56644");assert.equal(mirror.attrs["aria-pressed"],"true");
   get("marquee").click();stroke([[w-5.2,8.1],[w-11.8,14.7]]);
   const sel=get("selection-status").textContent;assert.equal(sel,"Protected outside [5, 12) × [8, 15)");
   assert(initial.equals(pixels()));
   // Selecting material and filling share the inverse native coordinates.
   get("material").click();get("material-tolerance").value="0";pointer("pointerdown",w-8.5,10.5);
   assert.match(get("selection-status").textContent,/Material · #a56644/);
   get("fill").click();get("color").value="#aabbcc";get("tolerance").value="0";pointer("pointerdown",w-8.5,10.5);
   assert.deepEqual(rgba(8,10),[170,187,204,255]);assert.deepEqual(rgba(15,10),[165,102,68,255]);
   get("undo").click();assert(initial.equals(pixels()));
   get("clear-selection").click();get("lasso").click();
   stroke([[w-5.2,8.1],[w-11.8,8.1],[w-11.8,14.7],[w-5.2,14.7]]);
   assert.match(get("selection-status").textContent,/Lasso · /);
   get("clear-selection").click();get("marquee").click();stroke([[w-5.2,8.1],[w-11.8,14.7]]);
   get("eraser").click();get("size").value="2";stroke([[w-8.5,10.5]]);
   assert.equal(rgba(8,10)[3],0);assert.equal(rgba(15,10)[3],255);
   get("undo").click();assert(initial.equals(pixels()));
   get("brush").click();get("color").value="#2878dc";get("lock-alpha").checked=true;get("size").value="2";get("straight").checked=true;
   pointer("pointerdown",w-4.5,10.5);pointer("pointermove",w-16.5,10.5);
   assert(mirror.disabled);mirror.emit("click");assert.equal(stage.dataset.mirrored,"true");
   assert(initial.equals(pixels()));pointer("pointerup",w-16.5,10.5);
   const painted=pixels();assert.deepEqual(rgba(8,10),[40,120,220,255]);assert.deepEqual(rgba(15,10),[165,102,68,255]);
   get("undo").click();assert(initial.equals(pixels())&&!get("redo").disabled);
   mirror.click();assert.equal(stage.dataset.mirrored,"false");assert(!get("redo").disabled);
   get("pan").click();sc.scrollLeft=10;pointer("pointerdown",10,10);assert(mirror.disabled);
   mirror.emit("click");assert.equal(stage.dataset.mirrored,"false");pointer("pointercancel",8,10);
   mirror.click();assert.equal(stage.dataset.mirrored,"true");
   get("redo").click();assert(painted.equals(pixels()));
   assert.equal(get("selection-status").textContent,sel);
 }else if(mode==="selection"){
   // Select a native half-open rectangle by reverse drag. Marker is on
   // independent guide raster; it must not dirty the registered artwork.
   const rect=(a,b)=>{get("marquee").click();stroke([a,b]);};
   const protectedOutside=(before,after,l,t,r,b)=>{
     for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(x<l||x>=r||y<t||y>=b){
       const i=(y*w+x)*4;assert(before.subarray(i,i+4).equals(after.subarray(i,i+4)),"selection leaked at "+x+","+y);
     }
   };
   // Use a simulated 200% zoom with a scrolled, partially negative client
   // position. The event handler must use the live display bounding box.
   get("zoom").value="z200";get("zoom").emit("change");assert.equal(get("stage").className,"stage z200");
   displayScale=2;displayLeft=-13;displayTop=-47;
   rect([16.8,14.7],[7.2,8.1]);
   assert.equal(get("selection-status").textContent,"Protected outside [7, 17) × [8, 15)");
   assert(initial.equals(pixels()));assert(get("download").disabled);assert(get("undo").disabled);
   // Return to fit before painting: native selection coordinates must not
   // be recomputed in changed display space.
   get("zoom").value="";get("zoom").emit("change");assert.equal(get("stage").className,"stage");
   displayScale=.5;displayLeft=10;displayTop=20;
   get("pin-guides").checked=false;get("pin-guides").emit("change");
   assert(pinctx.getImageData(0,0,w,h).data.some(v=>v>0),"missing selection guide");
   get("marquee").click();pointer("pointerdown",1,1);pointer("pointermove",3,3);pointer("pointercancel",3,3);
   assert.equal(get("selection-status").textContent,"Protected outside [7, 17) × [8, 15)");
   assert(initial.equals(pixels()));
   paint("#334455",1,[[.5,22.5],[2.5,22.5]]);assert(initial.equals(pixels()));assert(get("undo").disabled);
   assert.match(get("status").textContent,/did not intersect/);
   // Fill cannot traverse beyond the hard selected bounds even if the exact
   // source color continues beyond it. Outside seeds cannot change the cel.
   get("fill").click();get("color").value="#88ccee";get("tolerance").value="0";
   pointer("pointerdown",4.5,12.5);assert(initial.equals(pixels()));assert.match(get("status").textContent,/inside the selection/);
   pointer("pointerdown",12.5,12.5);const filled=pixels();
   protectedOutside(initial,filled,7,8,17,15);assert.deepEqual(rgba(12,12),[136,204,238,255]);
   assert(!initial.equals(filled));
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(filled.equals(pixels()));
   // Both fully opaque and translucent brush/eraser go through the same
   // bounded selection compositing. A wide stroke crosses both boundaries.
   paint("#cfa042",8,[[1.5,11.5],[23.5,11.5]]);
   const painted=pixels();protectedOutside(initial,painted,7,8,17,15);assert.deepEqual(rgba(7,11),[207,160,66,255]);assert.deepEqual(rgba(16,11),[207,160,66,255]);
   get("opacity").value="50";get("eraser").click();get("size").value="4";stroke([[1.5,10.5],[23.5,10.5]]);
   const erased=pixels();protectedOutside(initial,erased,7,8,17,15);assert(rgba(12,10)[3]>=127&&rgba(12,10)[3]<=128);
   get("undo").click();assert(painted.equals(pixels()));
   get("opacity").value="100";get("eraser").click();stroke([[1.5,10.5],[23.5,10.5]]);
   const fullyErased=pixels();protectedOutside(initial,fullyErased,7,8,17,15);
   assert.equal(rgba(7,10)[3],0);assert.equal(rgba(16,10)[3],0);
   get("undo").click();assert(painted.equals(pixels()));
   get("opacity").value="50";get("lock-alpha").checked=true;paint("#9ba0b1",6,[[1.5,11.5],[23.5,11.5]]);
   const locked=pixels();protectedOutside(initial,locked,7,8,17,15);for(let i=3;i<locked.length;i+=4)assert.equal(locked[i],painted[i]);
   get("undo").click();assert(painted.equals(pixels()));
   get("brush").click();pointer("pointerdown",1.5,11.5);pointer("pointermove",23.5,11.5);pointer("pointercancel",23.5,11.5);
   assert(painted.equals(pixels()));
   // Selection reaching native corners remains bounded, and clearing it
   // doesn't trigger paint undo. Seed and reopen reset selection explicitly.
   rect([0,0],[24,24]);assert.equal(get("selection-status").textContent,"Protected outside [0, 24) × [0, 24)");
   get("clear-selection").click();assert.match(get("selection-status").textContent,/Selection off/);assert(painted.equals(pixels()));
   assert(pinctx.getImageData(0,0,w,h).data.every(v=>v===0));
   rect([8.2,8.2],[8.8,8.8]);assert.equal(get("selection-status").textContent,"Protected outside [8, 9) × [8, 9)");
   get("lock-alpha").checked=false;get("opacity").value="100";paint("#ffffff",12,[[1.5,8.5],[23.5,8.5]]);
   const dot=pixels();protectedOutside(painted,dot,8,8,9,9);assert.deepEqual(rgba(8,8),[255,255,255,255]);
   get("undo").click();assert(painted.equals(pixels()));
   rect([8,8],[9,9]);get("seed-following").click();assert.match(get("selection-status").textContent,/Selection off/);get("undo").click();assert(painted.equals(pixels()));
   rect([8,8],[9,9]);await get("draft").click();await waitDownload();const draft=download.blob;download=null;
   get("reopen").files=[draft];await get("reopen").emit("change");assert.match(get("selection-status").textContent,/Selection off/);assert(painted.equals(pixels()));
 }else if(mode==="lasso"){
   // A concave L shape: its bounding rectangle alone would wrongly allow
   // the upper-right notch. Pixel center inclusion is independently known.
   const contour=[[7,8],[12,8],[12,12],[17,12],[17,15],[7,15],[7,8]];
   const inside=(x,y)=>x>=7&&x<17&&y>=8&&y<15&&(x<12||y>=12);
   const lasso=points=>{get("lasso").click();stroke(points);};
   const protectedOutside=(before,after)=>{
     for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(!inside(x,y)){
       const i=(y*w+x)*4;assert(before.subarray(i,i+4).equals(after.subarray(i,i+4)),"lasso leaked at "+x+","+y);
     }
   };
   // Use nondefault coordinates and zoom; reverse winding gives same mask.
   get("zoom").value="z200";get("zoom").emit("change");
   displayScale=2;displayLeft=-13;displayTop=-47;
   lasso(contour.slice().reverse());
   assert.match(get("selection-status").textContent,/50 native pixels editable/);
   assert(initial.equals(pixels())&&get("undo").disabled&&get("download").disabled);
   get("pin-guides").checked=false;get("pin-guides").emit("change");
   assert(pinctx.getImageData(0,0,w,h).data.some(v=>v>0));
   get("zoom").value="";get("zoom").emit("change");
   displayScale=.5;displayLeft=10;displayTop=20;
   // A click, a collinear path, canceled drag, and oversized traced path
   // preserve the previous selection, instead of accidentally unmasking.
   lasso([[1,1]]);assert.match(get("status").textContent,/enclosed no native pixels/);
   lasso([[1,1],[4,4],[7,7]]);assert.match(get("status").textContent,/enclosed no native pixels/);
   get("lasso").click();pointer("pointerdown",1,1);pointer("pointermove",2,2);pointer("pointercancel",2,2);
   assert.match(get("status").textContent,/Canceled lasso/);
   pointer("pointerdown",1,1);for(let i=0;i<520;i++)pointer("pointermove",i%2?1:3,1);
   pointer("pointerup",1,1);assert.match(get("status").textContent,/exceeded 512 points/);
   assert.match(get("selection-status").textContent,/50 native pixels editable/);
   assert(initial.equals(pixels())&&get("undo").disabled);
   // Notch is in the bbox but must remain unchanged; no spurious undo.
   paint("#ffffff",1,[[15.5,9.5]]);assert(initial.equals(pixels()));assert(get("undo").disabled);
   assert.match(get("status").textContent,/did not intersect/);
   // Region fill cannot start in the notch or traverse outside the contour.
   get("fill").click();get("color").value="#88ccee";get("tolerance").value="0";
   pointer("pointerdown",15.5,9.5);assert(initial.equals(pixels()));
   assert.match(get("status").textContent,/inside the selection/);
   pointer("pointerdown",8.5,9.5);const filled=pixels();protectedOutside(initial,filled);
   assert.deepEqual(rgba(8,9),[136,204,238,255]);assert.deepEqual(rgba(16,13),[136,204,238,255]);
   assert.deepEqual(rgba(15,9),[165,102,68,255]);
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(filled.equals(pixels()));
   // Opaque paint, partial and full erasure, locked paint with alpha kept.
   paint("#cfa042",8,[[1.5,10.5],[23.5,10.5]]);
   const painted=pixels();protectedOutside(initial,painted);
   assert.deepEqual(rgba(7,10),[207,160,66,255]);assert.deepEqual(rgba(16,13),[207,160,66,255]);
   get("opacity").value="50";get("eraser").click();get("size").value="4";stroke([[1.5,10.5],[23.5,10.5]]);
   const erased=pixels();protectedOutside(initial,erased);assert(rgba(8,10)[3]>=127&&rgba(8,10)[3]<=128);
   get("undo").click();assert(painted.equals(pixels()));
   get("opacity").value="100";get("eraser").click();stroke([[1.5,10.5],[23.5,10.5]]);
   assert.equal(rgba(8,10)[3],0);protectedOutside(initial,pixels());
   get("undo").click();assert(painted.equals(pixels()));
   get("opacity").value="50";get("lock-alpha").checked=true;
   paint("#9ba0b1",8,[[1.5,11.5],[23.5,11.5]]);
   const locked=pixels();protectedOutside(initial,locked);for(let i=3;i<locked.length;i+=4)assert.equal(locked[i],painted[i]);
   get("undo").click();assert(painted.equals(pixels()));
   get("brush").click();pointer("pointerdown",1.5,11.5);pointer("pointermove",23.5,11.5);pointer("pointercancel",23.5,11.5);
   assert(painted.equals(pixels()));
   // SelectionGuide is not art. Clearing/replacing selection is transient.
   get("clear-selection").click();assert.match(get("selection-status").textContent,/Selection off/);
   assert(pinctx.getImageData(0,0,w,h).data.every(v=>v===0));assert(painted.equals(pixels()));
   // Even-odd self-crossing contour: two equal triangular lobes, center
   // crossing sits at integer (12,12), not a pixel center.
   lasso([[8,8],[16,16],[8,16],[16,8],[8,8]]);
   assert.match(get("selection-status").textContent,/32 native pixels editable/);
   assert(painted.equals(pixels()));
   lasso(contour);get("seed-following").click();assert.match(get("selection-status").textContent,/Selection off/);
   get("undo").click();assert(painted.equals(pixels()));
   lasso(contour);await get("draft").click();await waitDownload();const draft=download.blob;download=null;
   get("reopen").files=[draft];await get("reopen").emit("change");
   assert.match(get("selection-status").textContent,/Selection off/);assert(painted.equals(pixels()));
 }else if(mode==="soft"){
   // Continuous soft coverage is strongest at the center and smoothly fades
   // to zero at the radius. Repeated pointer samples and retracing preserve
   // the exact mask for the same constant-width path.
   get("hardness").value="20";get("hardness").emit("input");
   assert.equal(get("hardness-label").textContent,"20%");
   get("opacity").value="50";get("lock-alpha").checked=true;
   paint("#efc68e",1,[[5,5]]);
   assert(initial.equals(pixels())&&get("undo").disabled&&get("download").disabled);
   assert.match(get("status").textContent,/covered no native pixel/);
   paint("#efc68e",10,[[6.5,10.5],[17.5,10.5]]);
   const sparse=pixels();
   assert.deepEqual(rgba(12,10),[202,150,105,255]);
   assert(rgba(12,12)[0]>rgba(12,14)[0]&&rgba(12,14)[0]>rgba(12,15)[0]);
   assert.deepEqual(rgba(12,15),[165,102,68,255]);
   for(let i=3;i<sparse.length;i+=4)assert.equal(sparse[i],initial[i]);
   get("undo").click();assert(initial.equals(pixels()));
   paint("#efc68e",10,[[6.5,10.5],[8.5,10.5],[12.5,10.5],[17.5,10.5],[9.5,10.5],[17.5,10.5]]);
   assert(sparse.equals(pixels()),"soft stroke depends on sample density");
   paint("#efc68e",10,[[6.5,10.5],[17.5,10.5]]);
   assert(rgba(12,10)[0]>202);get("undo").click();assert(sparse.equals(pixels()));
   get("undo").click();assert(initial.equals(pixels()));
   // The exact silhouette lock applies to low-alpha edge RGB as well as
   // solid pixels; a stroke on the edge must not add a visible background.
   get("hardness").value="15";get("opacity").value="100";
   paint("#f1dbd6",5,[[.5,1.5],[1.5,1.5]]);
   const edge=pixels();assert(!edge.equals(initial));
   for(let i=3;i<edge.length;i+=4)assert.equal(edge[i],initial[i]);
   assert.equal(rgba(0,1)[3],1);assert.equal(rgba(1,1)[3],13);assert.equal(rgba(0,0)[3],0);
   get("undo").click();assert(initial.equals(pixels()));
   // Unlocked soft ink can add gradual alpha to clear pixels; partial soft
   // erasure uses the same coverage, with undo preserving exact old pixels.
   get("hardness").value="0";get("lock-alpha").checked=false;get("opacity").value="100";
   paint("#88ccee",6,[[9.5,20.5],[15.5,20.5]]);
   const added=pixels(),outer=rgba(12,22)[3];
   assert.equal(rgba(12,20)[3],255);assert(outer>0&&outer<rgba(12,21)[3]);assert.equal(rgba(12,23)[3],0);
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(added.equals(pixels()));
   get("eraser").click();get("size").value="10";get("opacity").value="50";stroke([[6.5,10.5],[17.5,10.5],[6.5,10.5]]);
   assert([127,128].includes(rgba(12,10)[3]));assert(rgba(12,12)[3]>rgba(12,10)[3]&&rgba(12,12)[3]<255);assert.equal(rgba(12,15)[3],255);
   get("undo").click();assert(added.equals(pixels()));
   get("undo").click();assert(initial.equals(pixels()));
   // A canceled soft stroke and changing settings midstroke must not mutate
   // the old image. A concave lasso prevents feathering into the notch.
   get("brush").click();pointer("pointerdown",7.5,10.5);pointer("pointermove",17.5,10.5);
   assert(get("hardness").disabled);pointer("pointercancel",17.5,10.5);assert(initial.equals(pixels()));
   get("lasso").click();stroke([[7,8],[12,8],[12,12],[17,12],[17,15],[7,15],[7,8]]);
   get("hardness").value="35";get("opacity").value="70";get("lock-alpha").checked=true;
   paint("#56698d",12,[[2.5,11.5],[22.5,11.5]]);
   const final=pixels();assert(!final.equals(initial));
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
     const i=(y*w+x)*4;assert.equal(final[i+3],initial[i+3]);
     if(!(x>=7&&x<17&&y>=8&&y<15&&(x<12||y>=12)))assert(initial.subarray(i,i+4).equals(final.subarray(i,i+4)));
   }
   // Draft reopen retains the edited native raster and resets selection.
   await get("draft").click();await waitDownload();const draft=download.blob;download=null;
   get("reopen").files=[draft];await get("reopen").emit("change");
   assert.match(get("selection-status").textContent,/Selection off/);assert(final.equals(pixels()));
 }else if(mode==="glaze"){
   // These expectations are evaluated against actual decoded Canvas pixels,
   // not a mocked blend mode or a reimplementation of the painter.
   const checkAlpha=(before,after)=>{for(let i=3;i<before.length;i+=4)assert.equal(after[i],before[i]);};
   const calc=(base,tint,mode,opacity)=>base.slice(0,3).map((b,k)=>Math.round(mode==="multiply"?b*(1-opacity+opacity*tint[k]/255):b+(255-b)*tint[k]*opacity/255)).concat(base[3]);
   assert(get("glaze").disabled,"unlocked brush must not use the glaze");
   get("lock-alpha").checked=true;get("lock-alpha").emit("change");assert(!get("glaze").disabled);
   get("glaze").value="multiply";get("opacity").value="50";
   const base=rgba(10,10),ink=rgba(12,10),white=rgba(14,10);
   // Fixed native rectangle and crossing strokes: the saturated ink, white
   // and interior color retain exact alpha and obey channel arithmetic.
   get("marquee").click();stroke([[7.5,8.5],[16.5,14.5]]);assert(get("glaze").disabled);
   get("brush").click();assert(!get("glaze").disabled);
   paint("#8090a0",5,[[5.5,10.5],[18.5,10.5]]);
   assert.deepEqual(rgba(10,10),calc(base,[128,144,160],"multiply",.5));
   assert.deepEqual(rgba(12,10),ink,"multiply must not lift black linework");
   assert.deepEqual(rgba(14,10),calc(white,[128,144,160],"multiply",.5));
   const multiplied=pixels();checkAlpha(initial,multiplied);get("undo").click();assert(initial.equals(pixels()));
   // Freeze blend at pointerdown and do not compound retraced samples.
   get("color").value="#8090a0";get("size").value="5";
   pointer("pointerdown",5.5,10.5);assert(get("glaze").disabled);
   get("glaze").value="screen";pointer("pointermove",18.5,10.5);
   pointer("pointermove",5.5,10.5);pointer("pointermove",18.5,10.5);pointer("pointerup",18.5,10.5);
   assert.deepEqual(rgba(10,10),calc(base,[128,144,160],"multiply",.5));
   assert.deepEqual(rgba(12,10),ink);
   get("undo").click();assert(initial.equals(pixels()));
   get("redo").click();get("undo").click();assert(initial.equals(pixels()));
   // Screen on the same source, not on an already darkened result.
   get("glaze").value="screen";paint("#8090a0",5,[[5.5,10.5],[18.5,10.5]]);
   const screened=pixels();checkAlpha(initial,screened);
   assert.deepEqual(rgba(10,10),calc(base,[128,144,160],"screen",.5));
   assert.deepEqual(rgba(14,10),white,"Screen must retain white");
   get("undo").click();assert(initial.equals(pixels()));
   // Identity tints cannot consume the one-stroke undo budget or erase redo.
   const history=get("history").textContent;get("glaze").value="multiply";
   paint("#ffffff",5,[[5.5,10.5],[18.5,10.5]]);assert.equal(get("history").textContent,history);
   assert(initial.equals(pixels()));get("glaze").value="screen";
   paint("#000000",5,[[5.5,10.5],[18.5,10.5]]);assert.equal(get("history").textContent,history);
   assert(initial.equals(pixels()));
   // Cancel a soft, selected glaze after actual interim repaint.
   get("hardness").value="35";get("color").value="#c08020";
   pointer("pointerdown",9.5,10.5);pointer("pointermove",14.5,10.5);
   assert(!initial.equals(pixels()));pointer("pointercancel",14.5,10.5);
   assert(initial.equals(pixels()));
   // Lasso-constrained soft multiply; brush crosses neighboring ink and
   // gaps, but only local hard-selected ink receives the tonal glaze.
   get("lasso").click();stroke([[7,8],[17,8],[17,15],[7,15],[7,8]]);
   get("opacity").value="60";get("glaze").value="multiply";get("hardness").value="35";
   paint("#6080bf",8,[[5.5,11.5],[18.5,11.5],[6.5,11.5]]);
   const soft=pixels();assert(!initial.equals(soft));checkAlpha(initial,soft);
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
     const p=(y*w+x)*4;
     if(x<7||x>=17||y<8||y>=15||initial[p+3]===0)
       assert.deepEqual(soft.subarray(p,p+4),initial.subarray(p,p+4));
     else for(let k=0;k<3;k++)assert(soft[p+k]<=initial[p+k]);
   }
   get("undo").click();assert(initial.equals(pixels()));
   // Region fill works even with the brush setting unlocked, but is
   // selection- and connected-ink-bounded, with no in-place seed drift.
   get("lock-alpha").checked=false;get("lock-alpha").emit("change");assert(get("glaze").disabled);
   get("fill").click();assert(!get("glaze").disabled);
   get("glaze").value="screen";get("tolerance").value="4";get("opacity").value="50";get("color").value="#104040";
   const nearby=rgba(9,9);pointer("pointerdown",8.5,9.5);
   const filled=pixels();checkAlpha(initial,filled);
   assert.deepEqual(rgba(8,9),calc(base,[16,64,64],"screen",.5));
   assert.deepEqual(rgba(9,9),calc(nearby,[16,64,64],"screen",.5));
   assert.deepEqual(rgba(12,10),ink);assert.deepEqual(rgba(14,10),white);
   assert.deepEqual(rgba(11,13),base,"isolated ink of identical color must not be filled");
   assert.deepEqual(rgba(6,9),base,"fill escaped selection");
   const marked=get("history").textContent;get("glaze").value="screen";get("color").value="#000000";
   pointer("pointerdown",8.5,9.5);assert.equal(get("history").textContent,marked);assert(filled.equals(pixels()));
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(filled.equals(pixels()));
   // An unlocked brush and eraser are ordinary paint even when a prior
   // multiply/screen setting is retained; do not apply that blend to new ink.
   get("clear-selection").click();get("hardness").value="100";get("opacity").value="100";get("glaze").value="multiply";
   paint("#ddaa77",3,[[10.5,23.5]]);
   assert(get("glaze").disabled);assert.deepEqual(rgba(10,23),[221,170,119,255]);get("undo").click();assert(filled.equals(pixels()));
   get("eraser").click();assert(get("glaze").disabled);get("size").value="3";stroke([[10.5,10.5]]);
   assert.equal(rgba(10,10)[3],0);get("undo").click();assert(filled.equals(pixels()));
   await get("draft").click();await waitDownload();const draft=download.blob;download=null;
   get("reopen").files=[draft];await get("reopen").emit("change");assert(filled.equals(pixels()));
 }else if(mode==="ink-reserve"){
   const checkAlpha=(before,after)=>{for(let i=3;i<before.length;i+=4)assert.equal(after[i],before[i]);};
   assert(get("ink-reserve").disabled&&get("ink-cutoff").disabled);
   get("lock-alpha").checked=true;get("lock-alpha").emit("change");
   assert(!get("ink-reserve").disabled&&get("ink-cutoff").disabled);
   get("ink-reserve").checked=true;get("ink-reserve").emit("change");
   assert(!get("ink-cutoff").disabled);
   get("ink-cutoff").value="80";get("ink-cutoff").emit("input");assert.equal(get("ink-cutoff-label").textContent,"80 / 255");
   get("glaze").value="screen";get("opacity").value="100";
   get("marquee").click();stroke([[7.5,8.5],[16.5,14.5]]);assert(get("ink-reserve").disabled&&get("ink-cutoff").disabled);
   get("brush").click();assert(!get("ink-cutoff").disabled);
   // Exact 0, 1/2 and 1 weights at max-channel values 80, 96, 112.
   // The cutoff and enable flag are frozen at pointerdown, even if DOM
   // values change mid-stroke. Retracing can't compound the single glaze.
   get("color").value="#ffffff";get("size").value="5";
   pointer("pointerdown",7.5,10.5);
   assert(get("ink-reserve").disabled&&get("ink-cutoff").disabled);
   get("ink-reserve").checked=false;get("ink-cutoff").value="160";
   pointer("pointermove",16.5,10.5);pointer("pointermove",7.5,10.5);pointer("pointerup",16.5,10.5);
   assert.deepEqual(rgba(8,10),[80,20,30,255]);
   assert.deepEqual(rgba(9,10),[176,148,138,255]);
   assert.deepEqual(rgba(10,10),[255,255,255,255]);
   assert.deepEqual(rgba(11,10),[35,40,45,255]);
   const brushed=pixels();checkAlpha(initial,brushed);
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){const q=(y*w+x)*4;
     if(x<7||x>=17||y<8||y>=15||initial[q+3]===0)assert.deepEqual(brushed.subarray(q,q+4),initial.subarray(q,q+4));}
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(brushed.equals(pixels()));
   get("undo").click();assert(initial.equals(pixels()));
   // Protected-only brush/connected fill must not create undo history.
   get("ink-reserve").checked=true;get("ink-reserve").emit("change");get("ink-cutoff").value="80";
   let history=get("history").textContent;paint("#ffffff",1,[[8.5,10.5]]);
   assert(initial.equals(pixels()));assert.equal(get("history").textContent,history);
   // The reserve also applies to Normal and Multiply, and a canceled
   // soft-tip preview must restore the exact pre-action raster and history.
   get("glaze").value="normal";paint("#ff0000",5,[[7.5,10.5],[16.5,10.5]]);
   assert.deepEqual(rgba(8,10),[80,20,30,255]);assert.deepEqual(rgba(9,10),[176,20,10,255]);assert.deepEqual(rgba(10,10),[255,0,0,255]);
   get("undo").click();assert(initial.equals(pixels()));
   get("glaze").value="multiply";get("color").value="#000000";get("hardness").value="50";
   pointer("pointerdown",10.5,10.5);pointer("pointermove",15.5,10.5);
   assert.deepEqual(rgba(10,10),[0,0,0,255]);assert.deepEqual(rgba(8,10),[80,20,30,255]);
   pointer("pointercancel",15.5,10.5);assert(initial.equals(pixels()));
   get("hardness").value="100";get("glaze").value="screen";history=get("history").textContent;
   get("lock-alpha").checked=false;get("lock-alpha").emit("change");assert(get("ink-cutoff").disabled);
   // Region fill keeps ordinary connected traversal even where the reserve
   // prevents paint. Exact cutoff pixel is unchanged; partial and bright
   // pixels reached through the same connected region receive their weights.
   get("fill").click();assert(!get("ink-cutoff").disabled);
   get("tolerance").value="0";get("color").value="#ffffff";
   pointer("pointerdown",8.5,10.5);assert(initial.equals(pixels()));assert.equal(get("history").textContent,history);
   get("tolerance").value="64";pointer("pointerdown",8.5,10.5);
   const filled=pixels();checkAlpha(initial,filled);
   assert.deepEqual(rgba(8,10),[80,20,30,255]);
   assert.deepEqual(rgba(9,10),[176,148,138,255]);
   assert.deepEqual(rgba(10,10),[255,255,255,255]);
   assert.deepEqual(rgba(11,10),[35,40,45,255]);
   // Undo/redo and inactive behavior for unrestricted new ink.
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(filled.equals(pixels()));
   get("brush").click();assert(get("ink-reserve").disabled);
   get("clear-selection").click();paint("#112233",3,[[23.5,23.5]]);
   assert.deepEqual(rgba(23,23),[17,34,51,255]);get("undo").click();assert(filled.equals(pixels()));
   get("eraser").click();assert(get("ink-reserve").disabled);get("size").value="3";stroke([[11.5,10.5]]);
   assert.equal(rgba(11,10)[3],0);get("undo").click();assert(filled.equals(pixels()));
   await get("draft").click();await waitDownload();const draft=download.blob;download=null;
   get("reopen").files=[draft];await get("reopen").emit("change");assert(filled.equals(pixels()));
 }else if(mode==="material"){
   const contains=(x,y)=>(x>=5&&x<19&&y>=6&&y<12)||(x>=14&&x<19&&y>=12&&y<15);
   const rgb=[165,102,68],match=(x,y)=>{const q=(y*w+x)*4;
     return contains(x,y)&&initial[q+3]>0&&rgb.every((v,k)=>Math.abs(initial[q+k]-v)<=4);};
   const count=Array.from({length:w*h},(_,i)=>match(i%w,Math.floor(i/w))).filter(Boolean).length;
   get("pin-guides").checked=false;get("pin-guides").emit("change");
   assert(pinctx.getImageData(0,0,w,h).data.every(v=>v===0));
   assert(get("material-tolerance").disabled);
   get("material").click();assert(!get("material-tolerance").disabled);
   get("material-tolerance").value="0";get("material-tolerance").emit("input");
   assert.equal(get("material-tolerance-label").textContent,"0 / 64");
   pointer("pointerdown",7.5,8.5);assert.match(get("selection-status").textContent,/Material · #a56644 ±0/);
   const firstStatus=get("selection-status").textContent;
   assert(initial.equals(pixels())&&get("undo").disabled&&get("download").disabled);
   assert(pinctx.getImageData(0,0,w,h).data.some(v=>v>0),"material contour absent");
   pointer("pointerdown",23.5,23.5);assert.equal(get("selection-status").textContent,firstStatus);
   assert.match(get("status").textContent,/inside the selection/);
   get("clear-selection").click();assert(pinctx.getImageData(0,0,w,h).data.every(v=>v===0));pointer("pointerdown",23.5,23.5);
   assert.match(get("status").textContent,/transparent background/);
   assert.match(get("selection-status").textContent,/Selection off/);
   // A concave lasso confines the sampled RGB mask even where the same
   // source material continues outside it. Geometry, overlay, and color
   // sampling alone never modify the native artwork or history.
   get("lasso").click();stroke([[5,6],[19,6],[19,15],[14,15],[14,12],[5,12],[5,6]]);
   get("material").click();get("material-tolerance").value="4";
   pointer("pointerdown",7.5,8.5);
   assert.equal(get("selection-status").textContent,"Material · #a56644 ±4 · "+count+" native pixels editable · outside protected");
   assert(pinctx.getImageData(0,0,w,h).data.some(v=>v>0));assert(initial.equals(pixels())&&get("undo").disabled);
   get("lock-alpha").checked=true;get("opacity").value="100";get("brush").click();
   assert(get("material-tolerance").disabled);
   paint("#4488cc",14,[[2.5,10.5],[21.5,10.5]]);
   const brushed=pixels();
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
     const p=(y*w+x)*4;assert.equal(brushed[p+3],initial[p+3]);
     if(!match(x,y))assert.deepEqual(brushed.subarray(p,p+4),initial.subarray(p,p+4));
   }
   assert.deepEqual(rgba(7,8),[68,136,204,255]);
   assert.deepEqual(rgba(14,8),[68,136,204,255]); // disconnected material
   assert.deepEqual(rgba(8,8),[68,136,204,255]); // close variant
   assert.deepEqual(rgba(11,8),[40,50,60,255]); // material boundary
   assert.deepEqual(rgba(3,8),rgb.concat(255)); // same color outside lasso
   // Frozen mask survives color change and disabled tolerance adjustment:
   // second different color does not select the formerly neighboring ink.
   get("material-tolerance").value="64";
   paint("#99bbdd",14,[[2.5,10.5],[21.5,10.5]]);
   const second=pixels();
   assert.deepEqual(rgba(7,8),[153,187,221,255]);
   assert.deepEqual(rgba(11,8),[40,50,60,255]);
   get("undo").click();assert(brushed.equals(pixels()));get("undo").click();assert(initial.equals(pixels()));
   get("redo").click();assert(brushed.equals(pixels()));get("undo").click();assert(initial.equals(pixels()));
   // Region fill within the sampled gate still obeys connected traversal.
   // A dark wall splits the selected material: only left segment fills.
   get("fill").click();get("tolerance").value="64";get("color").value="#679acd";
   pointer("pointerdown",7.5,8.5);const filled=pixels();
   assert.deepEqual(rgba(7,8),[103,154,205,255]);assert.deepEqual(rgba(14,8),rgb.concat(255));
   get("undo").click();assert(initial.equals(pixels()));
   // Unlocked eraser uses the same frozen material gate.
   get("lock-alpha").checked=false;get("eraser").click();get("size").value="8";stroke([[5.5,8.5],[18.5,8.5]]);
   const erased=pixels();assert.equal(rgba(7,8)[3],0);assert.equal(rgba(14,8)[3],0);
   assert.deepEqual(rgba(11,8),[40,50,60,255]);assert.deepEqual(rgba(3,8),rgb.concat(255));
   for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(!match(x,y)){
     const p=(y*w+x)*4;assert.deepEqual(erased.subarray(p,p+4),initial.subarray(p,p+4));}
   get("undo").click();assert(initial.equals(pixels()));
   get("lock-alpha").checked=true;paint("#4488cc",14,[[2.5,10.5],[21.5,10.5]]);
   assert(brushed.equals(pixels()));
   await get("draft").click();await waitDownload();const draft=download.blob;download=null;
   get("reopen").files=[draft];await get("reopen").emit("change");assert.match(get("selection-status").textContent,/Selection off/);
   assert(brushed.equals(pixels()));
 }else if(mode==="material-feather"){
   const old=initial,rgb=[165,102,68],expectedWeight=(distance)=>distance<=8?255:distance>=32?0:Math.round(255*((32-distance)/24)**2*(3-2*(32-distance)/24));
   const target=[40,120,220],match=(x,y)=>x>=5&&x<19&&y>=6&&y<15;
   get("marquee").click();stroke([[5.5,6.5],[18.5,14.5]]);
   get("material").click();get("material-tolerance").value="32";get("material-feather").value="24";get("material-feather").emit("input");
   assert.equal(get("material-feather-label").textContent,"24 / 32");
   pointer("pointerdown",7.5,8.5);
   assert.match(get("selection-status").textContent,/feather 24.*partial/);
   assert(initial.equals(pixels())&&get("undo").disabled);
   // Re-sample with wider hard tolerance, retaining every previous fractional
   // weight. The mask intersects, not broadens or intensifies.
   get("material-tolerance").value="64";get("material-feather").value="0";pointer("pointerdown",7.5,8.5);
   assert.match(get("selection-status").textContent,/partial/);
   get("lock-alpha").checked=true;get("opacity").value="100";
   paint("#2878dc",16,[[5.5,10.5],[18.5,10.5],[5.5,10.5]]);
   const painted=pixels();
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
     const q=(y*w+x)*4;assert.equal(painted[q+3],old[q+3]);
     if(!match(x,y)||!old[q+3]||Math.max(...rgb.map((v,k)=>Math.abs(old[q+k]-v)))>=32)assert.deepEqual(painted.subarray(q,q+4),old.subarray(q,q+4));
   }
   for(let x=7;x<=11;x++){
     const base=Array.from(old.subarray((8*w+x)*4,(8*w+x)*4+3)),weight=expectedWeight((x-7)*8)/255;
     assert.deepEqual(rgba(x,8),[...base.map((v,k)=>Math.round(v+(target[k]-v)*weight)),255],x);
   }
   get("undo").click();assert(old.equals(pixels()));get("redo").click();assert(painted.equals(pixels()));get("undo").click();
   // Same gate for connected fill, no repeated weight on one action.
   get("fill").click();get("color").value="#2878dc";get("tolerance").value="64";pointer("pointerdown",7.5,8.5);
   for(let x=7;x<=11;x++)assert.deepEqual(rgba(x,8),Array.from(painted.subarray((8*w+x)*4,(8*w+x)*4+4)));
   get("undo").click();assert(old.equals(pixels()));
   // Eraser attenuates alpha according to the exact frozen weight.
   get("lock-alpha").checked=false;get("eraser").click();get("size").value="16";
   stroke([[5.5,10.5],[18.5,10.5],[5.5,10.5]]);
   for(let x=7;x<=11;x++)assert.equal(rgba(x,8)[3],255-expectedWeight((x-7)*8));
   get("undo").click();assert(old.equals(pixels()));
   // Unlocked opaque brush on solid pixels yields the same weighted RGB;
   // permit a one-channel Canvas premultiplication rounding difference.
   paint("#2878dc",16,[[5.5,10.5],[18.5,10.5],[5.5,10.5]]);
   for(let x=7;x<=11;x++){
     const expected=Array.from(painted.subarray((8*w+x)*4,(8*w+x)*4+4));
     assert(rgba(x,8).every((v,k)=>Math.abs(v-expected[k])<=1),x);
   }
   get("undo").click();assert(old.equals(pixels()));
   get("lock-alpha").checked=true;paint("#2878dc",16,[[5.5,10.5],[18.5,10.5]]);
   assert(painted.equals(pixels()),"retrace changed weighted stroke coverage");
   // A stabilized broad brush still applies frozen fractional material
   // weights exactly once. The radius only changes the centerline: here
   // the wide tip covers the entire selected band in both versions.
   get("undo").click();assert(old.equals(pixels()));get("stabilizer").value="4";
   paint("#2878dc",16,[[5.5,10.5],[18.5,10.5]]);
   for(let x=7;x<=11;x++)assert.deepEqual(rgba(x,8),Array.from(painted.subarray((8*w+x)*4,(8*w+x)*4+4)));
   const stableWeighted=pixels();
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
     const q=(y*w+x)*4;assert.equal(stableWeighted[q+3],old[q+3]);
     if(!match(x,y)||!old[q+3]||Math.max(...rgb.map((v,k)=>Math.abs(old[q+k]-v)))>=32)assert.deepEqual(stableWeighted.subarray(q,q+4),old.subarray(q,q+4));
   }
   get("undo").click();assert(old.equals(pixels()));get("stabilizer").value="0";get("redo").click();assert(stableWeighted.equals(pixels()));get("undo").click();
   paint("#2878dc",16,[[5.5,10.5],[18.5,10.5]]);assert(painted.equals(pixels()));
 }else if(mode==="straight"){
   const input=get("straight"),stabilizer=get("stabilizer");
   assert(!input.checked);stabilizer.value="8";input.checked=true;input.emit("change");
   assert(stabilizer.disabled);
   get("marquee").click();stroke([[7.2,8.1],[16.8,14.7]]);
   assert(input.disabled);get("brush").click();assert(!input.disabled);
   get("lock-alpha").checked=true;get("opacity").value="100";get("color").value="#2878dc";get("size").value="2";
   const initialGate=get("selection-status").textContent,history=get("history").textContent;
   const guideBefore=Buffer.from(pinctx.getImageData(0,0,w,h).data);
   pointer("pointerdown",4.5,10.5);
   pointer("pointermove",10.5,4.5);
   assert(initial.equals(pixels()),"straight preview altered candidate");assert(input.disabled);
   assert(!guideBefore.equals(Buffer.from(pinctx.getImageData(0,0,w,h).data)));
   pointer("pointercancel",10.5,4.5);
   assert(initial.equals(pixels()));assert.equal(get("history").textContent,history);
   assert(guideBefore.equals(Buffer.from(pinctx.getImageData(0,0,w,h).data)));
   pointer("pointerdown",4.5,10.5);pointer("pointermove",10.5,4.5);pointer("pointermove",12.5,18.5);
   assert(initial.equals(pixels()));
   pointer("pointerup",20.5,10.5);
   const finished=pixels();assert(!initial.equals(finished));assert.deepEqual(rgba(10,10),[40,120,220,255]);
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){const q=(y*w+x)*4;
     assert.equal(finished[q+3],initial[q+3]);
     if(x<7||x>=17||y<9||y>11||initial[q+3]===0)assert.deepEqual(finished.subarray(q,q+4),initial.subarray(q,q+4));}
   assert.equal(get("selection-status").textContent,initialGate);
   assert(guideBefore.equals(Buffer.from(pinctx.getImageData(0,0,w,h).data)));
   get("undo").click();assert(initial.equals(pixels()));
   pointer("pointerdown",8.5,10.5);pointer("pointermove",15.5,14.5);pointer("pointercancel",15.5,14.5);
   assert(!get("redo").disabled);get("redo").click();assert(finished.equals(pixels()));
   // Fixed contact pressure and no intermediate pressure accumulation.
   get("undo").click();
   const pen={pointerType:"pen",pressure:.25};
   pointer("pointerdown",4.5,10.5,pen);pointer("pointermove",12.5,14.5,{...pen,pressure:1});pointer("pointerup",20.5,10.5,{...pen,pressure:0});
   const narrow=pixels();get("undo").click();
   pointer("pointerdown",4.5,10.5,pen);pointer("pointerup",20.5,10.5,{...pen,pressure:0});
   assert(narrow.equals(pixels()));get("undo").click();assert(initial.equals(pixels()));
   get("lock-alpha").checked=false;get("eraser").click();get("opacity").value="50";get("size").value="4";
   pointer("pointerdown",4.5,10.5);pointer("pointermove",12.5,13.5);pointer("pointermove",20.5,10.5);
   assert(initial.equals(pixels()));pointer("pointerup",20.5,10.5);
   assert(rgba(10,10)[3]>=127&&rgba(10,10)[3]<=128);assert.deepEqual(rgba(10,14),Array.from(initial.subarray((14*w+10)*4,(14*w+10)*4+4)));
   get("undo").click();assert(initial.equals(pixels()));
   get("lock-alpha").checked=true;get("brush").click();get("opacity").value="100";get("size").value="2";
   pointer("pointerdown",4.5,10.5);pointer("pointerup",20.5,10.5);assert(finished.equals(pixels()));
   input.checked=false;input.emit("change");assert(!stabilizer.disabled);
 }else if(mode==="stabilizer"){
   const input=get("stabilizer"),guide=get("stabilizer-guide"),center=get("brush-center");
   const brushCenter=(x,y)=>{
     assert.equal(guide.hidden,false);
     assert(Math.abs(parseFloat(center.style.left)*w/100-x)<.0001,center.style.left);
     assert(Math.abs(parseFloat(center.style.top)*h/100-y)<.0001,center.style.top);
   };
   const path=[[4.5,10.5],[5.5,12.5],[6.5,8.5],[12.5,10.5],[20.5,10.5]];
   assert.equal(input.value,"0");assert(guide.hidden);
   get("lock-alpha").checked=true;get("opacity").value="100";get("size").value="2";get("color").value="#2878dc";
   input.value="4";input.emit("input");assert.equal(get("stabilizer-label").textContent,"4 px");
   pointer("pointerdown",...path[0]);brushCenter(4.5,10.5);assert(input.disabled);
   const first=pixels();
   pointer("pointermove",...path[1]);pointer("pointermove",...path[2]);brushCenter(4.5,10.5);assert(first.equals(pixels()));
   // Coalesced input is passed through the same filter. No release snap.
   const c=(x,y)=>({clientX:displayLeft+x*displayScale,clientY:displayTop+y*displayScale,pointerType:"mouse"});
   pointer("pointermove",...path[4],{getCoalescedEvents:()=>[c(...path[3]),c(...path[4])]});
   brushCenter(16.5,10.5);const preview=pixels();
   for(let i=0;i<20;i++)pointer("pointermove",...path[4]);
   assert(preview.equals(pixels()),"Repeated raw samples at tether radius added coverage");pointer("pointerup",...path[4]);assert(guide.hidden);assert(preview.equals(pixels()));
   const stable=pixels();assert(!initial.equals(stable));
   assert.deepEqual(rgba(10,10),[40,120,220,255]);
   for(const [x,y] of [[5,12],[6,8],[20,10]])assert.deepEqual(rgba(x,y),Array.from(initial.subarray((y*w+x)*4,(y*w+x)*4+4)));
   for(let i=3;i<initial.length;i+=4)assert.equal(initial[i],stable[i]);
   get("undo").click();assert(initial.equals(pixels()));get("redo").click();assert(stable.equals(pixels()));get("undo").click();
   // Zero stabilization is the direct brush; a jitter excursion and
   // release point actually become painted in this control.
   input.value="0";stroke(path);assert(guide.hidden);assert(!stable.equals(pixels()));
   assert.deepEqual(rgba(5,12),[40,120,220,255]);assert.deepEqual(rgba(20,10),[40,120,220,255]);
   get("undo").click();assert(initial.equals(pixels()));
   // The stabilized result equals its explicit center path with the
   // existing brush. Native coordinate and zoom invariance, no guide ink.
   stroke([[4.5,10.5],[8.5,10.5],[16.5,10.5]]);assert(stable.equals(pixels()));get("undo").click();
   input.value="4";displayScale=2;displayLeft=-13;displayTop=-47;
   pointer("pointerdown",...path[0]);pointer("pointermove",...path[4]);pointer("pointercancel",...path[4]);assert(guide.hidden);assert(initial.equals(pixels()));assert(get("undo").disabled);
   stroke(path);assert(stable.equals(pixels()));get("undo").click();
   // Stabilizer does not change geometric selection; brush and eraser
   // retain independent clipping, and the setting is disabled during fill.
   get("marquee").click();assert(input.disabled);stroke([[7.5,8.5],[13.5,12.5]]);
   assert.equal(get("selection-status").textContent,"Protected outside [7, 14) × [8, 13)");
   get("brush").click();assert(!input.disabled);get("opacity").value="50";
   get("size").value="12";get("hardness").value="0";stroke(path);
   const gated=pixels();
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){const q=(y*w+x)*4;assert.equal(gated[q+3],initial[q+3]);if(x<7||x>=14||y<8||y>=13)assert.deepEqual(gated.subarray(q,q+4),initial.subarray(q,q+4));}
   assert(!gated.equals(initial));get("undo").click();assert(initial.equals(pixels()));
   get("lock-alpha").checked=false;get("eraser").click();stroke(path);const erased=pixels();
   assert(erased[(10*w+10)*4+3]<255);
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){const q=(y*w+x)*4;if(x<7||x>=14||y<8||y>=13)assert.deepEqual(erased.subarray(q,q+4),initial.subarray(q,q+4));}
   get("undo").click();assert(initial.equals(pixels()));get("fill").click();assert(input.disabled);get("clear-selection").click();
   // Pen events test the actual pressure-width code in the DOM adapter,
   // not hardware. Stationary pressure variation must not chase jitter.
   get("brush").click();get("opacity").value="100";get("hardness").value="100";get("size").value="8";get("lock-alpha").checked=true;
   const pen={pointerType:"pen",pressure:.25};
   pointer("pointerdown",10.5,9.5,pen);brushCenter(10.5,9.5);const light=pixels();
   pointer("pointermove",12.5,11.5,{...pen,pressure:1});brushCenter(10.5,9.5);const wide=pixels();assert(!light.equals(wide));assert.deepEqual(rgba(10,7),[40,120,220,255]);
   pointer("pointerup",12.5,11.5,{...pen,pressure:0});assert(wide.equals(pixels()));assert(guide.hidden);get("undo").click();
   assert(initial.equals(pixels()));
   // Final exact source-guarded line candidate.
   get("size").value="2";stroke(path);assert(stable.equals(pixels()));
 }else if(mode==="translate"){
   const preview=(dx,dy,duplicate=false)=>{
     const before=pixels(),hist=get("history").textContent;
     get("shift-x").value=String(dx);get("shift-y").value=String(dy);
     get("shift-mode").value=duplicate?"duplicate":"move";
     get("shift-preview").click();assert(!get("shift-apply").disabled);
     assert(before.equals(pixels()));assert.equal(hist,get("history").textContent);
   };
   const cancel=()=>{get("shift-cancel").click();assert(get("shift-apply").disabled);};
   get("marquee").click();stroke([[.1,.1],[1.8,1.8]]);
   get("lock-alpha").checked=true;get("lock-alpha").emit("change");
   assert(get("shift-preview").disabled);
   get("lock-alpha").checked=false;get("lock-alpha").emit("change");
   preview(-1,0);await get("shift-apply").click();assert.match(get("status").textContent,/clip visible/);assert(initial.equals(pixels()));cancel();
   preview(1,0);await get("shift-apply").click();assert.match(get("status").textContent,/Moved 2/);
   const shifted=pixels();assert(!shifted.equals(initial));assert.equal(rgba(0,1)[3],0);assert.equal(rgba(1,1)[3],1);assert.equal(rgba(2,1)[3],13);
   get("undo").click();assert(initial.equals(pixels()));
   get("marquee").click();stroke([[.1,.1],[1.8,1.8]]);preview(5,0);cancel();
   assert(!get("redo").disabled);assert(initial.equals(pixels()));get("redo").click();assert(shifted.equals(pixels()));
   get("marquee").click();stroke([[1.1,.1],[2.8,1.8]]);preview(4,0,true);
   await get("shift-apply").click();assert.match(get("status").textContent,/Duplicated 2/);
   const copied=pixels();assert(!copied.equals(shifted));
   get("undo").click();assert(shifted.equals(pixels()));get("redo").click();assert(copied.equals(pixels()));
   get("material").click();pointer("pointerdown",11.5,6.5);assert(get("shift-preview").disabled);
   get("clear-selection").click();
 }else if(mode==="reflect"){
   const preview=action=>{
     const before=pixels(),hist=get("history").textContent;
     get("shift-mode").value=action;get("shift-mode").emit("input");
     assert(get("shift-x").disabled&&get("shift-y").disabled);
     get("shift-preview").click();assert(!get("shift-apply").disabled);
     assert.match(get("status").textContent,/reflection geometry/);
     assert(before.equals(pixels()));assert.equal(hist,get("history").textContent);
   };
   const selectRect=points=>{get("marquee").click();stroke(points);};
   const selectLasso=points=>{get("lasso").click();stroke(points);};
   const cancel=()=>{get("shift-cancel").click();assert(get("shift-apply").disabled);};
   selectRect([[.1,.1],[3.8,2.8]]);
   get("lock-alpha").checked=true;get("lock-alpha").emit("change");assert(get("shift-preview").disabled);
   get("lock-alpha").checked=false;get("lock-alpha").emit("change");
   preview("flip-x");cancel();assert(initial.equals(pixels()));assert(get("download").disabled);
   preview("flip-x");await get("shift-apply").click();assert.match(get("status").textContent,/Reflected 2/);
   const horizontal=pixels();assert.equal(rgba(3,1)[3],1);assert.equal(rgba(2,1)[3],13);
   get("undo").click();assert(initial.equals(pixels()));
   selectRect([[.1,.1],[3.8,2.8]]);preview("flip-x");cancel();assert(!get("redo").disabled);
   get("clear-selection").click();get("redo").click();assert(horizontal.equals(pixels()));
   selectRect([[2.1,.1],[3.8,3.8]]);preview("flip-y");await get("shift-apply").click();
   assert.match(get("status").textContent,/Reflected 2/);const vertical=pixels();
   assert.equal(rgba(3,2)[3],1);assert.equal(rgba(2,2)[3],13);
   get("undo").click();assert(horizontal.equals(pixels()));get("redo").click();assert(vertical.equals(pixels()));
   selectLasso([[24.1,.1],[31.8,6.8],[24.1,6.8],[24.1,.1]]);
   preview("flip-x");await get("shift-apply").click();assert.match(get("status").textContent,/overlaps existing/);assert(vertical.equals(pixels()));cancel();
   selectRect([[10.1,5.1],[24.8,7.8]]);preview("flip-x");await get("shift-apply").click();assert.match(get("status").textContent,/damage registration/);assert(vertical.equals(pixels()));cancel();
   selectRect([[25.1,1.1],[25.8,1.8]]);preview("flip-x");await get("shift-apply").click();assert.match(get("status").textContent,/unchanged/);assert(vertical.equals(pixels()));cancel();
   selectLasso([[24.1,8.1],[31.8,8.1],[24.1,14.8],[24.1,8.1]]);
   preview("flip-x");await get("shift-apply").click();assert.match(get("status").textContent,/Reflected 2/);
   const final=pixels();get("undo").click();assert(vertical.equals(pixels()));get("redo").click();assert(final.equals(pixels()));
   get("material").click();pointer("pointerdown",11.5,6.5);assert(get("shift-preview").disabled);
   get("clear-selection").click();
 }else if(mode==="recipe"){
   const recipe=JSON.parse(fs.readFileSync(recipePath,"utf8"));
   for(const row of recipe){get("hardness").value=String(row.hardness??100);get("stabilizer").value=String(row.stabilizer??0);get("opacity").value=String(row.opacity??100);get("lock-alpha").checked=!!row.lockAlpha;get("glaze").value=row.glaze??"normal";get("ink-reserve").checked=row.inkCutoff!=null;get("ink-cutoff").value=String(row.inkCutoff??80);if(row.kind==="paint")paint(row.color,row.size,row.points);
     else if(row.kind==="fill"){get("fill").click();get("color").value=row.color;get("tolerance").value=String(row.tolerance??0);pointer("pointerdown",...row.point);}
     else if(row.kind==="erase"){get("eraser").click();get("size").value=String(row.size);stroke(row.points);}
     else if(row.kind==="seed")get("seed-"+row.role).click();
     else if(row.kind==="select"){get("marquee").click();stroke(row.points);}
     else if(row.kind==="lasso"){get("lasso").click();stroke(row.points);}
     else if(row.kind==="material"){get("material").click();get("material-tolerance").value=String(row.tolerance??12);get("material-feather").value=String(row.feather??0);pointer("pointerdown",...row.point);}
     else if(row.kind==="clear")get("clear-selection").click();
     else throw Error("unknown trusted test recipe");}
 }else throw Error("bad test mode");
 const expectedPixels=pixels();
 await get("download").click();
 await waitDownload();assert.equal(download.name,d.entry.candidate);assert.equal(download.blob.type,"image/png");
 const data=Buffer.from(await download.blob.arrayBuffer());
 // Re-decode actual output with the native backend and compare art pixels;
 // original/tinted guides may be visible but cannot appear in this PNG.
 const decoded=new Image();await new Promise((resolve,reject)=>{decoded.onload=resolve;decoded.onerror=reject;decoded.src=data;});
 const c=createCanvas(w,h),cx=c.getContext("2d");cx.drawImage(decoded,0,0);
 // Native canvas PNG encoding is straight RGBA; premultiply round trips
 // can change low-alpha RGB by a unit. Alpha, fully opaque ink, and clear
 // pixels are required exactly, and the native test reports max delta.
 const bytes=cx.getImageData(0,0,w,h).data;let max=0;
 for(let i=0;i<bytes.length;i++){if(i%4===3||expectedPixels[i-i%4+3]===255||expectedPixels[i-i%4+3]===0)assert.equal(bytes[i],expectedPixels[i]);max=Math.max(max,Math.abs(bytes[i]-expectedPixels[i]));}
 assert(max<=3,"PNG decode differs from candidate unexpectedly");
 fs.writeFileSync(out,data);
 fs.writeFileSync(out+".json",JSON.stringify({native:[w,h],rgba_sha256:crypto.createHash("sha256").update(expectedPixels).digest("hex"),png_sha256:crypto.createHash("sha256").update(data).digest("hex"),decode_max_delta:max,actual_native_canvas:true,simulated_dom:true,source_overlay_pixels_excluded:true}));
})().catch(e=>{console.error(e);process.exit(1);});
"""


def native_handler(html, out, mode="small", recipe=None):
    node = shutil.which("node")
    if node is None:
        raise unittest.SkipTest("Node unavailable")
    try:
        subprocess.run([node, "-e", "require('@napi-rs/canvas')"], check=True, timeout=20, capture_output=True)
    except (subprocess.SubprocessError, OSError):
        raise unittest.SkipTest("optional native Node Canvas unavailable")
    subprocess.run([node, "-e", HARNESS, str(html), str(out), mode, str(recipe or ""),
                    hashlib.sha256(SCRIPT.encode()).hexdigest()], check=True, timeout=60)



def chromium_recipe(html, out, recipe, binary, *, viewport=(850,1100), inspect=None):
    """Exercise the generated offline document in actual local Chromium.

    An explicit test-only executable is required; no browser installation,
    remote site, credentials, or system browser session is accessed.
    """
    try:
        from playwright.sync_api import sync_playwright, expect
    except ImportError as exc:
        raise unittest.SkipTest("optional Python Playwright unavailable") from exc
    html,out=Path(html).resolve(),Path(out).resolve()
    if inspect is not None:
        inspect=Path(inspect);inspect.mkdir()
    rows=json.loads(Path(recipe).read_text()) if isinstance(recipe,(str,Path)) else recipe
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=str(binary),headless=True,
            args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            context=browser.new_context(accept_downloads=True,viewport={"width":viewport[0],"height":viewport[1]})
            page=context.new_page(); errors=[];external=[]
            page.on("pageerror",lambda exc:errors.append(str(exc)))
            def request(route):
                if route.request.url.startswith(("file:","data:","blob:")):route.continue_()
                else:external.append(route.request.url);route.abort()
            context.route("**/*",request)
            page.goto(html.as_uri());expect(page.locator("#status")).to_have_text(re.compile(r"^Ready\."),timeout=20000)
            art=page.locator("#art");status=page.locator("#status")
            assert not page.locator("#download").is_enabled()
            assert not page.locator("#undo").is_enabled()
            # Actual displayed Canvas bytes are distinct from straight source
            # RGBA at some antialiased edges. Record them for exact native
            # material-mask reconstruction during the proof.
            def displayed():
                encoded=art.evaluate("""canvas=>{const a=canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data;
                    let s='';for(let i=0;i<a.length;i+=32768)s+=String.fromCharCode(...a.subarray(i,i+32768));return btoa(s);}""")
                return base64.b64decode(encoded)
            initial=displayed()
            if inspect is not None:(inspect/"display-before.rgba").write_bytes(initial)
            def control(id,value):
                locator=page.locator("#"+id)
                # Actual browser DOM and input/change handlers, not a mocked
                # raster. The recipe invokes its numeric controls directly;
                # clicks and strokes use real pointer coordinates.
                locator.evaluate("(input,v)=>{if(input.type==='checkbox')input.checked=v;else input.value=String(v);input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));}",value)
            def click(id):
                page.locator("#"+id).click()
            def coords(points):
                scroll=page.locator(".stage-scroll");scroll.scroll_into_view_if_needed()
                # Fit-width on a tall or narrow cel may require local scroll.
                result=art.evaluate("""(canvas,points)=>{
                  const s=canvas.closest('.stage-scroll'),a=canvas.getBoundingClientRect(),r=s.getBoundingClientRect();
                  const mirrored=canvas.closest('.stage').dataset.mirrored==='true';
                  points=points.map(p=>[mirrored?canvas.width-p[0]:p[0],p[1]]);
                  const mean=points.reduce((acc,p)=>[acc[0]+p[0]/points.length,acc[1]+p[1]/points.length],[0,0]);
                  s.scrollLeft+=a.left+mean[0]*a.width/canvas.width-(r.left+r.width/2);
                  s.scrollTop+=a.top+mean[1]*a.height/canvas.height-(r.top+r.height/2);
                  const b=canvas.getBoundingClientRect(),c=s.getBoundingClientRect();
                  return points.map(p=>{const x=b.left+p[0]*b.width/canvas.width,y=b.top+p[1]*b.height/canvas.height;
                    if(x<=c.left||x>=c.right||y<=c.top||y>=c.bottom||x<0||y<0||x>=innerWidth||y>=innerHeight)throw Error('Recipe stroke outside visible canvas; use a smaller fit or shorter path');
                    return [x,y];});
                }""",points)
                return result
            brush_centers=[];navigation=[];straight_strokes=[];mirror_views=[]
            def navstate():
                return art.evaluate("""canvas=>{
                  const s=canvas.closest('.stage-scroll'),a=canvas.getBoundingClientRect(),r=s.getBoundingClientRect();
                  const x=r.left+s.clientLeft+s.clientWidth/2,y=r.top+s.clientTop+s.clientHeight/2;
                  return {left:s.scrollLeft,top:s.scrollTop,maxLeft:s.scrollWidth-s.clientWidth,maxTop:s.scrollHeight-s.clientHeight,
                    width:a.width,height:a.height,nativeWidth:canvas.width,nativeHeight:canvas.height,cx:x,cy:y,
                    anchorX:Math.max(0,Math.min(1,(x-a.left)/a.width)),anchorY:Math.max(0,Math.min(1,(y-a.top)/a.height)),
                    originX:a.left,originY:a.top,mirrored:canvas.closest('.stage').dataset.mirrored==='true'};
                }""")
            def stroke(points, stabilizer=0, keep_view=False, straight=False, cancel=False):
                if keep_view:
                    page.locator("#stage-scroll").scroll_into_view_if_needed()
                    n=navstate()
                    c=[[n["originX"]+(n["nativeWidth"]-p[0] if n["mirrored"] else p[0])*n["width"]/n["nativeWidth"],n["originY"]+p[1]*n["height"]/n["nativeHeight"]] for p in points]
                    for x,y in c:
                        assert 0<x<viewport[0] and 0<y<viewport[1]
                        assert page.evaluate("""pt=>document.elementFromPoint(...pt)?.id==='art'""",[x,y]),(x,y)
                else:c=coords(points)
                before=displayed() if straight else None
                hist=page.locator("#history").inner_text() if straight else None
                page.mouse.move(*c[0]);page.mouse.down()
                guide=page.locator("#stabilizer-guide")
                centers=[]
                def record_center():
                    assert guide.is_visible()
                    center=page.locator("#brush-center").evaluate("""marker=>{
                      const canvas=document.getElementById('art'),a=canvas.getBoundingClientRect(),m=marker.getBoundingClientRect();
                      const mirrored=canvas.closest('.stage').dataset.mirrored==='true';
                      const x=parseFloat(marker.style.left)/100,y=parseFloat(marker.style.top)/100;
                      return {native:[x*canvas.width,y*canvas.height],
                        screenError:[m.left+m.width/2-(a.left+(mirrored?1-x:x)*a.width),m.top+m.height/2-(a.top+y*a.height)],
                        mirrored,transform:getComputedStyle(marker.parentElement).transform};
                    }""")
                    assert center["transform"]==("matrix(-1, 0, 0, 1, 0, 0)" if center["mirrored"] else "none"),center
                    assert all(abs(v)<1.1 for v in center["screenError"]),center
                    centers.append(center["native"])
                if stabilizer:record_center()
                for pt in c[1:]:
                    page.mouse.move(*pt)
                    if stabilizer:record_center()
                if stabilizer:
                    assert guide.is_visible()
                    before_release=displayed()
                    if inspect is not None:page.screenshot(path=str(inspect/f"{i:02d}-brush-center.png"),full_page=True)
                    page.mouse.up()
                    assert before_release==displayed(),"Stabilized stroke snapped on release"
                    brush_centers.append(centers)
                elif straight:
                    assert displayed()==before,"straight preview painted before release"
                    assert not page.locator("#straight").is_enabled()
                    assert not page.locator("#mirror").is_enabled()
                    before_mirror=page.locator("#mirror").get_attribute("aria-pressed")
                    page.keyboard.press("v")
                    assert page.locator("#mirror").get_attribute("aria-pressed")==before_mirror
                    if inspect is not None:page.screenshot(path=str(inspect/f"{i:02d}-straight-preview.png"),full_page=True)
                    if cancel:art.dispatch_event("pointercancel",{"pointerId":1,"isPrimary":True,"pointerType":"mouse"})
                    page.mouse.up()
                    if cancel:
                        assert displayed()==before and page.locator("#history").inner_text()==hist
                    straight_strokes.append({"cancel":cancel,"preview_unchanged":True})
                else:page.mouse.up()
                assert not guide.is_visible()

            selections=[];geometric=[]
            # For the independent actual pixel checks and visual inspection,
            # hide source guides; mask contour remains on registration layer.
            control("previous",False);control("following",False);control("pin-guides",False)
            assert displayed()==initial
            for i,row in enumerate(rows):
                kind=row["kind"]
                if kind=="lasso" or kind=="select":
                    click("lasso" if kind=="lasso" else "marquee");stroke(row["points"]);geometric.append(page.locator("#selection-status").inner_text())
                elif kind=="material":
                    click("material");control("material-tolerance",row.get("tolerance",12));control("material-feather",row.get("feather",0))
                    x,y=coords([row["point"]])[0];page.mouse.click(x,y)
                    msg=page.locator("#selection-status").inner_text();assert msg.startswith("Material · "),msg
                    selections.append(msg)
                    if inspect is not None:page.screenshot(path=str(inspect/f"{i:02d}-material.png"),full_page=True)
                elif kind=="shift":
                    panel=page.locator("details").filter(has=page.locator("#shift-x"))
                    if not panel.locator("summary").is_visible():raise AssertionError("missing translation panel")
                    if panel.get_attribute("open") is None:panel.locator("summary").click()
                    before=displayed();hist=page.locator("#history").inner_text()
                    enabled=[page.locator("#"+k).is_enabled() for k in ("download","undo","redo")]
                    flip=row.get("flip")
                    page.locator("#shift-mode").select_option(flip or ("duplicate" if row.get("duplicate") else "move"))
                    if flip:
                        assert not page.locator("#shift-x").is_enabled() and not page.locator("#shift-y").is_enabled()
                    else:
                        page.locator("#shift-x").fill(str(row["dx"]))
                        page.locator("#shift-y").fill(str(row["dy"]))
                    click("shift-preview")
                    assert displayed()==before and page.locator("#history").inner_text()==hist
                    assert page.locator("#shift-apply").is_enabled()
                    if row.get("cancel"):
                        click("shift-cancel")
                        assert displayed()==before and page.locator("#history").inner_text()==hist
                        assert enabled==[page.locator("#"+k).is_enabled() for k in ("download","undo","redo")]
                        assert not page.locator("#shift-apply").is_enabled()
                    else:
                        click("shift-apply")
                        if row.get("error"):
                            expect(status).to_have_text(re.compile(row["error"]),timeout=20000)
                            assert status.get_attribute("data-error")=="true"
                            assert displayed()==before and page.locator("#history").inner_text()==hist
                            assert enabled==[page.locator("#"+k).is_enabled() for k in ("download","undo","redo")]
                            click("shift-cancel")
                        else:
                            expect(status).to_have_text(re.compile(r"^(Moved|Duplicated|Reflected) "),timeout=20000)
                            assert displayed()!=before
                            assert page.locator("#selection-status").inner_text().startswith("Selection off")
                            if row.get("history"):
                                after=displayed();click("undo");assert displayed()==before
                                click("redo");assert displayed()==after
                elif kind=="clear":click("clear-selection")
                elif kind=="pick":
                    before=displayed();hist=page.locator("#history").inner_text()
                    click("pick");page.mouse.click(*coords([row["point"]])[0])
                    assert page.locator("#color").input_value()==row["color"]
                    assert page.locator("#brush").get_attribute("aria-pressed")=="true"
                    assert displayed()==before and hist==page.locator("#history").inner_text()
                elif kind in ("zoom","hand","mirror"):
                    before=displayed();sel=page.locator("#selection-status").inner_text();hist=page.locator("#history").inner_text()
                    enabled=[page.locator("#"+k).is_enabled() for k in ("undo","redo","download")]
                    page.locator("#stage-scroll").scroll_into_view_if_needed()
                    if kind=="zoom":
                        old=navstate()
                        page.locator("#zoom").select_option(row["value"])
                        new=navstate()
                        if row["value"]=="zNative":
                            assert new["width"]==new["nativeWidth"] and new["height"]==new["nativeHeight"],new
                        # Reproject the old native center onto the new
                        # viewport, tolerating browser's CSS-pixel rounding
                        # or intentional clamping at its outer edge.
                        for axis in ("X","Y"):
                            side,maxSide,extent=("left","maxLeft","width") if axis=="X" else ("top","maxTop","height")
                            want=new[side]+new["origin"+axis]+old["anchor"+axis]*new[extent]-new["c"+axis.lower()]
                            assert abs(new[side]-min(new[maxSide],max(0,want)))<=1.1,(old,new,axis,want)
                        navigation.append({"kind":kind,"zoom":row["value"],"before":old,"after":new})
                    elif kind=="mirror":
                        if row.get("guides"):
                            for id in ("previous","following","pin-guides"):control(id,True)
                        page.locator("#stage-scroll").focus()
                        old=navstate()
                        # Preserve source data and the actual native guide
                        # stores; a CSS-only transform mirrors all four.
                        layers=page.evaluate("""()=>['art','onion','pins'].map(id=>document.getElementById(id).toDataURL())""")
                        page.keyboard.press("v")
                        new=navstate()
                        assert new["mirrored"]!=old["mirrored"]
                        assert page.locator("#mirror").get_attribute("aria-pressed")==str(new["mirrored"]).lower()
                        transforms=page.evaluate("""()=>['art','onion','pins'].map(id=>getComputedStyle(document.getElementById(id)).transform)""")
                        assert transforms==(["matrix(-1, 0, 0, 1, 0, 0)"]*3 if new["mirrored"] else ["none"]*3),transforms
                        assert layers==page.evaluate("""()=>['art','onion','pins'].map(id=>document.getElementById(id).toDataURL())""")
                        want=new["left"]+new["originX"]+(1-old["anchorX"])*new["width"]-new["cx"]
                        assert abs(new["left"]-min(new["maxLeft"],max(0,want)))<=1.1,(old,new,want)
                        assert new["top"]==old["top"]
                        mirror_views.append({"before":old,"after":new,"transforms":transforms,"guide_and_art_stores_unchanged":True})
                        if inspect is not None:page.screenshot(path=str(inspect/f"{i:02d}-mirror.png"))
                        if row.get("guides"):
                            for id in ("previous","following","pin-guides"):control(id,False)
                    else:
                        page.locator("#stage-scroll").focus();page.keyboard.press("h")
                        assert page.locator("#pan").get_attribute("aria-pressed")=="true"
                        old=navstate();x,y=old["cx"],old["cy"]
                        dx,dy=row["delta"]
                        assert page.evaluate("""pt=>document.elementFromPoint(...pt)?.id==='art'""",[x,y]),old
                        page.mouse.move(x,y);page.mouse.down()
                        assert art.get_attribute("data-panning")=="true" and not page.locator("#zoom").is_enabled()
                        page.mouse.move(x+dx,y+dy,steps=3)
                        during=navstate()
                        for side,maximum,delta in (("left","maxLeft",dx),("top","maxTop",dy)):
                            want=max(0,min(old[maximum],old[side]-delta))
                            assert abs(during[side]-want)<=1.1,(old,during,side,want)
                        assert (during["left"],during["top"])!=(old["left"],old["top"]),"hand must actually move viewport"
                        if inspect is not None:page.screenshot(path=str(inspect/f"{i:02d}-pan.png"))
                        if row.get("cancel"):art.dispatch_event("pointercancel",{"pointerId":1,"isPrimary":True,"pointerType":"mouse"})
                        page.mouse.up();new=navstate()
                        if row.get("cancel"):assert (new["left"],new["top"])==(old["left"],old["top"]),(old,new)
                        else:assert (new["left"],new["top"])==(during["left"],during["top"]),(during,new)
                        assert art.get_attribute("data-panning")=="false" and page.locator("#zoom").is_enabled()
                        navigation.append({"kind":kind,"cancel":bool(row.get("cancel")),"before":old,"during":during,"after":new})
                    assert before==displayed() and sel==page.locator("#selection-status").inner_text()
                    assert hist==page.locator("#history").inner_text()
                    assert enabled==[page.locator("#"+k).is_enabled() for k in ("undo","redo","download")]
                elif kind=="paint":
                    click("brush");control("lock-alpha",bool(row.get("lockAlpha",False)))
                    control("glaze",row.get("glaze","normal"));control("ink-reserve",row.get("inkCutoff") is not None)
                    control("ink-cutoff",row.get("inkCutoff",80));control("hardness",row.get("hardness",100));control("stabilizer",row.get("stabilizer",0))
                    control("opacity",row.get("opacity",100));control("size",row["size"]);control("color",row["color"])
                    control("straight",bool(row.get("straight",False)))
                    stroke(row["points"],row.get("stabilizer",0) if not row.get("straight") else 0,row.get("keep_view",False),bool(row.get("straight",False)),bool(row.get("cancel",False)))
                elif kind=="undo":click("undo")
                elif kind=="redo":click("redo")
                else:raise ValueError(f"unsupported browser recipe row: {kind}")
                assert status.get_attribute("data-error")=="false",status.inner_text()
            final=displayed()
            assert final!=initial and page.locator("#download").is_enabled()
            if inspect is not None:
                (inspect/"display-after.rgba").write_bytes(final)
                page.screenshot(path=str(inspect/"painted.png"),full_page=True)
            def download(id,target):
                with page.expect_download(timeout=20000) as event:click(id)
                event.value.save_as(target)
                return event.value.suggested_filename
            name=download("download",out)
            assert not errors,(errors,external)
            if inspect is not None:
                draft=inspect/"draft.png";download("draft",draft)
                page.locator("#reopen").set_input_files(draft)
                expect(page.locator("#status")).to_have_text(re.compile(r"^Reopened"),timeout=20000)
                assert displayed()==final
                assert page.locator("#selection-status").inner_text().startswith("Selection off")
                reopened=inspect/"reopened.png";download("download",reopened)
                with Image.open(reopened) as image,Image.open(out) as candidate:
                    assert image.tobytes()==candidate.tobytes()
                page.screenshot(path=str(inspect/"reopened.png.screen.png"),full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),"viewport overflow"
            assert not errors and not external,(errors,external)
            result={"actual_browser":True,"browser":browser.version,"viewport":list(viewport),
                    "material_selections":selections,"geometric_selections":geometric,"stabilized_brush_centers":brush_centers,"navigation":navigation,"straight_strokes":straight_strokes,"mirror_views":mirror_views,"source_overlay_pixels_excluded":True,
                    "reopened_candidate_exact_rgba":inspect is not None,"filename":name,
                    "png_sha256":hashlib.sha256(out.read_bytes()).hexdigest(),
                    "display_rgba_sha256":hashlib.sha256(final).hexdigest(),"external_requests":0,"page_errors":0}
            out.with_name(out.name+".browser.json").write_text(json.dumps(result,indent=2))
            return result
        finally:browser.close()

def chromium_rotation(html, out, binary, *, viewport, inspect):
    """Actual browser orientation proof with independent CSS-transform projection."""
    from playwright.sync_api import sync_playwright, expect
    html,out,inspect=Path(html).resolve(),Path(out).resolve(),Path(inspect)
    inspect.mkdir()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=str(binary),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
        try:
            context=browser.new_context(accept_downloads=True,viewport={"width":viewport[0],"height":viewport[1]})
            page=context.new_page();errors=[];external=[];angles=[]
            page.on("pageerror",lambda error:errors.append(str(error)))
            def route(req):
                if req.request.url.startswith(("file:","data:","blob:")):req.continue_()
                else:external.append(req.request.url);req.abort()
            context.route("**/*",route)
            page.goto(html.as_uri())
            art=page.locator("#art");stage=page.locator("#stage");scroll=page.locator("#stage-scroll")
            expect(page.locator("#status")).to_have_text(re.compile(r"^Ready\."),timeout=20000)
            def native_layers():
                return page.evaluate("()=>['art','onion','pins'].map(id=>document.getElementById(id).toDataURL())")
            def pixels():return native_layers()[0]
            def hist():return page.locator("#history").inner_text()
            def selection():return page.locator("#selection-status").inner_text()
            def control(id,value):
                page.locator("#"+id).evaluate("(e,v)=>{if(e.type==='checkbox')e.checked=v;else e.value=String(v);e.dispatchEvent(new Event('change',{bubbles:true}));}",value)
            def click(id):page.locator("#"+id).click()
            def geometry():
                return art.evaluate("""e=>{const a=e.getBoundingClientRect(),s=e.closest('.stage'),g=s.closest('.rotation-shell').getBoundingClientRect(),v=e.closest('.stage-scroll'),r=v.getBoundingClientRect();
                  return {width:a.width,height:a.height,cssWidth:parseFloat(getComputedStyle(e).width),cssHeight:parseFloat(getComputedStyle(e).height),nativeWidth:e.width,nativeHeight:e.height,stage:[a.left,a.top,a.right,a.bottom],shell:[g.left,g.top,g.right,g.bottom],scroll:[v.scrollLeft,v.scrollTop],max:[v.scrollWidth-v.clientWidth,v.scrollHeight-v.clientHeight],center:[r.left+v.clientLeft+v.clientWidth/2,r.top+v.clientTop+v.clientHeight/2],angle:Number(s.dataset.angle),mirrored:s.dataset.mirrored==='true'};}""")
            def anchor():
                return art.evaluate("""e=>{const a=e.getBoundingClientRect(),s=e.closest('.stage'),v=e.closest('.stage-scroll'),r=v.getBoundingClientRect(),style=getComputedStyle(e),m=new DOMMatrix(getComputedStyle(s).transform==='none'?undefined:getComputedStyle(s).transform),mx=s.dataset.mirrored==='true'?-1:1;
                  const dx=r.left+v.clientLeft+v.clientWidth/2-a.left-a.width/2,dy=r.top+v.clientTop+v.clientHeight/2-a.top-a.height/2;
                  const bound=n=>Math.max(0,Math.min(1,n));return [bound(.5+mx*(m.a*dx+m.b*dy)/parseFloat(style.width)),bound(.5+(m.c*dx+m.d*dy)/parseFloat(style.height))];}""")
            def check_anchor(prior):
                error=art.evaluate("""(e,pt)=>{const a=e.getBoundingClientRect(),s=e.closest('.stage'),v=e.closest('.stage-scroll'),r=v.getBoundingClientRect(),style=getComputedStyle(e),m=new DOMMatrix(getComputedStyle(s).transform==='none'?undefined:getComputedStyle(s).transform),mx=s.dataset.mirrored==='true'?-1:1;
                  const dx=(pt[0]-.5)*parseFloat(style.width)*mx,dy=(pt[1]-.5)*parseFloat(style.height);
                  const wantX=v.scrollLeft+a.left+a.width/2+m.a*dx+m.c*dy-r.left-v.clientLeft-v.clientWidth/2,wantY=v.scrollTop+a.top+a.height/2+m.b*dx+m.d*dy-r.top-v.clientTop-v.clientHeight/2;
                  return [v.scrollLeft-Math.max(0,Math.min(v.scrollWidth-v.clientWidth,wantX)),v.scrollTop-Math.max(0,Math.min(v.scrollHeight-v.clientHeight,wantY))];}""",prior)
                assert all(abs(x)<1.1 for x in error),error
            def screen(points, *, center=True):
                scroll.scroll_into_view_if_needed()
                return art.evaluate("""(e,args)=>{const [pts,center]=args,s=e.closest('.stage'),v=e.closest('.stage-scroll');
                  function project(x,y){const a=e.getBoundingClientRect(),m=new DOMMatrix(getComputedStyle(s).transform==='none'?undefined:getComputedStyle(s).transform),style=getComputedStyle(e),mx=s.dataset.mirrored==='true'?-1:1;
                    const dx=(x/e.width-.5)*parseFloat(style.width)*mx,dy=(y/e.height-.5)*parseFloat(style.height);
                    return [a.left+a.width/2+m.a*dx+m.c*dy,a.top+a.height/2+m.b*dx+m.d*dy];}
                  if(center){const r=v.getBoundingClientRect(),p=project(pts.reduce((s,p)=>s+p[0],0)/pts.length,pts.reduce((s,p)=>s+p[1],0)/pts.length);
                    v.scrollLeft+=p[0]-r.left-v.clientLeft-v.clientWidth/2;v.scrollTop+=p[1]-r.top-v.clientTop-v.clientHeight/2;}
                  return pts.map(p=>{const q=project(...p);if(document.elementFromPoint(...q)?.id!=='art')throw Error('Point not on visible canvas: '+q);return q;});}""",[points,center])
            def stroke(points, *, cancel=False, lock=False):
                xy=screen(points);page.mouse.move(*xy[0]);page.mouse.down()
                if lock:
                    old=stage.get_attribute("data-angle")
                    for id in ("rotate-left","rotate-right","rotate-reset","zoom","mirror"):assert not page.locator("#"+id).is_enabled()
                    page.keyboard.press("]");assert stage.get_attribute("data-angle")==old
                for pt in xy[1:]:page.mouse.move(*pt)
                if cancel:art.dispatch_event("pointercancel",{"pointerId":1,"pointerType":"mouse","isPrimary":True})
                page.mouse.up()
            initial=native_layers();initial_hist=hist()
            assert not page.locator("#download").is_enabled()
            # Exercise each orientation, including 90 and 180°, on a
            # rectangular cel. Guides, pixels and undo remain untouched.
            scroll.focus()
            for k in range(1,25):
                page.keyboard.press("]")
                g=geometry();want=((k*15+180)%360)-180
                assert g["angle"]==want,(g,want)
                if want:
                    a,b=g["stage"],g["shell"]
                    assert all(b[i]<=a[i]+.1 for i in (0,1)) and all(a[i]<=b[i]+.1 for i in (2,3)),g
                assert native_layers()==initial and hist()==initial_hist and not page.locator("#download").is_enabled()
                angles.append(want)
            # At all quarter turns and with mirror, pick from the same
            # asymmetric native location. Use real mouse coordinate hit-testing.
            click("rotate-left");click("rotate-left");click("rotate-left")
            assert geometry()["angle"]==-45
            page.locator("#zoom").select_option("zNative")
            g=geometry();assert abs(g["cssWidth"]-g["nativeWidth"])<.01 and abs(g["cssHeight"]-g["nativeHeight"])<.01,g
            prior=anchor();page.locator("#zoom").select_option("z300");check_anchor(prior)
            screen([[13,11]])
            prior=anchor();click("rotate-right");check_anchor(prior)
            prior=anchor();click("rotate-left");check_anchor(prior)
            prior=anchor();click("mirror");check_anchor(prior)
            click("pick");page.mouse.click(*screen([[11.5,6.5]])[0]);assert page.locator("#color").input_value()=="#a56644"
            # Preserve the rotation/zoom when changing tools. Guide and
            # selection geometry remain native; try other native gates.
            page.locator("#zoom").select_option("")
            click("material");control("material-tolerance",0);page.mouse.click(*screen([[8.5,10.5]])[0]);assert selection().startswith("Material · #a56644")
            click("clear-selection");click("lasso");stroke([[5.2,8.1],[11.8,8.1],[11.8,14.7],[5.2,14.7]])
            assert selection().startswith("Lasso · ");click("clear-selection")
            click("marquee");stroke([[5.2,8.1],[11.8,14.7]],lock=True)
            sel=selection();assert sel=="Protected outside [5, 12) × [8, 15)",sel
            stroke([[7,9],[9,11]],cancel=True,lock=True);assert selection()==sel
            # Exact color replacement (not a screenshot or transformed
            # export) with original alpha and native clipping preserved.
            click("fill");control("color","#2878dc");control("tolerance",0)
            page.mouse.click(*screen([[8.5,10.5]])[0]);painted=pixels();assert painted!=initial[0]
            click("undo");assert pixels()==initial[0] and page.locator("#redo").is_enabled()
            layers=native_layers();before=hist();click("rotate-reset")
            assert geometry()["angle"]==0 and native_layers()==layers and hist()==before and selection()==sel and page.locator("#redo").is_enabled()
            click("rotate-right");click("rotate-right");click("redo");assert pixels()==painted
            # Real hand drag / cancel while rotated, with no raster history.
            page.locator("#zoom").select_option("z300")
            click("pan");xy=screen([[16,12]])[0];before_scroll=geometry()["scroll"]
            page.mouse.move(*xy);page.mouse.down();page.mouse.move(xy[0]-25,xy[1]-25,steps=3)
            assert geometry()["scroll"]!=before_scroll
            art.dispatch_event("pointercancel",{"pointerId":1,"pointerType":"mouse","isPrimary":True});page.mouse.up()
            assert geometry()["scroll"]==before_scroll and pixels()==painted
            page.locator("#zoom").select_option("")
            # Straight-stroke preview/cancel, then stabilizer overlay/cancel:
            # both are visual only when canceled and cannot rotate mid-stroke.
            click("brush");control("color","#ddaa44");control("size",2);control("lock-alpha",True);control("straight",True)
            stroke([[6.5,11.5],[11.5,11.5]],cancel=True,lock=True);assert pixels()==painted
            control("straight",False);control("stabilizer",3)
            stroke([[6.5,11.5],[11.5,11.5]],cancel=True,lock=True);assert pixels()==painted
            assert selection()==sel
            scroll.scroll_into_view_if_needed();page.screenshot(path=str(inspect/"rotated-editor.png"))
            def download(id,path):
                with page.expect_download(timeout=20000) as event:click(id)
                event.value.save_as(path)
            download("download",out);draft=inspect/"draft.png";download("draft",draft)
            page.locator("#reopen").set_input_files(draft)
            expect(page.locator("#status")).to_have_text(re.compile(r"^Reopened"),timeout=20000)
            assert pixels()==painted and geometry()["angle"]==30
            reopened=inspect/"reopened.png";download("download",reopened)
            with Image.open(reopened) as a,Image.open(out) as b:assert a.tobytes()==b.tobytes()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),"viewport overflow"
            assert not errors and not external,(errors,external)
            result={"browser":browser.version,"viewport":viewport,"angles":angles,"native_candidate_sha256":hashlib.sha256(out.read_bytes()).hexdigest(),"rotation_angle":geometry()["angle"],"native_size":[g["nativeWidth"],g["nativeHeight"]],"all_guides_and_old_art_unchanged":True,"cancel_and_undo_redo_preserved":True,"reopened_candidate_exact_rgba":True,"external_requests":0,"page_errors":0}
            (inspect/"result.json").write_text(json.dumps(result,indent=2));return result
        finally:browser.close()


def dump(path, doc):
    path.write_text(json.dumps(doc))


def embedded(path):
    return json.loads(re.search(r'<script type="application/json" id="painter-data">(.*?)</script>',
                                path.read_text(), re.S).group(1))


class ArtistPainterTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.source=self.root/"source";self.source.mkdir()
        self.project=self.source/"project.json";self.request=self.root/"request.json"
        self.handoff=self.root/"handoff";self.target=self.root/"painter"
        layers=[]
        for idx,n in enumerate(("eye", "brow")):
            for pose,x in (("a",4),("b",17)):
                im=Image.new("RGBA",(24,24));d=ImageDraw.Draw(im)
                d.rounded_rectangle((3,3,20,17),radius=2,fill="#a56644" if idx==0 else "#456683")
                d.rectangle((x,18,x+2,21),fill="#ffd7a4");im.putpixel((0,1),(209,33,142,1));im.putpixel((1,1),(105,83,22,13));im.putpixel((22,3),(88,123,14,0));im.save(self.source/f"{n}-{pose}.png")
            layers.append({"id":n,"cels":[{"t":0,"asset":f"{n}-a.png"},{"t":.6,"asset":f"{n}-b.png"}],
                           "transform":{"x":idx*26+10,"y":idx*12+5}})
        dump(self.source/"scene.json",{"version":1,"canvas":{"width":96,"height":80,"fps":10,"duration":1.2},"layers":layers})
        dump(self.project,{"version":1,"canvas":{"width":96,"height":80,"fps":10},"shots":[
             {"id":"first","scene":"scene.json","start":0,"end":7},
             {"id":"edit","scene":"scene.json","start":2,"end":9,"dissolve":2},
             {"id":"last","scene":"scene.json","start":3,"end":10,"dissolve":2}]})
        self.req={"version":1,"shot":"edit","start":7,"end":9,"layers":[
            {"layer":"eye","pins":[{"id":"anchor","point":[11,6]}]},
            {"layer":"brow","pins":[{"id":"anchor","point":[11,6]}]}]}
        dump(self.request,self.req)

    def prepare(self):
        return project_cels.prepare(self.project,self.request,self.handoff)

    def build(self):
        return artist_painter.build(self.project,self.request,self.handoff,self.target)

    def test_real_paint_png_guarded_project_revision(self):
        hand=self.prepare()
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        receipt=json.loads(subprocess.check_output([sys.executable,"-m","anime_engine.artist_painter",str(self.project),
                  str(self.request),str(self.handoff),"--out",str(self.target)]))
        self.assertEqual(receipt["handoff_sha256"],hand["sha256"])
        self.assertEqual(receipt["sha256"],_digest({k:v for k,v in receipt.items() if k!="sha256"}))
        self.assertEqual([x["candidate"] for x in receipt["tracks"]],["01.png","02.png"])
        drawings=self.root/"drawings";drawings.mkdir()
        for i,track in enumerate(receipt["tracks"],1):
            f=self.target/track["file"];data=embedded(f)
            self.assertEqual(data["entry"]["size"],[24,24])
            self.assertNotIn(str(self.root),f.read_text())
            native_handler(f,drawings/track["candidate"])
            with Image.open(drawings/track["candidate"]) as im:
                self.assertEqual(im.size,(24,24));self.assertEqual(im.getpixel((12,20)),(136,204,238,255))
                self.assertEqual(im.getpixel((0,0)),(0,0,0,0))
                self.assertEqual(im.getpixel((0,1)),(209,33,142,1))
                self.assertEqual(im.getpixel((1,1)),(105,83,22,13))
                self.assertEqual(im.getpixel((22,3)),(88,123,14,0))
            self.assertTrue(json.loads((drawings/(track["candidate"]+".json")).read_text())["source_overlay_pixels_excluded"])
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        self.assertFalse((self.root/"revision").exists())
        with self.assertRaises(ValueError):
            project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision","0"*64)
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_opacity_is_per_stroke_not_pointer_sample(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        self.prepare();self.build()
        out=self.root/"paint.png";native_handler(self.target/"01.html",out,"opacity")
        with Image.open(out) as im:
            self.assertIn(im.getpixel((12,20))[3],(127,128))
            self.assertEqual(im.getpixel((0,1)),(209,33,142,1))
            self.assertEqual(im.getpixel((22,3)),(88,123,14,0))

    def test_native_recolor_and_connected_fill_guarded_revision(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        for filename in ("eye-a.png","eye-b.png"):
            with Image.open(self.source/filename) as src: im=src.copy()
            # Separate same-color visible island, adjacent near-color ink,
            # and distinctly different interior swatch. Existing transparent
            # hidden RGB samples and low-alpha edge colors are retained.
            im.putpixel((1,15),(165,102,68,255));im.putpixel((9,7),(168,103,69,255))
            im.putpixel((13,9),(220,200,180,255));im.save(self.source/filename)
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"recolor")
        with Image.open(out) as candidate, Image.open(seed) as current:
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for point in ((1,15),(13,9),(0,1),(1,1),(22,3),(23,23)):
                self.assertEqual(candidate.getpixel(point),current.getpixel(point),point)
            self.assertNotEqual(candidate.getpixel((8,6)),current.getpixel((8,6)))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8]);self.assertFalse((self.root/"revision").exists())
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_native_marquee_clips_all_paint_tools_and_preserves_project(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"selection")
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertEqual(candidate.size,current.size)
            self.assertNotEqual(candidate.tobytes(),current.tobytes())
            for y in range(24):
                for x in range(24):
                    if not (7<=x<17 and 8<=y<15):
                        self.assertEqual(candidate.getpixel((x,y)),current.getpixel((x,y)),(x,y))
            self.assertEqual(candidate.getpixel((11,6)),current.getpixel((11,6)))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        self.assertFalse((self.root/"revision").exists())
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_native_lasso_clips_concave_and_all_tools_and_preserves_project(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"lasso")
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertNotEqual(candidate.tobytes(),current.tobytes())
            for y in range(24):
                for x in range(24):
                    if not (7<=x<17 and 8<=y<15 and (x<12 or y>=12)):
                        self.assertEqual(candidate.getpixel((x,y)),current.getpixel((x,y)),(x,y))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        self.assertFalse((self.root/"revision").exists())
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_soft_tip_max_coverage_guarded_project(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"soft")
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertNotEqual(candidate.tobytes(),current.tobytes())
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for y in range(24):
                for x in range(24):
                    if not (7<=x<17 and 8<=y<15 and (x<12 or y>=12)):
                        self.assertEqual(candidate.getpixel((x,y)),current.getpixel((x,y)),(x,y))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8]);self.assertFalse((self.root/"revision").exists())
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_tonal_glaze_exact_alpha_preservation_and_guarded_revision(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        for filename in ("eye-a.png","eye-b.png"):
            with Image.open(self.source/filename) as src: im=src.copy()
            # Distinct ink and highlight samples plus a moat-isolated
            # same-color island. The small region keeps connectivity exact.
            im.putpixel((9,9),(168,103,69,255))
            im.putpixel((12,10),(0,0,0,255));im.putpixel((14,10),(255,255,255,255))
            for x,y in ((10,13),(12,13),(11,12),(11,14)): im.putpixel((x,y),(20,20,20,255))
            im.save(self.source/filename)
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"glaze")
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertNotEqual(candidate.tobytes(),current.tobytes())
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for y in range(24):
                for x in range(24):
                    if not (7<=x<17 and 8<=y<15) or current.getpixel((x,y))[3]==0:
                        self.assertEqual(candidate.getpixel((x,y)),current.getpixel((x,y)),(x,y))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8]);self.assertFalse((self.root/"revision").exists())
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_ink_reserve_soft_value_gate_and_guarded_revision(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        for filename in ("eye-a.png","eye-b.png"):
            with Image.open(self.source/filename) as src: im=src.copy()
            for x,rgba in ((8,(80,20,30,255)),(9,(96,40,20,255)),(10,(112,60,45,255)),(11,(35,40,45,255))):
                im.putpixel((x,10),rgba)
            im.save(self.source/filename)
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"ink-reserve")
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertNotEqual(candidate.tobytes(),current.tobytes())
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for y in range(24):
                for x in range(24):
                    a=current.getpixel((x,y))
                    if not (7<=x<17 and 8<=y<15) or a[3]==0 or max(a[:3])<=80:
                        self.assertEqual(candidate.getpixel((x,y)),a,(x,y))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8]);self.assertFalse((self.root/"revision").exists())
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_material_selection_intersects_lasso_and_guarded_revision(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        for filename in ("eye-a.png","eye-b.png"):
            with Image.open(self.source/filename) as src: im=src.copy()
            im.putpixel((8,8),(168,105,71,255))
            for y in range(6,12):im.putpixel((11,y),(40,50,60,255))
            im.save(self.source/filename)
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"material")
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertNotEqual(candidate.tobytes(),current.tobytes())
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for y in range(24):
                for x in range(24):
                    a=current.getpixel((x,y));inside=(5<=x<19 and 6<=y<12) or (14<=x<19 and 12<=y<15)
                    if not inside or a[3]==0 or max(abs(v-k) for v,k in zip(a[:3],[165,102,68]))>4:
                        self.assertEqual(candidate.getpixel((x,y)),a,(x,y))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8]);self.assertFalse((self.root/"revision").exists())
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_material_selection_in_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        recipe=[{"kind":"lasso","points":[[5,6],[19,6],[19,15],[5,15],[5,6]]},
                {"kind":"material","point":[7.5,8.5],"tolerance":0},
                {"kind":"paint","color":"#4488cc","size":10,"lockAlpha":True,
                  "points":[[5.5,10.5],[18.5,10.5]]},{"kind":"undo"},{"kind":"redo"}]
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        result=chromium_recipe(self.target/"01.html",out,recipe,binary,inspect=self.root/"inspect")
        self.assertTrue(result["reopened_candidate_exact_rgba"])
        self.assertIn("#a56644 ±0",result["material_selections"][0])
        # Same file-based controls at a narrow viewport, with real browser
        # scrolling and mouse coordinates (not real touchscreen/stylus).
        mobile=self.root/"mobile.png"
        mobile_result=chromium_recipe(self.target/"01.html",mobile,recipe,binary,
            viewport=(390,844),inspect=self.root/"mobile-inspect")
        self.assertTrue(mobile_result["reopened_candidate_exact_rgba"])
        self.assertEqual(mobile_result["external_requests"],0)
        with Image.open(mobile) as candidate,Image.open(seed) as current:
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for y in range(24):
                for x in range(24):
                    a=current.getpixel((x,y))
                    if not (5<=x<19 and 6<=y<15) or a[:3]!=(165,102,68) or a[3]==0:
                        self.assertEqual(candidate.getpixel((x,y)),a,(x,y))
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertNotEqual(candidate.tobytes(),current.tobytes())
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for y in range(24):
                for x in range(24):
                    a=current.getpixel((x,y))
                    if not (5<=x<19 and 6<=y<15) or a[:3]!=(165,102,68) or a[3]==0:
                        self.assertEqual(candidate.getpixel((x,y)),a,(x,y))
            self.assertEqual(candidate.getpixel((8,10)),(68,136,204,255))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})

    def feather_fixture(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        for filename in ("eye-a.png","eye-b.png"):
            with Image.open(self.source/filename) as src: im=src.copy()
            for x in range(7,12): im.putpixel((x,8),(165+(x-7)*8,102,68,255))
            im.save(self.source/filename)
        self.prepare();self.build()
        data=embedded(self.target/"01.html");seed=self.source/data["entry"]["roles"]["current"]
        return seed

    def check_feather(self,seed,out):
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            for y in range(24):
                for x in range(24):
                    src=current.getpixel((x,y))
                    if not (5<=x<19 and 6<=y<15) or src[3]==0 or max(abs(v-k) for v,k in zip(src[:3],[165,102,68]))>=32:
                        self.assertEqual(candidate.getpixel((x,y)),src,(x,y))
            for x in range(7,12):
                src=current.getpixel((x,8));distance=(x-7)*8
                f=max(0,min(1,(32-distance)/24));weight=int(255*f*f*(3-2*f)+.5)/255
                want=tuple(int(v+(k-v)*weight+.5) for v,k in zip(src[:3],[40,120,220]))+(255,)
                self.assertEqual(candidate.getpixel((x,8)),want,x)

    def test_feather_material_all_paint_modes(self):
        seed=self.feather_fixture()
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"material-feather")
        self.check_feather(seed,out)
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])

    def test_feather_material_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        seed=self.feather_fixture()
        recipe=[{"kind":"select","points":[[5.5,6.5],[18.5,14.5]]},
          {"kind":"material","point":[7.5,8.5],"tolerance":32,"feather":24},
          {"kind":"material","point":[7.5,8.5],"tolerance":64,"feather":0},
          {"kind":"paint","color":"#2878dc","size":16,"lockAlpha":True,"points":[[5.5,10.5],[18.5,10.5],[5.5,10.5]]},
          {"kind":"undo"},{"kind":"redo"}]
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"{width}.png";result=chromium_recipe(self.target/"01.html",out,recipe,binary,viewport=(width,height),inspect=self.root/f"{width}-inspect")
            self.assertIn("feather 24",result["material_selections"][0])
            self.assertIn("partial",result["material_selections"][1])
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            self.check_feather(seed,out)

    def stabilizer_fixture(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        self.prepare();self.build()
        data=embedded(self.target/"01.html")
        return self.source/data["entry"]["roles"]["current"]

    def check_stabilizer(self,seed,out):
        with Image.open(out) as candidate,Image.open(seed) as current:
            self.assertEqual(candidate.getchannel("A").tobytes(),current.getchannel("A").tobytes())
            self.assertEqual(candidate.getpixel((10,10)),(40,120,220,255))
            for y in range(24):
                for x in range(24):
                    if y<9 or y>11 or x<3 or x>17:
                        self.assertEqual(candidate.getpixel((x,y)),current.getpixel((x,y)),(x,y))

    def test_native_stabilizer_geometry_pressure_and_guarded_revision(self):
        seed=self.stabilizer_fixture();old={p.name:p.read_bytes() for p in self.source.iterdir()}
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"stabilizer")
        self.check_stabilizer(seed,out)
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_stabilizer_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        seed=self.stabilizer_fixture()
        recipe=[{"kind":"paint","color":"#2878dc","size":2,"lockAlpha":True,"stabilizer":4,
                 "points":[[4.5,10.5],[5.5,12.5],[6.5,8.5],[12.5,10.5],[20.5,10.5]]},
                {"kind":"undo"},{"kind":"redo"}]
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"{width}.png";result=chromium_recipe(self.target/"01.html",out,recipe,binary,viewport=(width,height),inspect=self.root/f"{width}-inspect")
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            centers=result["stabilized_brush_centers"][0]
            self.assertEqual(len(centers),5)
            self.assertEqual(centers[0],centers[1])
            self.assertEqual(centers[0],centers[2])
            for actual,want in zip(centers[3:],([8.5,10.5],[16.5,10.5])):
                self.assertTrue(all(abs(a-b)<.15 for a,b in zip(actual,want)),centers)
            self.check_stabilizer(seed,out)

    def test_native_straight_stroke_contact_guarded_revision(self):
        seed=self.stabilizer_fixture();old={p.name:p.read_bytes() for p in self.source.iterdir()}
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"straight")
        with Image.open(seed) as a,Image.open(out) as b:
            self.assertEqual(a.getchannel("A").tobytes(),b.getchannel("A").tobytes())
            self.assertEqual(b.getpixel((10,10)),(40,120,220,255))
            for y in range(24):
                for x in range(24):
                    if not(7<=x<17 and 9<=y<=11):self.assertEqual(a.getpixel((x,y)),b.getpixel((x,y)))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})

    def test_straight_stroke_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        seed=self.stabilizer_fixture()
        line={"kind":"paint","color":"#2878dc","size":2,"lockAlpha":True,"straight":True,
              "points":[[4.5,10.5],[10.5,4.5],[12.5,18.5],[20.5,10.5]]}
        recipe=[{"kind":"select","points":[[7.2,8.1],[16.8,14.7]]},
                dict(line,cancel=True),line,{"kind":"undo"},dict(line,cancel=True),{"kind":"redo"}]
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"{width}.png";result=chromium_recipe(self.target/"01.html",out,recipe,binary,viewport=(width,height),inspect=self.root/f"{width}-inspect")
            self.assertEqual([r["cancel"] for r in result["straight_strokes"]],[True,False,True])
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            with Image.open(seed) as a,Image.open(out) as b:
                self.assertEqual(a.getchannel("A").tobytes(),b.getchannel("A").tobytes())
                self.assertEqual(b.getpixel((10,10)),(40,120,220,255))
                for y in range(24):
                    for x in range(24):
                        if not(7<=x<17 and 9<=y<=11):self.assertEqual(a.getpixel((x,y)),b.getpixel((x,y)))

    def test_native_hand_navigation_preserves_selection_history_and_revision(self):
        seed=self.stabilizer_fixture();old={p.name:p.read_bytes() for p in self.source.iterdir()}
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"navigation")
        with Image.open(seed) as before,Image.open(out) as after:
            self.assertEqual(after.getpixel((10,10)),(40,120,220,255))
            for y in range(24):
                for x in range(24):
                    if not(7<=x<17 and 8<=y<15):self.assertEqual(after.getpixel((x,y)),before.getpixel((x,y)))
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})

    def test_hand_and_native_zoom_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        seed=self.stabilizer_fixture()
        recipe=[{"kind":"select","points":[[7.2,8.1],[16.8,14.7]]},
                {"kind":"zoom","value":"z300"},{"kind":"hand","delta":[-30,-30]},
                {"kind":"hand","delta":[20,20],"cancel":True},{"kind":"zoom","value":"zNative"},
                {"kind":"zoom","value":""},
                {"kind":"paint","color":"#2878dc","size":3,"lockAlpha":True,"points":[[9.5,10.5],[13.5,10.5]]},
                {"kind":"undo"},{"kind":"zoom","value":"z200"},{"kind":"hand","delta":[-20,-20]},
                {"kind":"redo"}]
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"{width}.png";result=chromium_recipe(self.target/"01.html",out,recipe,binary,viewport=(width,height),inspect=self.root/f"{width}-inspect")
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            self.assertEqual(len(result["navigation"]),7)
            with Image.open(seed) as a,Image.open(out) as b:
                self.assertEqual(b.getpixel((10,10)),(40,120,220,255))
                self.assertEqual(a.getchannel("A").tobytes(),b.getchannel("A").tobytes())
                for y in range(24):
                    for x in range(24):
                        if not(7<=x<17 and 8<=y<15):self.assertEqual(a.getpixel((x,y)),b.getpixel((x,y)))

    def check_mirror_candidate(self,seed,out):
        with Image.open(seed) as a,Image.open(out) as b:
            self.assertEqual(a.getchannel("A").tobytes(),b.getchannel("A").tobytes())
            self.assertEqual(b.getpixel((8,10)),(40,120,220,255))
            self.assertEqual(b.getpixel((15,10)),a.getpixel((15,10)))
            for y in range(24):
                for x in range(24):
                    if not(5<=x<12 and 9<=y<=11):self.assertEqual(a.getpixel((x,y)),b.getpixel((x,y)),(x,y))

    def test_native_mirror_mapping_guarded_project_revision(self):
        seed=self.stabilizer_fixture()
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        drawings=self.root/"drawings";drawings.mkdir();out=drawings/"01.png"
        native_handler(self.target/"01.html",out,"mirror")
        self.check_mirror_candidate(seed,out)
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"review",self.root/"revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_mirror_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        seed=self.stabilizer_fixture()
        line={"kind":"paint","color":"#2878dc","size":2,"lockAlpha":True,"straight":True,
              "points":[[4.5,10.5],[16.5,10.5]]}
        recipe=[{"kind":"zoom","value":"z300"},{"kind":"hand","delta":[-30,-30]},
                {"kind":"mirror","guides":True},{"kind":"zoom","value":"zNative"},{"kind":"zoom","value":""},
                {"kind":"pick","point":[11.5,6.5],"color":"#a56644"},
                {"kind":"select","points":[[5.2,8.1],[11.8,14.7]]},
                dict(line,straight=False,stabilizer=2),{"kind":"undo"},
                dict(line,cancel=True),line,{"kind":"undo"},{"kind":"mirror"},
                {"kind":"mirror"},{"kind":"redo"}]
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"{width}.png";result=chromium_recipe(self.target/"01.html",out,recipe,binary,viewport=(width,height),inspect=self.root/f"{width}-inspect")
            self.assertEqual([r["after"]["mirrored"] for r in result["mirror_views"]],[True,False,True])
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            self.assertEqual(result["geometric_selections"],["Protected outside [5, 12) × [8, 15)"])
            self.check_mirror_candidate(seed,out)
        # Independent actual native export from mirrored mouse workflow,
        # not the simulated raster alone, must clear guarded revision.
        drawings=self.root/"browser-drawings";drawings.mkdir()
        shutil.copyfile(self.root/"850.png",drawings/"01.png")
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"browser-review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"browser-review",self.root/"browser-revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"browser-revision")["valid"])

    def test_rotation_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        # Rectangular asymmetric source with original hidden/edge RGB retained.
        for path in self.source.glob("*.png"):
            with Image.open(path) as im:
                expanded=Image.new("RGBA",(32,24));expanded.paste(im,(0,0));expanded.save(path)
        seed=self.stabilizer_fixture();old={p.name:p.read_bytes() for p in self.source.iterdir()}
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"rotation-{width}.png"
            result=chromium_rotation(self.target/"01.html",out,binary,viewport=(width,height),inspect=self.root/f"rotation-{width}-inspect")
            self.assertEqual(len(result["angles"]),24)
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            with Image.open(seed) as a,Image.open(out) as b:
                self.assertEqual(b.size,(32,24));self.assertEqual(a.getchannel("A").tobytes(),b.getchannel("A").tobytes())
                self.assertEqual(b.getpixel((8,10)),(40,120,220,255))
                for y in range(24):
                    for x in range(32):
                        original=a.getpixel((x,y))
                        expected=(40,120,220,255) if 5<=x<12 and 8<=y<15 and original==(165,102,68,255) else original
                        self.assertEqual(expected,b.getpixel((x,y)),(x,y))
        # Both actual browser layouts must bake the same native RGBA. Guarded
        # project revision sees only the intended two timeline exposures.
        with Image.open(self.root/"rotation-850.png") as a,Image.open(self.root/"rotation-390.png") as b:
            self.assertEqual(a.tobytes(),b.tobytes())
        drawings=self.root/"rotation-drawings";drawings.mkdir();shutil.copyfile(self.root/"rotation-850.png",drawings/"01.png")
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"rotation-review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"rotation-review",self.root/"rotation-revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"rotation-revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"rotation-revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_native_translation_overlap_duplicate_and_redo(self):
        seed=self.stabilizer_fixture();out=self.root/"translated-native.png"
        native_handler(self.target/"01.html",out,"translate")
        with Image.open(out) as a,Image.open(seed) as b:
            for y in range(24):
                for x in range(24):
                    expected=b.getpixel((x,y))
                    if y==1 and x==0:expected=(0,0,0,0)
                    if y==1 and x in (1,2,5,6):expected=b.getpixel((x-(1 if x<=2 else 5),1))
                    self.assertEqual(expected,a.getpixel((x,y)),(x,y))

    def test_selection_translation_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        for path in self.source.glob("*.png"):
            with Image.open(path) as image:
                expanded=Image.new("RGBA",(32,24));expanded.paste(image,(0,0));expanded.save(path)
        seed=self.stabilizer_fixture();old={p.name:p.read_bytes() for p in self.source.iterdir()}
        recipe=[
            {"kind":"select","points":[[.1,.1],[1.8,1.8]]},
            {"kind":"shift","dx":5,"dy":0,"cancel":True},
            {"kind":"shift","dx":-1,"dy":0,"error":"clip visible"},
            {"kind":"shift","dx":11,"dy":5,"error":"overlaps existing"},
            {"kind":"shift","dx":5,"dy":0,"history":True},
            {"kind":"mirror"},
            {"kind":"lasso","points":[[4.2,.2],[7.8,.2],[7.8,2.8],[4.2,2.8],[4.2,.2]]},
            {"kind":"shift","dx":3,"dy":0,"duplicate":True,"history":True},
            {"kind":"select","points":[[10.2,5.2],[12.8,7.8]]},
            {"kind":"shift","dx":16,"dy":0,"error":"damage registration"},
        ]
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"translated-{width}.png"
            result=chromium_recipe(self.target/"01.html",out,recipe,binary,viewport=(width,height),inspect=self.root/f"shift-{width}-inspect")
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            with Image.open(seed) as a,Image.open(out) as b:
                self.assertEqual(b.size,(32,24))
                for y in range(24):
                    for x in range(32):
                        expected=a.getpixel((x,y))
                        if y==1 and x in (0,1):expected=(0,0,0,0)
                        if y==1 and x in (5,6,8,9):expected=a.getpixel((x-(5 if x<8 else 8),1))
                        self.assertEqual(expected,b.getpixel((x,y)),(x,y))
        drawings=self.root/"shift-drawings";drawings.mkdir()
        shutil.copyfile(self.root/"translated-850.png",drawings/"01.png")
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"shift-review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"shift-review",self.root/"shift-revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"shift-revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})

    def reflection_fixture(self):
        for path in self.source.glob("*.png"):
            with Image.open(path) as image:
                expanded=Image.new("RGBA",(32,24));expanded.paste(image,(0,0))
                expanded.putpixel((25,1),(201,58,29,255));expanded.putpixel((30,1),(33,231,61,255))
                expanded.putpixel((25,9),(58,155,230,255));expanded.putpixel((26,10),(142,17,210,13))
                expanded.putpixel((30,9),(31,74,220,0));expanded.putpixel((31,23),(56,77,122,0))
                expanded.save(path)
        return self.stabilizer_fixture()

    def check_reflection(self,seed,out):
        mapping={(3,2):(0,1),(2,2):(1,1),(30,9):(25,9),(29,10):(26,10)}
        cleared={(0,1),(1,1),(25,9),(26,10)}
        with Image.open(seed) as a,Image.open(out) as b:
            self.assertEqual(b.size,(32,24))
            for y in range(24):
                for x in range(32):
                    expected=a.getpixel((x,y))
                    if (x,y) in cleared:expected=(0,0,0,0)
                    if (x,y) in mapping:expected=a.getpixel(mapping[(x,y)])
                    self.assertEqual(expected,b.getpixel((x,y)),(x,y))

    def test_native_selection_reflection_guards_and_history(self):
        seed=self.reflection_fixture();out=self.root/"reflection-native.png"
        native_handler(self.target/"01.html",out,"reflect")
        self.check_reflection(seed,out)

    def test_selection_reflection_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        seed=self.reflection_fixture();old={p.name:p.read_bytes() for p in self.source.iterdir()}
        recipe=[
            {"kind":"select","points":[[.1,.1],[3.8,2.8]]},
            {"kind":"shift","flip":"flip-x","cancel":True},
            {"kind":"shift","flip":"flip-x","history":True},
            {"kind":"mirror"},
            {"kind":"select","points":[[2.1,.1],[3.8,3.8]]},
            {"kind":"shift","flip":"flip-y","history":True},
            {"kind":"lasso","points":[[24.1,.1],[31.8,6.8],[24.1,6.8],[24.1,.1]]},
            {"kind":"shift","flip":"flip-x","error":"overlaps existing"},
            {"kind":"select","points":[[10.1,5.1],[24.8,7.8]]},
            {"kind":"shift","flip":"flip-x","error":"damage registration"},
            {"kind":"select","points":[[25.1,1.1],[25.8,1.8]]},
            {"kind":"shift","flip":"flip-x","error":"unchanged"},
            {"kind":"lasso","points":[[24.1,8.1],[31.8,8.1],[24.1,14.8],[24.1,8.1]]},
            {"kind":"shift","flip":"flip-x","history":True},
        ]
        for width,height in ((850,1100),(390,844)):
            out=self.root/f"reflected-{width}.png"
            result=chromium_recipe(self.target/"01.html",out,recipe,binary,viewport=(width,height),inspect=self.root/f"reflection-{width}-inspect")
            self.assertTrue(result["reopened_candidate_exact_rgba"])
            self.check_reflection(seed,out)
        drawings=self.root/"reflection-drawings";drawings.mkdir()
        shutil.copyfile(self.root/"reflected-850.png",drawings/"01.png")
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"reflection-review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"reflection-review",self.root/"reflection-revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"reflection-revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"reflection-revision/project.json")
        for frame in range(before.frames):
            self.assertEqual(before.frame(frame).tobytes()!=after.frame(frame).tobytes(),frame in [7,8])

    def test_palette_actual_chromium_optional(self):
        binary=os.environ.get("ANIMEI_CHROMIUM_TEST_BINARY")
        if not binary or not Path(binary).is_file():
            self.skipTest("set ANIMEI_CHROMIUM_TEST_BINARY to a local test Chromium executable")
        try:
            from playwright.sync_api import sync_playwright, expect
        except ImportError as exc:
            raise unittest.SkipTest("optional Python Playwright unavailable") from exc
        self.prepare();self.build()
        old={p.name:p.read_bytes() for p in self.source.iterdir()}
        candidates=[];other_candidates=[]
        proof_dir=os.environ.get("ANIMEI_PALETTE_PROOF_DIR")
        if proof_dir:
            proof_dir=Path(proof_dir);proof_dir.mkdir(parents=True,exist_ok=False)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=binary,headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                for width,height in ((850,1100),(390,844)):
                    context=browser.new_context(accept_downloads=True,viewport={"width":width,"height":height})
                    errors=[];external=[]
                    def route_request(route):
                        if route.request.url.startswith(("file:","data:","blob:")):route.continue_()
                        else:external.append(route.request.url);route.abort()
                    context.route("**/*",route_request)
                    page=context.new_page();page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto((self.target/"01.html").as_uri())
                    expect(page.locator("#status")).to_have_text(re.compile(r"^Ready\."),timeout=20000)
                    loc=lambda id:page.locator("#"+id)
                    def raster():return loc("art").evaluate("(c)=>c.toDataURL()")
                    def stable():
                        return (raster(),loc("history").inner_text(),loc("selection-status").inner_text(),
                                tuple(loc(x).is_enabled() for x in ("undo","redo","download")))
                    def ink(color):loc("color").fill(color)
                    def point(x,y):
                        art=loc("art");art.scroll_into_view_if_needed()
                        box=art.bounding_box()
                        return box["x"]+box["width"]*x/24,box["y"]+box["height"]*y/24
                    def payload(doc):return {"name":"palette.json","mimeType":"application/json","buffer":json.dumps(doc).encode("utf-8")}
                    initial=stable()
                    loc("pick").click();page.mouse.click(*point(12.5,10.5))
                    self.assertEqual(loc("color").input_value(),"#a56644")
                    loc("palette-capture").click()
                    self.assertEqual(loc("palette-0").inner_text(),"#a56644")
                    ink("#88ccee");loc("palette-capture").click();loc("palette-0").click()
                    self.assertEqual(loc("color").input_value(),"#a56644")
                    self.assertEqual(loc("palette-0").get_attribute("aria-pressed"),"true")
                    self.assertEqual(loc("palette-1").get_attribute("aria-pressed"),"false")
                    self.assertEqual(loc("palette-1").evaluate("e=>getComputedStyle(e).backgroundColor"),"rgb(136, 204, 238)")
                    self.assertEqual(initial,stable(),"swatches are not artwork or history")
                    # Real marquee preserves selection when palette changes.
                    loc("marquee").click();a=point(6.5,18.5);b=point(18.5,23.5)
                    page.mouse.move(*a);page.mouse.down();page.mouse.move(*b);page.mouse.up()
                    selected=stable();self.assertIn("Protected outside",selected[2])
                    loc("palette-1").click()
                    # Import merges RGB values atomically; invalid or oversized files retain existing colors.
                    accepted={"format":"animei-palette-v1","colors":["#A56644","#ff0000"]}
                    loc("palette-load").set_input_files(payload(accepted))
                    expect(loc("palette-status")).to_have_text(re.compile(r"Imported 1 new"))
                    self.assertEqual(loc("palette-count").inner_text(),"3 / 12 swatches")
                    self.assertEqual(loc("color").input_value(),"#88ccee")
                    for bad,pattern in (
                        ({"format":"wrong","colors":[]},r"Expected Animei palette"),
                        ({"format":"animei-palette-v1","colors":["#abcdef","#ABCDEF"]},r"duplicate"),
                        ({"format":"animei-palette-v1","colors":[f"#{i:06x}" for i in range(12)]},r"exceed"),
                        ({"format":"animei-palette-v1","colors":["url(https://example.invalid)"]},r"six-digit"),
                    ):
                        loc("palette-load").set_input_files(payload(bad))
                        expect(loc("palette-status")).to_have_text(re.compile(pattern))
                        self.assertEqual(loc("palette-count").inner_text(),"3 / 12 swatches")
                        self.assertEqual(selected,stable())
                    loc("palette-load").set_input_files({"name":"oversized.json","mimeType":"application/json","buffer":b"x"*2049})
                    expect(loc("palette-status")).to_have_text(re.compile(r"2 KiB"))
                    self.assertEqual(selected,stable())
                    with page.expect_download() as event:loc("palette-save").click()
                    export=self.root/f"palette-{width}.json";event.value.save_as(export)
                    self.assertEqual(event.value.suggested_filename,"animei-palette.json")
                    self.assertEqual(json.loads(export.read_text()),{"format":"animei-palette-v1","colors":["#a56644","#88ccee","#ff0000"]})
                    # Use actual exported bytes on a different prepared cel; importing never selects ink or paints.
                    other=context.new_page();other.on("pageerror",lambda e:errors.append(str(e)))
                    other.goto((self.target/"02.html").as_uri())
                    expect(other.locator("#status")).to_have_text(re.compile(r"^Ready\."),timeout=20000)
                    before_other=other.locator("#art").evaluate("(c)=>c.toDataURL()")
                    other.locator("#palette-load").set_input_files(export)
                    expect(other.locator("#palette-status")).to_have_text(re.compile(r"Imported 3 new"))
                    self.assertEqual(other.locator("#color").input_value(),"#263847")
                    other.locator("#palette-1").click()
                    self.assertEqual(other.locator("#color").input_value(),"#88ccee")
                    self.assertEqual(before_other,other.locator("#art").evaluate("(c)=>c.toDataURL()"))
                    self.assertFalse(other.locator("#download").is_enabled())
                    # Both registered tracks require distinct actual candidate
                    # files for the guarded revision. Paint the imported ink
                    # onto the second cel only after proving import inert.
                    other.locator("#size").evaluate("(e)=>{e.value='3';e.dispatchEvent(new Event('input',{bubbles:true}))}")
                    other_art=other.locator("#art");other_art.scroll_into_view_if_needed();box=other_art.bounding_box()
                    other.mouse.move(box["x"]+box["width"]*8.5/24,box["y"]+box["height"]*20.5/24)
                    other.mouse.down()
                    other.mouse.move(box["x"]+box["width"]*14.5/24,box["y"]+box["height"]*20.5/24)
                    other.mouse.up()
                    self.assertEqual(other_art.evaluate("c=>Array.from(c.getContext('2d').getImageData(12,20,1,1).data)"),[136,204,238,255])
                    with other.expect_download() as event:other.locator("#download").click()
                    other_target=self.root/f"palette-other-candidate-{width}.png";event.value.save_as(other_target)
                    with Image.open(other_target) as image:
                        self.assertEqual(image.getpixel((12,20)),(136,204,238,255))
                        self.assertEqual(image.getpixel((0,1)),(209,33,142,1))
                        self.assertEqual(image.getpixel((22,3)),(88,123,14,0))
                        other_candidates.append(image.tobytes())
                    if proof_dir:
                        other.screenshot(path=str(proof_dir/f"palette-imported-{width}.png"),full_page=True)
                    other.close();page.bring_to_front()
                    # Deliberate brush stroke uses selected swatch, remains bounded by marquee.
                    loc("brush").click()
                    loc("size").evaluate("(e)=>{e.value='3';e.dispatchEvent(new Event('input',{bubbles:true}))}")
                    a=point(8.5,20.5);b=point(14.5,20.5)
                    page.mouse.move(*a);page.mouse.down()
                    self.assertFalse(loc("palette-1").is_enabled());self.assertFalse(loc("palette-load").is_enabled())
                    page.mouse.move(*b);page.mouse.up()
                    drawn=raster()
                    self.assertNotEqual(initial[0],drawn)
                    self.assertEqual(loc("art").evaluate("c=>Array.from(c.getContext('2d').getImageData(12,20,1,1).data)"),[136,204,238,255])
                    loc("undo").click();self.assertEqual(initial[0],raster())
                    before_remove=stable();loc("palette-remove").click()
                    self.assertEqual(before_remove,stable(),"palette removal discarded artwork redo")
                    self.assertEqual(loc("color").input_value(),"#88ccee")
                    self.assertEqual(loc("palette-count").inner_text(),"2 / 12 swatches")
                    loc("redo").click();self.assertEqual(drawn,raster())
                    with page.expect_download() as event:loc("download").click()
                    target=self.root/f"palette-candidate-{width}.png";event.value.save_as(target)
                    with Image.open(target) as image:
                        self.assertEqual(image.getpixel((12,20)),(136,204,238,255))
                        self.assertEqual(image.getpixel((0,1)),(209,33,142,1))
                        self.assertEqual(image.getpixel((22,3)),(88,123,14,0))
                        candidates.append(image.tobytes())
                    with page.expect_download() as event:loc("draft").click()
                    draft=self.root/f"palette-draft-{width}.png";event.value.save_as(draft)
                    loc("reopen").set_input_files(draft)
                    expect(loc("status")).to_have_text(re.compile(r"^Reopened"),timeout=20000)
                    self.assertEqual(drawn,raster())
                    self.assertEqual(loc("palette-count").inner_text(),"2 / 12 swatches")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    self.assertEqual(errors,[]);self.assertEqual(external,[])
                    if proof_dir:
                        page.screenshot(path=str(proof_dir/f"palette-reopened-{width}.png"),full_page=True)
                        for path in (export,target,other_target,draft):shutil.copyfile(path,proof_dir/path.name)
                        (proof_dir/f"palette-proof-{width}.json").write_text(json.dumps({
                            "viewport":[width,height],"browser":browser.version,"palette_format":"animei-palette-v1",
                            "candidate_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
                            "candidate_rgba_sha256":hashlib.sha256(candidates[-1]).hexdigest(),
                            "other_candidate_sha256":hashlib.sha256(other_target.read_bytes()).hexdigest(),
                            "other_candidate_rgba_sha256":hashlib.sha256(other_candidates[-1]).hexdigest(),
                            "palette_sha256":hashlib.sha256(export.read_bytes()).hexdigest(),
                            "draft_reopened_exact_display":True,"external_requests":0,"page_errors":0},indent=2))
                    context.close()
            finally:browser.close()
        self.assertEqual(candidates[0],candidates[1],"desktop/narrow native RGBA differs")
        self.assertEqual(other_candidates[0],other_candidates[1],"desktop/narrow second cel native RGBA differs")
        drawings=self.root/"palette-drawings";drawings.mkdir()
        shutil.copyfile(self.root/"palette-candidate-850.png",drawings/"01.png")
        shutil.copyfile(self.root/"palette-other-candidate-850.png",drawings/"02.png")
        plan=project_cels.plan(self.project,self.request,self.handoff,drawings,self.root/"palette-review")
        self.assertEqual(plan["changed_project_frames"],[7,8])
        project_cels.apply(self.project,self.request,self.handoff,drawings,self.root/"palette-review",self.root/"palette-revision",plan["sha256"])
        self.assertTrue(shot_replace.verify(self.root/"palette-revision")["valid"])
        self.assertEqual(old,{p.name:p.read_bytes() for p in self.source.iterdir()})
        before,after=Project(self.project),Project(self.root/"palette-revision/project.json")
        changed=[frame for frame in range(before.frames) if before.frame(frame).tobytes()!=after.frame(frame).tobytes()]
        self.assertEqual(changed,[7,8])
        if proof_dir:
            (proof_dir/"guarded-revision-proof.json").write_text(json.dumps({
                "actual_changed_frames":changed,"guarded_plan_sha256":plan["sha256"],
                "source_sha256":{name:hashlib.sha256(data).hexdigest() for name,data in old.items()},
                "source_unchanged":True,"revision_valid":True},indent=2))

    def test_single_mode_and_reference_native_size(self):
        self.req["layers"]=self.req["layers"][:1];dump(self.request,self.req)
        self.prepare();r=self.build()
        data=embedded(self.target/"01.html")
        self.assertEqual(len(r["tracks"]),1);self.assertEqual(data["entry"]["layer"],"eye")
        import io
        for role, name in data["entry"]["roles"].items():
            b=base64.b64decode(data["refs"][name].split(",",1)[1])
            with Image.open(io.BytesIO(b)) as a,Image.open(self.source/name) as b:
                self.assertEqual(a.tobytes(),b.tobytes(),role)

    def test_stale_and_tampered_inputs_no_partial_output(self):
        self.prepare()
        old=self.project.read_bytes();self.project.write_bytes(old+b"\n")
        with self.assertRaises(ValueError):self.build()
        self.assertFalse(self.target.exists());self.project.write_bytes(old)
        guide=self.handoff/"cel/01/onion-skin.ora";guide.write_bytes(guide.read_bytes()+b"bad")
        with self.assertRaises(ValueError):self.build()
        self.assertFalse(self.target.exists())

    def test_page_byte_budget_and_exclusive_output(self):
        self.prepare()
        with patch.object(artist_painter,"MAX_PAGE",30):
            with self.assertRaises(ValueError):self.build()
        self.assertFalse(self.target.exists())
        self.build()
        with self.assertRaises(ValueError):self.build()

    def test_hostile_inert_content_csp_source_only_export(self):
        hostile='</script><script>alert(1)</script><img src="https://example.invalid"> &'
        out=page({"source":hostile})
        data=re.search(r'<script type="application/json" id="painter-data">(.*?)</script>',out,re.S).group(1)
        self.assertEqual(json.loads(data)["source"],hostile);self.assertNotIn("</script>",data)
        import html
        csp=html.unescape(re.search(r'Content-Security-Policy" content="([^"]+)"',out).group(1))
        for n,s in (("script",SCRIPT),("style",CSS)):
            h=base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()
            self.assertIn(f"{n}-src 'sha256-{h}'",csp)
        self.assertIn("connect-src 'none'",csp)
        self.assertNotRegex(SCRIPT,r"\b(fetch|WebSocket|XMLHttpRequest|eval|Function)\s*\(")
        self.assertNotIn("innerHTML",SCRIPT)
        self.assertIn("restoreExact(display)",SCRIPT)
        self.assertIn("nativePNG(rgba)",SCRIPT)
        self.assertNotIn("onion.toBlob",SCRIPT)


if __name__=="__main__":unittest.main()
