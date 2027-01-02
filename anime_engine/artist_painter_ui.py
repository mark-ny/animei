"""Fixed, offline registered-cel paint UI; source artwork is inert JSON."""
from __future__ import annotations

import base64
import hashlib
import html
import json

CSS = r"""
:root{color-scheme:dark;--bg:#111923;--panel:#192735;--line:#405665;--fg:#f1f5f6;--muted:#b6c9d1;--mint:#b1e6cc;--amber:#ffd58e}*{box-sizing:border-box}body{background:var(--bg);color:var(--fg);margin:0;font:15px/1.48 system-ui,sans-serif}header,main{max-width:1440px;margin:auto;padding:18px clamp(12px,3vw,28px)}header{border-bottom:1px solid var(--line)}h1,h2,h3,p{margin:0 0 10px}h1{font-size:clamp(23px,4vw,32px)}h2{font-size:19px}h3{font-size:15px}small,.muted{color:var(--muted)}code,p,small{overflow-wrap:anywhere}a{color:var(--mint)}.badge{color:var(--mint);font-weight:bold;font-size:12px;text-transform:uppercase;letter-spacing:.15em}.grid{display:grid;grid-template-columns:minmax(0,2.4fr) minmax(260px,1fr);gap:14px}.panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:12px;min-width:0}.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px}button,select,input{font:inherit;background:#101c28;color:var(--fg);min-height:38px;border:1px solid var(--line);border-radius:6px;padding:6px}button{cursor:pointer;font-weight:600}button[disabled]{opacity:.45;cursor:not-allowed}button[aria-pressed=true],button.primary{background:var(--mint);color:#153324}button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible{outline:3px solid var(--amber);outline-offset:2px}input[type=range]{min-height:30px;width:100%;accent-color:var(--mint)}input[type=color]{width:56px;padding:3px;cursor:pointer}input[type=checkbox]{accent-color:var(--mint);min-height:auto;width:18px;height:18px;vertical-align:middle}label{font-weight:600;font-size:13px}.field{display:flex;flex-direction:column;gap:4px;margin:10px 0}.stage-scroll{overflow:auto;height:min(665px,70vh);background:#0c151d;border:1px solid var(--line);border-radius:6px;overscroll-behavior:contain}.stage{position:relative;width:100%;min-width:1px;margin:auto;isolation:isolate;background:repeating-conic-gradient(#a9acaa 0% 25%,#d2d5ce 0% 50%) 50%/24px 24px}.stage.z150{width:150%}.stage.z200{width:200%}.stage.z300{width:300%}.stage canvas{width:100%;height:auto;display:block}.stage .overlay{position:absolute;inset:0;pointer-events:none}.stage #art{cursor:crosshair;touch-action:none}.stage #onion{opacity:.7}.stage #pins{opacity:.9}.notice{padding:10px;margin:10px 0;background:#0d1823;border-left:3px solid var(--mint)}.notice[data-error=true]{border-color:#ffacac;color:#ffcbcb}.context{width:100%;height:auto;border-radius:7px;display:block;border:1px solid var(--line)}.split{display:grid;grid-template-columns:1fr 1fr;gap:8px}.meta{font:12px ui-monospace,monospace;word-break:break-all}#pin-list{font-size:13px;margin:5px 0;padding-left:20px}.track{padding:12px;border:1px solid var(--line);border-radius:7px;display:block;margin:10px 0;background:var(--panel)}[hidden]{display:none!important}@media(max-width:760px){.grid{grid-template-columns:1fr}.stage-scroll{height:min(540px,65vh)}}
.palette-card{margin:13px 0;padding:10px;border:1px solid var(--line);border-radius:7px}.palette-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(80px,1fr));gap:6px;margin:8px 0}.palette-grid button{font:600 12px ui-monospace,monospace;min-height:40px}.palette-grid button[aria-pressed=true]{outline:2px solid var(--amber);outline-offset:2px}.palette-actions{margin:9px 0}.palette-actions input{max-width:100%}.palette-card small{display:block}
.rotation-controls{margin:0}.rotation-shell{display:contents}.rotation-shell[data-rotated=true]{display:block;position:relative;overflow:hidden;margin:auto;min-width:1px}.rotation-shell[data-rotated=true] .stage{position:absolute;left:50%;top:50%;margin:0;transform:translate(-50%,-50%) rotate(var(--view-angle))}.rotation-shell[data-rotated=true] .stage canvas{width:100%;height:auto}
.stage[data-mirrored=true] canvas,.stage[data-mirrored=true] #stabilizer-guide{transform:scaleX(-1)}
.stage.zNative{width:max-content}.stage.zNative canvas{width:auto}.stage #art[data-tool=pan]{cursor:grab}.stage #art[data-panning=true]{cursor:grabbing}.stage-scroll:focus-visible{outline:3px solid var(--amber);outline-offset:2px}
.stage #stabilizer-guide{position:absolute;inset:0;overflow:hidden;pointer-events:none}.stage #brush-center{position:absolute;width:12px;height:12px;border:1.5px solid #fff;border-radius:50%;box-shadow:0 0 0 1.5px #17222b;transform:translate(-50%,-50%)}
"""

PALETTE_CORE = r"""
const PALETTE_LIMIT=12,PALETTE_BYTES=2048;
function paletteColor(value){
 if(typeof value!=="string"||!/^#[0-9a-fA-F]{6}$/.test(value))throw Error("Palette colors must be six-digit RGB hex.");
 return value.toLowerCase();
}
function paletteList(values){
 if(!Array.isArray(values)||values.length>PALETTE_LIMIT)throw Error("Palette supports at most 12 colors.");
 const result=[];
 for(const raw of values){const color=paletteColor(raw);if(result.includes(color))throw Error("Palette has duplicate RGB colors.");result.push(color);}
 return result;
}
function parsePalette(bytes){
 if(!(bytes instanceof Uint8Array)||bytes.length===0||bytes.length>PALETTE_BYTES)throw Error("Choose a palette JSON file no larger than 2 KiB.");
 let data;
 try{data=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));}catch{throw Error("Invalid UTF-8 palette JSON.");}
 if(!data||typeof data!=="object"||Array.isArray(data)||Object.keys(data).length!==2||
    !Object.hasOwn(data,"format")||!Object.hasOwn(data,"colors")||data.format!=="animei-palette-v1")throw Error("Expected Animei palette v1 with format and colors only.");
 return paletteList(data.colors);
}
function mergePalette(current,incoming){
 const result=paletteList(current);
 for(const color of paletteList(incoming))if(!result.includes(color))result.push(color);
 if(result.length>PALETTE_LIMIT)throw Error("Import would exceed 12 colors. Remove swatches first; palette unchanged.");
 return result;
}
function encodePalette(colors){return JSON.stringify({format:"animei-palette-v1",colors:paletteList(colors)},null,2)+"\n";}
function paletteForeground(color){
 const [r,g,b]=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
 return .2126*r+.7152*g+.0722*b>.179?"#000000":"#ffffff";
}
"""

SCRIPT = r"""
"use strict";
(async()=>{
""" + PALETTE_CORE + r"""
 const el=id=>document.getElementById(id), d=JSON.parse(el("painter-data").textContent);
 const [w,h]=d.entry.size, art=el("art"), onion=el("onion"), pins=el("pins");
 // Only the art canvas is ever exported. Reference and registration overlays are separate backing stores.
 for(const c of [art,onion,pins]){c.width=w;c.height=h;}
 const scroll=el("stage-scroll"),stage=el("stage"),shell=el("rotation-shell");
 const ctx=art.getContext("2d",{willReadFrequently:true}),oc=onion.getContext("2d"),pc=pins.getContext("2d");
 const tmp=document.createElement("canvas");tmp.width=w;tmp.height=h;const tc=tmp.getContext("2d");
 const refs=new Map(),roles=d.entry.roles,undo=[],redo=[];
 const limit=Math.max(1,Math.min(24,Math.floor(48*1024*1024/(12*w*h))));
 let mode="brush",stroke=null,ready=false,busy=false,changed=false,origin=null,selection=null,zoom="",mirrored=false,angle=0;
 let shiftPreview=null;
 let palette=[],paletteRenderKey="";
 const MAX_LASSO_POINTS=512,MAX_LASSO_EDGE_CHECKS=4_000_000;
 function note(message,error=false){el("status").textContent=message;el("status").dataset.error=String(error);}
 function paletteNote(message){el("palette-status").textContent=message;}
 function paletteReady(){return ready&&!busy&&!stroke;}
 function togglePalette(){
   const enabled=paletteReady(), ink=el("color").value.toLowerCase();
   const key=enabled+"|"+ink+"|"+palette.join(",");if(key===paletteRenderKey)return;paletteRenderKey=key;
   for(let i=0;i<PALETTE_LIMIT;i++){
     const b=el("palette-"+i),color=palette[i];b.hidden=!color;b.disabled=!enabled||!color;
     b.textContent=color||"";b.style.backgroundColor=color||"";b.style.color=color?paletteForeground(color):"";
     b.setAttribute("aria-pressed",String(!!color&&ink===color));
     b.setAttribute("aria-label",color?"Use ink "+color:"Empty palette slot");
   }
   el("palette-capture").disabled=!enabled||palette.includes(ink)||palette.length===PALETTE_LIMIT;
   el("palette-remove").disabled=!enabled||!palette.includes(ink);
   el("palette-save").disabled=!enabled||!palette.length;
   el("palette-load").disabled=!enabled;
   el("palette-count").textContent=palette.length+" / "+PALETTE_LIMIT+" swatches";
 }
 function toggle(){
   togglePalette();
   el("undo").disabled=!ready||busy||!!stroke||undo.length===0;el("redo").disabled=!ready||busy||!!stroke||redo.length===0;
   for(const id of ["seed-current","seed-previous","seed-following","seed-blank","lock-alpha","tolerance","hardness"])el(id).disabled=!ready||busy||!!stroke;
   el("straight").disabled=!ready||busy||!!stroke||!(mode==="brush"||mode==="eraser");
   el("stabilizer").disabled=el("straight").disabled||el("straight").checked;
   el("zoom").disabled=!ready||busy||!!stroke;
   el("mirror").disabled=el("zoom").disabled;
   for(const id of ["rotate-left","rotate-right"])el(id).disabled=el("zoom").disabled;
   el("rotate-reset").disabled=el("zoom").disabled||angle===0;
   art.dataset.tool=mode;art.dataset.panning=String(!!stroke?.pan);
   el("pressure").disabled=!ready||busy||!!stroke;
   const tonalReady=ready&&!busy&&!stroke&&(mode==="fill"||(mode==="brush"&&el("lock-alpha").checked));
   el("glaze").disabled=!tonalReady;
   el("ink-reserve").disabled=!tonalReady;
   el("ink-cutoff").disabled=!tonalReady||!el("ink-reserve").checked;
   el("material-tolerance").disabled=!ready||busy||!!stroke||mode!=="material";
   el("material-feather").disabled=el("material-tolerance").disabled;
   el("clear-selection").disabled=!ready||busy||!!stroke||!selection;
   el("selection-status").textContent=stroke?.lasso?"Tracing lasso · release to close":selection?.material?"Material · "+selection.material+" ±"+selection.tolerance+(selection.feather?" · feather "+selection.feather:"")+" · "+selection.count+" native pixels editable"+(selection.partial?" · "+selection.partial+" partial":"")+" · outside protected":selection?.mask?"Lasso · "+selection.count+" native pixels editable · outside protected":selection?"Protected outside ["+selection[0]+", "+selection[2]+") × ["+selection[1]+", "+selection[3]+")":"Selection off · entire cel";
   const canShift=ready&&!busy&&!stroke&&!!selection&&!selection.material&&!el("lock-alpha").checked;
   for(const id of ["shift-mode","shift-preview"])el(id).disabled=!canShift;
   const flipping=["flip-x","flip-y"].includes(el("shift-mode").value);
   for(const id of ["shift-x","shift-y"])el(id).disabled=!canShift||flipping;
   el("shift-apply").disabled=!canShift||!shiftPreview||shiftPreview.gate!==selection;
   el("shift-cancel").disabled=!ready||busy||!!stroke||!shiftPreview;
   el("download").disabled=!ready||busy||!!stroke||!changed;
   el("draft").disabled=!ready||busy||!!stroke||!changed;el("reopen").disabled=!ready||busy||!!stroke;
   el("history").textContent="Undo "+undo.length+" / "+limit+" · Redo "+redo.length;
 }
 const snapshot=()=>ctx.getImageData(0,0,w,h);
 const state=()=>({image:snapshot(),origin});
 function remember(old){shiftPreview=null;undo.push(old);if(undo.length>limit)undo.shift();redo.length=0;changed=true;}
 function put(s){shiftPreview=null;ctx.putImageData(s.image,0,0);origin=s.origin;selectionGuides();}
 function undoStep(){if(!ready||busy||stroke||!undo.length)return;redo.push(state());put(undo.pop());changed=true;toggle();note("Undid last paint action.");}
 function redoStep(){if(!ready||busy||stroke||!redo.length)return;undo.push(state());put(redo.pop());changed=true;toggle();note("Restored last undone action.");}
 function seed(role){
   if(!ready||busy||stroke)return;remember(state());ctx.clearRect(0,0,w,h);origin=null;
   if(role!=="blank"){ctx.drawImage(refs.get(roles[role]),0,0);origin={ref:roles[role]};}
   selection=null;guides();toggle();note(role==="blank"?"Cleared artwork; onion guides remain independent.":"Copied the exact "+role+" cel into the editable artwork. Edit it before export.");
 }
 function load(url,localFile=false){return new Promise((resolve,reject)=>{
   if(typeof url!=="string"||!(localFile?url.startsWith("blob:"):url.startsWith("data:image/png;base64,")))return reject(Error("Invalid local PNG reference"));
   const im=new Image();im.onload=()=>im.width===w&&im.height===h?resolve(im):reject(Error("Reference registration mismatch"));im.onerror=()=>reject(Error("Could not load local drawing"));im.src=url;
 });}
 function tint(role,color){
   tc.clearRect(0,0,w,h);tc.globalCompositeOperation="source-over";tc.drawImage(refs.get(roles[role]),0,0);
   tc.globalCompositeOperation="source-in";tc.fillStyle=color;tc.fillRect(0,0,w,h);tc.globalCompositeOperation="source-over";
   oc.globalAlpha=.35;oc.drawImage(tmp,0,0);oc.globalAlpha=1;
 }
 function guides(){
   if(!ready)return;
   oc.clearRect(0,0,w,h);
   if(el("previous").checked)tint("previous","#009ddd");
   if(el("following").checked)tint("following","#ef367b");
   selectionGuides();
 }
 function selectionGuides(){
   if(shiftPreview&&shiftPreview.gate!==selection)shiftPreview=null;
   pc.clearRect(0,0,w,h);
   if(el("pin-guides").checked){
     const radius=Math.max(4,Math.min(12,Math.floor(Math.min(w,h)/70)));
     for(const pin of d.pins){const [x,y]=pin.point;pc.strokeStyle="#252a2e";pc.lineWidth=3;
       pc.beginPath();pc.arc(x+.5,y+.5,radius,0,Math.PI*2);pc.stroke();pc.strokeStyle="#ffdd5d";pc.lineWidth=1.5;
       pc.beginPath();pc.moveTo(x-radius-2,y+.5);pc.lineTo(x+radius+2,y+.5);pc.moveTo(x+.5,y-radius-2);pc.lineTo(x+.5,y+radius+2);pc.stroke();}
   }
   if(stroke?.lasso){
     polygonGuide(stroke.points,false);
   }else if(selection?.material){
     materialGuide(selection);
   }else if(selection?.mask){
     polygonGuide(selection.points,true);
   }else if(selection){
     const [x,y,r,b]=selection;
     // This hard pixel boundary is a display-only guide. No fractional
     // selection edge or decorative outline can enter a candidate PNG.
     pc.strokeStyle="#141b25";pc.lineWidth=3;pc.strokeRect(x,y,r-x,b-y);
     pc.strokeStyle="#ffdd5d";pc.lineWidth=1;pc.strokeRect(x,y,r-x,b-y);
   }
   if(shiftPreview&&!stroke){
     const [l,t,r,b]=shiftPreview.gate,{dx,dy,flip}=shiftPreview;
     pc.strokeStyle="#66ffdf";pc.lineWidth=1.5;pc.strokeRect(l+dx,t+dy,r-l,b-t);
     if(flip){
       // Midline and reflected lasso outline are display-only geometry.
       // Pixel indices mirror around the corresponding pixel-center axis.
       pc.beginPath();
       if(flip==="flip-x"){pc.moveTo((l+r)/2,t);pc.lineTo((l+r)/2,b);}
       else{pc.moveTo(l,(t+b)/2);pc.lineTo(r,(t+b)/2);}
       pc.stroke();
       if(shiftPreview.gate.points){
         pc.beginPath();
         shiftPreview.gate.points.forEach((p,i)=>{
           const x=flip==="flip-x"?l+r-p.x:p.x,y=flip==="flip-y"?t+b-p.y:p.y;
           if(!i)pc.moveTo(x,y);else pc.lineTo(x,y);
         });
         pc.closePath();pc.stroke();
       }
     }
   }
   // Geometry-only preview; never rasterize provisional lines onto art.
   if(stroke?.straight){
     const {start,last}=stroke;
     for(const [color,width] of [["#141b25",3],["#b1e6cc",1]]){
       pc.beginPath();pc.moveTo(start.x,start.y);pc.lineTo(last.x,last.y);pc.strokeStyle=color;pc.lineWidth=width;pc.stroke();
       pc.beginPath();pc.arc(last.x,last.y,3,0,Math.PI*2);pc.stroke();
     }
   }
 }
 // Display-only contour of the frozen material mask. Draw only in its
 // integer bounding box; an edge is an editable pixel adjacent to a
 // noneditable pixel or native boundary. One temporary RGBA box is reused
 // by the already allocated onion scratch canvas, never the artwork.
 function materialGuide(gate){
   const [l,t,r,b]=gate,ww=r-l,hh=b-t,m=gate.mask;
   const im=tc.createImageData(ww,hh),a=im.data;
   for(let y=t,q=0;y<b;y++)for(let x=l;x<r;x++,q+=4){
     const i=y*w+x;if(!m[i])continue;
     if(x===0||x===w-1||y===0||y===h-1||!m[i-1]||!m[i+1]||!m[i-w]||!m[i+w]){
       a[q]=255;a[q+1]=221;a[q+2]=93;a[q+3]=245;
     }else if(gate.weighted&&m[i]<255){
       // Partial color-range coverage is visible as a restrained amber tint.
       a[q]=255;a[q+1]=221;a[q+2]=93;a[q+3]=Math.round(65*(255-m[i])/255);
     }
   }
   tc.putImageData(im,l,t);pc.drawImage(tmp,l,t,ww,hh,l,t,ww,hh);
 }
 function polygonGuide(points,closed){
   if(!points.length)return;
   for(const [color,width] of [["#141b25",3],["#ffdd5d",1]]){
     pc.beginPath();pc.moveTo(points[0].x,points[0].y);
     for(const point of points.slice(1))pc.lineTo(point.x,point.y);
     if(closed)pc.closePath();
     pc.strokeStyle=color;pc.lineWidth=width;pc.stroke();
   }
 }
 function contains(x,y){return !selection||(x>=selection[0]&&y>=selection[1]&&x<selection[2]&&y<selection[3]&&(!selection.mask||selection.mask[y*w+x]>0));}
 // Close a freehand polygon in native coordinates. Use the even-odd rule
 // at pixel centers, with lower-inclusive/upper-exclusive intersections.
 // This is a hard editing mask, independent of browser path antialiasing.
 // Only one bounded byte per native pixel is retained, never a color raster.
 function lassoSelection(points){
   if(points.length<3||points.length>MAX_LASSO_POINTS)return null;
   const l=Math.max(0,Math.floor(Math.min(...points.map(p=>p.x))));
   const t=Math.max(0,Math.floor(Math.min(...points.map(p=>p.y))));
   const r=Math.min(w,Math.ceil(Math.max(...points.map(p=>p.x))));
   const b=Math.min(h,Math.ceil(Math.max(...points.map(p=>p.y))));
   if(l>=r||t>=b)return null;
   if((b-t)*points.length>MAX_LASSO_EDGE_CHECKS)throw Error("Lasso exceeds native contour work limit; retained previous boundary. Draw a shorter contour.");
   const mask=new Uint8Array(w*h);let count=0;
   for(let y=t;y<b;y++){
     const center=y+.5,crossings=[];
     for(let i=0,j=points.length-1;i<points.length;j=i++){
       const a=points[j],z=points[i];
       if((a.y<=center&&center<z.y)||(z.y<=center&&center<a.y))
         crossings.push(a.x+(center-a.y)*(z.x-a.x)/(z.y-a.y));
     }
     crossings.sort((a,b)=>a-b);
     for(let i=0;i+1<crossings.length;i+=2){
       const x0=Math.max(l,Math.ceil(crossings[i]-.5)),x1=Math.min(r,Math.ceil(crossings[i+1]-.5));
       if(x1<=x0)continue;
       mask.fill(255,y*w+x0,y*w+x1);count+=x1-x0;
     }
   }
   if(!count)return null;
   const bounds=[l,t,r,b];bounds.mask=mask;bounds.points=points;bounds.count=count;
   return bounds;
 }
 // One click samples actual displayed native RGB, not overlay colors.
 // Matching visible pixels can be disconnected. The previous hard gate
 // (rectangle, lasso or material) intersects the new mask, rather than
 // being silently broadened. A transparent/outside pick retains it.
 // Store one byte per pixel and only the tight bounding box; the mask does
 // not drift with subsequent brush/fill edits.
 function selectMaterial(p){
   const sx=Math.floor(p.x),sy=Math.floor(p.y);
   if(!contains(sx,sy)){note("Choose a visible material pixel inside the selection.",true);return;}
   const old=selection,[l,t,r,b]=old||[0,0,w,h],ww=r-l,hh=b-t;
   const data=ctx.getImageData(l,t,ww,hh).data;
   const q=((sy-t)*ww+sx-l)*4;
   if(!data[q+3]){note("Choose a visible material pixel; transparent background is excluded.",true);return;}
   const rgb=[data[q],data[q+1],data[q+2]];
   const tol=Math.max(0,Math.min(64,Math.round(Number(el("material-tolerance").value)||0)));
   const rawFeather=Number(el("material-feather").value),feather=Math.min(tol,Math.max(0,Math.min(32,Math.round(rawFeather)||0)));
   const inner=tol-feather,mask=new Uint8Array(w*h);
   let count=0,partial=0,x0=r,y0=b,x1=l,y1=t;
   for(let y=t,i=0;y<b;y++)for(let x=l;x<r;x++,i+=4){
     const k=y*w+x;
     if((old?.mask&&!old.mask[k])||!data[i+3])continue;
     const distance=Math.max(Math.abs(data[i]-rgb[0]),Math.abs(data[i+1]-rgb[1]),Math.abs(data[i+2]-rgb[2]));
     if(distance>tol)continue;
     // Full strength inside the core; cubic falloff within the selected
     // tolerance only. The exact outer boundary is zero at nonzero feather.
     const f=!feather||distance<=inner?1:(tol-distance)/feather;
     const weight=Math.min(old?.mask?old.mask[k]:255,Math.round(255*f*f*(3-2*f)));
     if(!weight)continue;
     mask[k]=weight;if(weight<255)partial++;count++;x0=Math.min(x0,x);y0=Math.min(y0,y);x1=Math.max(x1,x+1);y1=Math.max(y1,y+1);
   }
   // The sampled visible selected pixel itself must match.
   if(!count){note("No matching visible pixels; retained previous selection.",true);return;}
   const bounds=[x0,y0,x1,y1];bounds.mask=mask;bounds.count=count;
   bounds.material="#"+rgb.map(v=>v.toString(16).padStart(2,"0")).join("");bounds.tolerance=tol;bounds.feather=feather;bounds.weighted=partial>0;bounds.partial=partial;
   selection=bounds;selectionGuides();toggle();
   note("Material selection includes "+count+" similar visible native pixels"+(partial?" ("+partial+" partially selected)":"")+(old?" inside the previous boundary":"")+". Choose a paint tool; the mask stays fixed.");
 }
 function addLassoPoint(p,endpoint=false){
   if(stroke.tooLong)return;
   const last=stroke.points.at(-1);
   if(Math.hypot(last.x-p.x,last.y-p.y)<(endpoint ? .01 : 1))return;
   if(stroke.points.length>=MAX_LASSO_POINTS){stroke.tooLong=true;return;}
   stroke.points.push(p);
 }
 function selectRect(a,b){
   selection=[Math.floor(Math.min(a.x,b.x)),Math.floor(Math.min(a.y,b.y)),
     Math.min(w,Math.floor(Math.max(a.x,b.x))+1),Math.min(h,Math.floor(Math.max(a.y,b.y))+1)];
   selectionGuides();
 }
 function clearSelection(){
   if(!ready||busy||stroke)return;
   selection=null;selectionGuides();toggle();note("Selection cleared; all native pixels are editable.");
 }
 // The transformed element's bounding rectangle is not its local axes.
 // Map through its centered view rotation, then the native horizontal
 // mirror; never change backing dimensions or the registered raster.
 function viewGeometry(){
   const r=art.getBoundingClientRect(),rad=angle*Math.PI/180;
   const css=angle?getComputedStyle(art):null;
   return {r,sx:(css?parseFloat(css.width):r.width)/w,sy:(css?parseFloat(css.height):r.height)/h,
     cx:r.left+r.width/2,cy:r.top+r.height/2,c:Math.cos(rad),s:Math.sin(rad)};
 }
 function nativeAt(x,y,g=viewGeometry()){
   // Retain the unrotated native coordinate arithmetic exactly.
   if(!angle){const rawX=(x-g.r.left)*w/g.r.width;return [mirrored?w-rawX:rawX,(y-g.r.top)*h/g.r.height];}
   const dx=x-g.cx,dy=y-g.cy;
   const u=(dx*g.c+dy*g.s)/g.sx,v=(-dx*g.s+dy*g.c)/g.sy;
   return [w/2+(mirrored?-u:u),h/2+v];
 }
 function screenAt(x,y,g=viewGeometry()){
   if(!angle)return [g.r.left+(mirrored?w-x:x)*g.r.width/w,g.r.top+y*g.r.height/h];
   const u=(x-w/2)*g.sx*(mirrored?-1:1),v=(y-h/2)*g.sy;
   return [g.cx+g.c*u-g.s*v,g.cy+g.s*u+g.c*v];
 }
 function position(e){
   const g=viewGeometry();if(!(g.sx>0&&g.sy>0&&Number.isFinite(e.clientX)&&Number.isFinite(e.clientY)))return null;
   // Clamp pointer capture to visible native boundaries; no wrap.
   const [x,y]=nativeAt(e.clientX,e.clientY,g);
   return {x:Math.max(0,Math.min(w-.001,x)),y:Math.max(0,Math.min(h-.001,y)),
     pressure:(stroke?.settings?.usePressure??el("pressure").checked)&&e.pointerType==="pen"&&Number.isFinite(e.pressure)?Math.max(.12,Math.min(1,e.pressure)):1};
 }
 // A spatial pulled-string stabilizer needs only the current rendered
 // brush center and latest raw input; no frame clock, timers, path buffer,
 // extra raster or unbounded history. Native-pixel radius makes it
 // independent of display zoom. Small motion inside the tether is ignored.
 // Larger moves pull the center just far enough to restore that radius.
 // Pen pressure remains the segment width input, independent of direction.
 function showBrushCenter(p){
   const guide=el("stabilizer-guide");guide.hidden=!p;
   if(p){
     const marker=el("brush-center");
     marker.style.left=(p.x*100/w)+"%";marker.style.top=(p.y*100/h)+"%";
   }
 }
 function advanceBrush(p){
   const last=stroke.last,r=stroke.settings.stabilizer;
   if(!r){segment(last,p);stroke.last=p;return;}
   const dx=p.x-last.x,dy=p.y-last.y,distance=Math.hypot(dx,dy);
   // When the pen remains inside the tether, pressure can still enlarge
   // its mark at the current center without chasing a trembling pointer.
   // Equal-pressure samples introduce no repeated paint. A tiny native
   // epsilon prevents floating-point roundoff at the tether radius from
   // accidentally stamping the same edge again.
   if(distance<=r+.000001){
     if(p.pressure!==last.pressure){
       const held={x:last.x,y:last.y,pressure:p.pressure};
       segment(held,held);stroke.last=held;
     }
   }else{
     const portion=1-r/distance;
     const next={x:last.x+portion*dx,y:last.y+portion*dy,pressure:p.pressure};
     segment(last,next);stroke.last=next;
   }
   stroke.raw=p;
 }
 function line(a,b,settings,canvasCtx=ctx,opaqueMask=false){
   const pressure=(a.pressure+b.pressure)/2,r=Math.max(.5,settings.size*pressure/2);
   canvasCtx.globalCompositeOperation=opaqueMask?"source-over":settings.mode==="eraser"?"destination-out":"source-over";
   canvasCtx.globalAlpha=opaqueMask?1:settings.opacity;canvasCtx.fillStyle=settings.color;canvasCtx.strokeStyle=settings.color;
   canvasCtx.lineCap="round";canvasCtx.lineJoin="round";canvasCtx.lineWidth=r*2;
   canvasCtx.beginPath();
   if(Math.abs(a.x-b.x)+Math.abs(a.y-b.y)<.01){canvasCtx.arc(b.x,b.y,r,0,Math.PI*2);canvasCtx.fill();}
   else{canvasCtx.moveTo(a.x,a.y);canvasCtx.lineTo(b.x,b.y);canvasCtx.stroke();}
   canvasCtx.globalAlpha=1;canvasCtx.globalCompositeOperation="source-over";
 }
 // A translucent stroke is one paint operation, not one alpha blend per
 // pointer sample. Render its union into an opaque temporary raster, then
 // composite at the chosen opacity against the pre-stroke image. Only the
 // changed bounding rectangle is restored/redrawn; the mask is released
 // on pointerup/cancel. Unrestricted fully opaque hard strokes retain the
 // original fast path.
 // Soft tips use a pixel-centered distance field to a capsule segment,
 // not repeated translucent Canvas stamping. The maximum coverage of each
 // pixel is retained throughout one stroke, so retracing a constant-width
 // path cannot deepen a soft fringe. Only the bounded segment rectangle is
 // read/written; the default hard tip keeps the existing Canvas fast path.
 function softSegment(a,b,rect){
   let [x,y,right,bottom]=rect;
   const gate=stroke.settings.selection;
   if(gate){x=Math.max(x,gate[0]);y=Math.max(y,gate[1]);right=Math.min(right,gate[2]);bottom=Math.min(bottom,gate[3]);}
   const width=right-x,height=bottom-y;
   if(width<=0||height<=0)return null;
   const radius=Math.max(.5,stroke.settings.size*(a.pressure+b.pressure)/4);
   const inner=radius*stroke.settings.hardness/100;
   const dx=b.x-a.x,dy=b.y-a.y,length2=dx*dx+dy*dy;
   const rgb=hexRGB(stroke.settings.color);
   const coverage=stroke.maskCtx.getImageData(x,y,width,height),data=coverage.data;
   let changed=false,l=right,t=bottom,r=x,bottomChanged=y;
   for(let yy=0,i=0;yy<height;yy++)for(let xx=0;xx<width;xx++,i+=4){
     if(data[i+3]===255||gate?.mask&&!gate.mask[(y+yy)*w+x+xx])continue;
     const px=x+xx+.5-a.x,py=y+yy+.5-a.y;
     const u=length2?Math.max(0,Math.min(1,(px*dx+py*dy)/length2)):0;
     const qx=px-u*dx,qy=py-u*dy,d2=qx*qx+qy*qy;
     if(d2>=radius*radius)continue;
     const f=d2<=inner*inner?1:(radius-Math.sqrt(d2))/(radius-inner);
     const alpha=Math.round(255*f*f*(3-2*f));
     if(alpha<=data[i+3])continue;
     data[i]=rgb[0];data[i+1]=rgb[1];data[i+2]=rgb[2];data[i+3]=alpha;
     changed=true;l=Math.min(l,x+xx);t=Math.min(t,y+yy);r=Math.max(r,x+xx+1);bottomChanged=Math.max(bottomChanged,y+yy+1);
   }
   if(!changed)return null;
   stroke.maskCtx.putImageData(coverage,x,y,l-x,t-y,r-l,bottomChanged-t);
   return [l,t,r,bottomChanged];
 }
 function segment(a,b){
   if(!stroke.mask){line(a,b,stroke.settings);return;}
   const margin=Math.ceil(stroke.settings.size/2)+3;
   let rect=[Math.max(0,Math.floor(Math.min(a.x,b.x)-margin)),Math.max(0,Math.floor(Math.min(a.y,b.y)-margin)),
     Math.min(w,Math.ceil(Math.max(a.x,b.x)+margin)),Math.min(h,Math.ceil(Math.max(a.y,b.y)+margin))];
   if(stroke.settings.hardness<100){rect=softSegment(a,b,rect);if(!rect)return;}
   else line(a,b,stroke.settings,stroke.maskCtx,true);
   if(stroke.dirty){const d=stroke.dirty;d[0]=Math.min(d[0],rect[0]);d[1]=Math.min(d[1],rect[1]);d[2]=Math.max(d[2],rect[2]);d[3]=Math.max(d[3],rect[3]);}
   else stroke.dirty=rect;
 }
 function compositeStroke(){
   if(!stroke.mask||!stroke.dirty)return;
   let [x,y,right,bottom]=stroke.dirty;stroke.dirty=null;
   // Constrain actual image restoration, reads and writes to an integer
   // rectangle. Stroke coverage can extend outside it, but those pixels
   // are never composited. The rect is fixed at pointerdown.
   if(stroke.settings.selection){const [l,t,r,b]=stroke.settings.selection;x=Math.max(x,l);y=Math.max(y,t);right=Math.min(right,r);bottom=Math.min(bottom,b);}
   const width=right-x,height=bottom-y;
   if(width<=0||height<=0)return;
   // Mask out hard lasso/material exclusions before compositing. The cumulative
   // stroke mask may collect new samples outside the selected mask, but no excluded
   // coverage is ever applied. Zeroing these pixels is safe because the
   // selection is immutable for the whole stroke.
   if(stroke.settings.selection?.mask){
     const gate=stroke.settings.selection.mask;
     const coverage=stroke.maskCtx.getImageData(x,y,width,height),a=coverage.data;
     let active=false,cleared=false;
     for(let yy=0,i=0;yy<height;yy++)for(let xx=0;xx<width;xx++,i+=4){
       if(!a[i+3])continue;
       if(gate[(y+yy)*w+x+xx])active=true;
       else{a[i]=a[i+1]=a[i+2]=a[i+3]=0;cleared=true;}
     }
     if(cleared)stroke.maskCtx.putImageData(coverage,x,y);
     if(!active)return;
   }
   stroke.didComposite=true;
   ctx.putImageData(stroke.old.image,0,0,x,y,width,height);
   if(stroke.settings.lockAlpha){
     // Recolor existing visible ink only. The opaque coverage mask controls
     // color interpolation but never changes the pre-stroke alpha. Unlike
     // destination-in/source-atop on Canvas, this does not re-composite and
     // round the entire silhouette's alpha at each pointer sample.
     const image=ctx.getImageData(x,y,width,height),mask=stroke.maskCtx.getImageData(x,y,width,height).data;
     const rgb=hexRGB(stroke.settings.color);
     let modified=false;
     for(let i=0;i<image.data.length;i+=4){
       if(!image.data[i+3]||!mask[i+3])continue;
       const gate=stroke.settings.selection;
       const weight=gate?.weighted?gate.mask[(y+Math.floor(i/4/width))*w+x+(i/4)%width]/255:1;
       const amount=mask[i+3]/255*stroke.settings.opacity*weight*inkWeight(image.data,i,stroke.settings.inkCutoff);
       for(let k=0;k<3;k++){
         const old=image.data[i+k],next=glazeChannel(old,rgb[k],amount,stroke.settings.glaze);
         if(next!==old){image.data[i+k]=next;modified=true;}
       }
     }
     if(modified){stroke.didRecolor=true;ctx.putImageData(image,x,y);}
   }else if(stroke.settings.mode==="eraser"){
     // Explicit straight-alpha multiplication makes partial erasure a single
     // coverage operation; canvas backends can otherwise differ when applying
     // a global alpha to a destination-out drawImage.
     const image=ctx.getImageData(x,y,width,height), mask=stroke.maskCtx.getImageData(x,y,width,height).data;
     const gate=stroke.settings.selection;
     for(let i=3;i<image.data.length;i+=4)if(mask[i]){
       const pixel=(i-3)/4,weight=gate?.weighted?gate.mask[(y+Math.floor(pixel/width))*w+x+pixel%width]/255:1;
       image.data[i]=Math.round(image.data[i]*(1-mask[i]/255*stroke.settings.opacity*weight));
     }
     ctx.putImageData(image,x,y);
   }else{
     // Attenuate a scratch copy, NOT the live cumulative stroke mask.
     // Repeated pointer samples must never reapply the material feather.
     let source=stroke.mask;const gate=stroke.settings.selection;
     if(gate?.weighted){
       const coverage=stroke.maskCtx.getImageData(x,y,width,height),a=coverage.data;
       for(let yy=0,i=3;yy<height;yy++)for(let xx=0;xx<width;xx++,i+=4)a[i]=Math.round(a[i]*gate.mask[(y+yy)*w+x+xx]/255);
       tc.putImageData(coverage,x,y);source=tmp;
     }
     ctx.globalAlpha=stroke.settings.opacity;
     ctx.drawImage(source,x,y,width,height,x,y,width,height);
     ctx.globalAlpha=1;
   }
 }
 function hexRGB(color){return [1,3,5].map(i=>parseInt(color.slice(i,i+2),16));}
 // A tonal glaze mixes the pre-action displayed RGB with a standard
 // per-channel multiply/screen target in the encoded 8-bit RGB space.
 // Use the original base for each cumulative stroke mask; no blend-mode
 // state on Canvas and no repeated per-sample accumulation.
 function currentGlaze(){
   const v=el("glaze").value;
   return v==="multiply"||v==="screen"?v:"normal";
 }
 // Reserve dark linework by its pre-action displayed maximum RGB channel.
 // This is a value gate, not semantic line detection. A 32-value smooth
 // shoulder avoids a hard painted contour where a midtone enters the mask.
 // A null cutoff is exactly the old glaze path (weight 1).
 function currentInkCutoff(){
   if(!el("ink-reserve").checked)return null;
   const v=Number(el("ink-cutoff").value);
   return Number.isFinite(v)?Math.max(32,Math.min(160,Math.round(v))):80;
 }
 function inkWeight(data,i,cutoff){
   if(cutoff===null)return 1;
   const value=Math.max(data[i],data[i+1],data[i+2]);
   const t=Math.max(0,Math.min(1,(value-cutoff)/32));
   return t*t*(3-2*t);
 }
 function neutralGlaze(color,glaze){
   return (glaze==="multiply"&&color.toLowerCase()==="#ffffff")||(glaze==="screen"&&color.toLowerCase()==="#000000");
 }
 function glazeChannel(base,tint,amount,glaze){
   const target=glaze==="multiply"?base*tint/255:glaze==="screen"?255-(255-base)*(255-tint)/255:tint;
   return Math.round(base+(target-base)*amount);
 }
 function select(m){if(stroke||busy)return;mode=m;for(const k of ["brush","eraser","fill","pick","marquee","lasso","material","pan"])el(k).setAttribute("aria-pressed",String(k===mode));toggle();}
 // Four-connected region fill follows source color, not already-modified
 // values. A bounded queue visits each native pixel at most once: no stack
 // recursion and no allocations proportional to an untrusted input size.
 // Only visible pixels can match; disconnected shapes and transparent voids
 // are never filled. Opacity blends color while preserving every alpha byte.
 function fillRegion(p,color,opacity){
   const px=Math.floor(p.x),py=Math.floor(p.y),start=py*w+px,pos=start*4;
   if(!contains(px,py)){note("Choose a visible pixel inside the selection to fill.",true);return;}
   const old=state(),a=old.image.data;
   if(!a[pos+3]){note("Region fill cannot paint transparent background. Use the unlocked brush for new ink.",true);return;}
   const tol=Math.max(0,Math.min(64,Math.round(Number(el("tolerance").value)||0)));
   const seed=[a[pos],a[pos+1],a[pos+2],a[pos+3]],rgb=hexRGB(color),glaze=currentGlaze(),inkCutoff=currentInkCutoff();
   if(neutralGlaze(color,glaze)){note("Neutral glaze; artwork is unchanged.");return;}
   const queue=new Int32Array(w*h),seen=new Uint8Array(w*h);
   const image=ctx.getImageData(0,0,w,h),out=image.data;
   let head=0,tail=0,modified=0;
   function push(i){
     if(seen[i])return;seen[i]=1;
     if(!contains(i%w,Math.floor(i/w)))return;
     const q=i*4;
     if(!a[q+3])return;
     for(let k=0;k<4;k++)if(Math.abs(a[q+k]-seed[k])>tol)return;
     queue[tail++]=i;
   }
   push(start);
   while(head<tail){
     const i=queue[head++],q=i*4,x=i%w;
     let different=false;
     const amount=opacity*(selection?.weighted?selection.mask[i]/255:1)*inkWeight(a,q,inkCutoff);
     for(let k=0;k<3;k++){out[q+k]=glazeChannel(a[q+k],rgb[k],amount,glaze);if(out[q+k]!==a[q+k])different=true;}
     if(different)modified++;
     if(x>0)push(i-1);if(x+1<w)push(i+1);if(i>=w)push(i-w);if(i+w<w*h)push(i+w);
   }
   if(!modified){note("Region is unchanged at the chosen color, blend and opacity.");return;}
   if(selection){const [l,t,r,b]=selection;ctx.putImageData(image,0,0,l,t,r-l,b-t);}
   else ctx.putImageData(image,0,0);
   remember(old);toggle();note("Recolored "+modified+" connected ink pixels; original silhouette alpha preserved.");
 }
 // A hand drag is display navigation, not a paint action. Store only
 // the initial CSS scroll offsets and client point; no pixel snapshot,
 // selection change, undo entry, pressure estimate or guide redraw.
 function panMove(e){
   if(!Number.isFinite(e.clientX)||!Number.isFinite(e.clientY))return;
   scroll.scrollLeft=stroke.left+stroke.x-e.clientX;
   scroll.scrollTop=stroke.top+stroke.y-e.clientY;
 }
 function begin(e){
   if(!ready||busy||stroke||e.button!==0||e.isPrimary===false)return;
   if(mode==="pan"){
     if(!Number.isFinite(e.clientX)||!Number.isFinite(e.clientY))return;
     e.preventDefault();stroke={id:e.pointerId,pan:true,x:e.clientX,y:e.clientY,left:scroll.scrollLeft,top:scroll.scrollTop};
     art.setPointerCapture(e.pointerId);toggle();return;
   }
   const p=position(e);if(!p)return;e.preventDefault();
   if(shiftPreview)cancelShift();
   if(mode==="marquee"){
     stroke={id:e.pointerId,marquee:true,start:p,oldSelection:selection};
     art.setPointerCapture(e.pointerId);selectRect(p,p);toggle();return;
   }
   if(mode==="lasso"){
     stroke={id:e.pointerId,lasso:true,points:[p],oldSelection:selection,tooLong:false};
     art.setPointerCapture(e.pointerId);selectionGuides();toggle();return;
   }
   if(mode==="material"){selectMaterial(p);return;}
   if(mode==="pick"){
     const rgba=ctx.getImageData(Math.floor(p.x),Math.floor(p.y),1,1).data;
     if(rgba[3]===0){note("Color picker samples editable artwork only, not onion guides.",true);return;}
     el("color").value="#"+[rgba[0],rgba[1],rgba[2]].map(x=>x.toString(16).padStart(2,"0")).join("");select("brush");return;
   }
   const size=Math.max(1,Math.min(96,Number(el("size").value)||8)),opacity=Math.max(.01,Math.min(1,Number(el("opacity").value)/100||1));
   const color=/^#[a-fA-F0-9]{6}$/.test(el("color").value)?el("color").value:"#263847";
   if(mode==="fill"){fillRegion(p,color,opacity);return;}
   const lockAlpha=el("lock-alpha").checked;
   if(lockAlpha&&mode==="eraser"){note("Silhouette lock protects alpha. Turn it off to erase artwork.",true);return;}
   const straight=el("straight").checked;
   const stabilizer=straight?0:Math.max(0,Math.min(48,Math.round(Number(el("stabilizer").value)||0)));
   const rawHardness=Number(el("hardness").value),hardness=Number.isFinite(rawHardness)?Math.max(0,Math.min(100,rawHardness)):100;
   // Blend selector is intentionally inert for unlocked brush/eraser.
   // Snapshot the effective blend mode at pointerdown like opacity/selection.
   const glaze=lockAlpha&&mode==="brush"?currentGlaze():"normal";
   const inkCutoff=lockAlpha&&mode==="brush"?currentInkCutoff():null;
   if(neutralGlaze(color,glaze)){note("Neutral glaze; artwork is unchanged.");return;}
   stroke={id:e.pointerId,old:state(),start:p,last:p,raw:p,straight,settings:{mode,size,opacity,color,lockAlpha,selection,hardness,glaze,inkCutoff,stabilizer,usePressure:el("pressure").checked}};
   if(opacity<1||lockAlpha||selection||hardness<100){stroke.mask=document.createElement("canvas");stroke.mask.width=w;stroke.mask.height=h;stroke.maskCtx=stroke.mask.getContext("2d");stroke.dirty=null;}
   art.setPointerCapture(e.pointerId);
   if(straight){selectionGuides();note("Straight stroke: drag to aim; release to paint the segment.");}
   else{segment(p,p);compositeStroke();if(stabilizer)showBrushCenter(p);}
   toggle();
 }
 function move(e){
   if(!stroke||e.pointerId!==stroke.id)return;e.preventDefault();
   if(stroke.pan){panMove(e);return;}
   if(stroke.marquee){const p=position(e);if(p){selectRect(stroke.start,p);toggle();}return;}
   if(stroke.straight){const p=position(e);if(p){stroke.last=p;selectionGuides();}return;}
   const points=typeof e.getCoalescedEvents==="function"?e.getCoalescedEvents():[];
   if(stroke.lasso){
     for(const point of (points.length?points:[e])){const p=position(point);if(p)addLassoPoint(p);}
     selectionGuides();return;
   }
   for(const point of (points.length?points:[e])){const p=position(point);if(p)advanceBrush(p);}
   compositeStroke();if(stroke.settings.stabilizer)showBrushCenter(stroke.last);
 }
 function end(e,cancel=false){
   if(!stroke||e.pointerId!==stroke.id)return;
   if(stroke.pan){
     const captured=stroke;
     if(!cancel)panMove(e);
     else{scroll.scrollLeft=captured.left;scroll.scrollTop=captured.top;}
     stroke=null;
     if(art.hasPointerCapture(e.pointerId))art.releasePointerCapture(e.pointerId);
     toggle();return;
   }
   if(stroke.marquee){
     const captured=stroke;stroke=null;
     if(cancel){selection=captured.oldSelection;selectionGuides();note("Canceled selection; retained previous boundary.");}
     else{const p=position(e);if(p)selectRect(captured.start,p);note("Selection set. Brush, eraser and region fill are now bounded by this native rectangle.");}
     if(art.hasPointerCapture(e.pointerId))art.releasePointerCapture(e.pointerId);
     toggle();return;
   }
   if(stroke.lasso){
     if(!cancel){const p=position(e);if(p)addLassoPoint(p,true);}
     const captured=stroke;stroke=null;
     let result=null,error=null;
     if(!cancel&&!captured.tooLong){try{result=lassoSelection(captured.points);}catch(e){error=e.message;}}
     if(result){selection=result;note("Lasso set. Brush, eraser and region fill are bounded by "+result.count+" native pixels.");}
     else{selection=captured.oldSelection;note(cancel?"Canceled lasso; retained previous boundary.":captured.tooLong?"Lasso exceeded 512 points; retained previous boundary. Draw a shorter contour.":(error||"Lasso enclosed no native pixels; retained previous boundary."),!cancel);}
     selectionGuides();if(art.hasPointerCapture(e.pointerId))art.releasePointerCapture(e.pointerId);toggle();return;
   }
   if(!cancel){
     const p=position(e);
     if(stroke.straight){
       // Fixed starting pressure; pointerup often reports synthetic zero.
       // One segment, independent of intermediate/coalesced samples.
       segment(stroke.start,{...(p||stroke.last),pressure:stroke.start.pressure});
     }else if(stroke.settings.stabilizer){
       // Do not jump to the raw pointer on release. Only process a changed
       // final coordinate through the same tether, using last contact
       // pressure (pointerup pressure is frequently fabricated as zero).
       if(p&&Math.abs(stroke.raw.x-p.x)+Math.abs(stroke.raw.y-p.y)>.01)advanceBrush({...p,pressure:stroke.raw.pressure});
     }else if(p&&Math.abs(stroke.last.x-p.x)+Math.abs(stroke.last.y-p.y)>.01)segment(stroke.last,p);
     compositeStroke();
   }
   if(stroke.settings.stabilizer)showBrushCenter(null);
   const old=stroke.old,selected=!!stroke.settings.selection;
   const noCoverage=(selected||stroke.settings.hardness<100)&&!stroke.didComposite;
   const noRecolor=stroke.settings.lockAlpha&&!stroke.didRecolor;const straight=stroke.straight;stroke=null;
   if(straight)selectionGuides();
   if(art.hasPointerCapture(e.pointerId))art.releasePointerCapture(e.pointerId);
   if(cancel){if(!straight)put(old);note("Canceled unfinished stroke.");}
   else if(noCoverage){note(selected?"Stroke did not intersect the selection; artwork unchanged.":"Soft tip covered no native pixel; artwork unchanged.");}
   else if(noRecolor){note("Visible ink is unchanged at the chosen color, blend and opacity.");}
   else{remember(old);note("Stroke drawn on candidate artwork.");}
   toggle();
 }
 function validate(a,display){
   let translucent=false,solid=false;
   for(let i=3;i<a.length;i+=4){if(a[i]===0)translucent=true;if(a[i]>=128)solid=true;if(translucent&&solid)break;}
   if(!translucent||!solid)throw Error("Candidate requires a transparent background and solid painted pixels.");
   for(const pin of d.pins){const[x,y]=pin.point;
     for(let yy=y-1;yy<=y+1;yy++)for(let xx=x-1;xx<=x+1;xx++)if(a[(yy*w+xx)*4+3]<128)throw Error("Registration pin "+pin.id+" needs a solid 3 × 3 neighborhood.");
   }
   for(const im of refs.values()){
     tc.clearRect(0,0,w,h);tc.drawImage(im,0,0);const old=tc.getImageData(0,0,w,h).data;
     let same=true;for(let i=0;i<display.length;i++){if(display[i]!==old[i]){same=false;break;}}
     if(same)throw Error("Candidate is identical to a neighboring or current cel; create a distinct drawing.");
   }
 }
 function pngHeader(bytes){
   if(bytes.byteLength<33||bytes.byteLength>32*1024*1024)throw Error("Draft must be a PNG no larger than 32 MiB.");
   const a=new Uint8Array(bytes),v=new DataView(bytes),signature=[137,80,78,71,13,10,26,10];
   if(!signature.every((x,i)=>a[i]===x)||v.getUint32(8)!==13||String.fromCharCode(...a.subarray(12,16))!=="IHDR"||
     v.getUint32(16)!==w||v.getUint32(20)!==h)throw Error("Select a PNG with the exact registered native dimensions.");
   if(a[24]!==8||a[25]!==6||a[26]!==0||a[27]!==0||a[28]!==0)throw Error("Reopen a non-interlaced 8-bit RGBA PNG to preserve exact unpainted artwork.");
   // Verify bounded chunk framing before asking the browser to decode; an
   // animation, malformed chunk or trailing data is not a single draft cel.
   let p=8,seenHeader=false,seenData=false,ended=false,count=0;const chunks=[];
   while(p<a.length){
     if(++count>10000||a.length-p<12)throw Error("Malformed or oversized PNG chunk inventory.");
     const n=v.getUint32(p),type=String.fromCharCode(...a.subarray(p+4,p+8));
     if(n>a.length-p-12||!/^([A-Za-z]{4})$/.test(type))throw Error("Malformed PNG chunk.");
     if(type==="IHDR"){if(seenHeader||p!==8||n!==13)throw Error("Invalid PNG header.");seenHeader=true;}
     if(["acTL","fcTL","fdAT"].includes(type))throw Error("Animated PNGs cannot be reopened as a cel.");
     let crc=0xffffffff;for(let i=p+4;i<p+8+n;i++)crc=(crc>>>8)^crcTable[(crc^a[i])&255];
     if(((crc^0xffffffff)>>>0)!==v.getUint32(p+8+n))throw Error("PNG chunk checksum mismatch.");
     if(type==="IDAT"){seenData=true;chunks.push(a.subarray(p+8,p+8+n));}
     p+=12+n;
     if(type==="IEND"){if(n!==0||p!==a.length)throw Error("Invalid PNG ending.");ended=true;break;}
   }
   if(!(seenHeader&&seenData&&ended))throw Error("Incomplete PNG draft.");
   return chunks;
 }
 async function streamBytes(stream,limit,exact=false){
   const reader=stream.getReader(),chunks=[];let total=0;
   try{while(true){const {value,done}=await reader.read();if(done)break;total+=value.byteLength;if(total>limit){await reader.cancel();throw Error("PNG pixel stream exceeds its declared bounds.");}chunks.push(value);}}
   finally{reader.releaseLock();}
   if(exact&&total!==limit)throw Error("PNG pixel stream length differs from native dimensions.");
   const out=new Uint8Array(total);let p=0;for(const c of chunks){out.set(c,p);p+=c.byteLength;}return out;
 }
 function paeth(a,b,c){const p=a+b-c,pa=Math.abs(p-a),pb=Math.abs(p-b),pc=Math.abs(p-c);return pa<=pb&&pa<=pc?a:pb<=pc?b:c;}
 async function straightRGBA(bytes){
   const chunks=pngHeader(bytes);
   const stride=w*4,raw=await streamBytes(new Blob(chunks).stream().pipeThrough(new DecompressionStream("deflate")),(stride+1)*h,true);
   const out=new Uint8Array(stride*h);let src=0;
   for(let y=0;y<h;y++){
     const filter=raw[src++];if(filter>4)throw Error("Invalid PNG scanline filter.");
     for(let x=0;x<stride;x++){const p=y*stride+x,left=x>=4?out[p-4]:0,up=y?out[p-stride]:0,ul=y&&x>=4?out[p-stride-4]:0;
       out[p]=(raw[src++]+(filter===0?0:filter===1?left:filter===2?up:filter===3?Math.floor((left+up)/2):paeth(left,up,ul)))&255;}
   }return out;
 }
 function referenceBytes(name){
   const base=d.refs[name].slice("data:image/png;base64,".length),s=atob(base),out=new Uint8Array(s.length);
   for(let i=0;i<s.length;i++)out[i]=s.charCodeAt(i);return out.buffer;
 }
 async function restoreExact(display){
   const result=new Uint8Array(display);
   if(!origin)return result;
   let exact,normalized;
   if(origin.ref){
     exact=await straightRGBA(referenceBytes(origin.ref));
     tc.clearRect(0,0,w,h);tc.drawImage(refs.get(origin.ref),0,0);normalized=tc.getImageData(0,0,w,h).data;
   }else{exact=origin.exact;normalized=origin.normalized;}
   // Canvas stores premultiplied color internally. Preserve the seeded
   // straight RGBA at EVERY pixel whose displayed value was not changed;
   // a round trip cannot silently recolor unpainted antialiased edges.
   for(let i=0;i<result.length;i+=4){
     if(display[i]===normalized[i]&&display[i+1]===normalized[i+1]&&display[i+2]===normalized[i+2]&&display[i+3]===normalized[i+3]){
       result[i]=exact[i];result[i+1]=exact[i+1];result[i+2]=exact[i+2];result[i+3]=exact[i+3];}
   }return result;
 }
 const crcTable=Uint32Array.from({length:256},(_,n)=>{for(let i=0;i<8;i++)n=n&1?(n>>>1)^0xedb88320:n>>>1;return n>>>0;});
 function chunk(name,data){
   const out=new Uint8Array(12+data.length),v=new DataView(out.buffer);v.setUint32(0,data.length);
   for(let i=0;i<4;i++)out[4+i]=name.charCodeAt(i);out.set(data,8);let crc=0xffffffff;
   for(let i=4;i<8+data.length;i++)crc=(crc>>>8)^crcTable[(crc^out[i])&255];
   v.setUint32(8+data.length,(crc^0xffffffff)>>>0);return out;
 }
 async function nativePNG(rgba){
   const stride=w*4,raw=new Uint8Array((stride+1)*h);
   for(let y=0;y<h;y++)raw.set(rgba.subarray(y*stride,(y+1)*stride),y*(stride+1)+1);
   const compressed=await streamBytes(new Blob([raw]).stream().pipeThrough(new CompressionStream("deflate")),32*1024*1024-57);
   const header=new Uint8Array(13),v=new DataView(header.buffer);v.setUint32(0,w);v.setUint32(4,h);header[8]=8;header[9]=6;
   return new Blob([new Uint8Array([137,80,78,71,13,10,26,10]),chunk("IHDR",header),chunk("IDAT",compressed),chunk("IEND",new Uint8Array())],{type:"image/png"});
 }
 async function reopen(){
   if(!ready||busy||stroke)return;
   const input=el("reopen"),file=input.files?.[0];input.value="";
   if(!file)return;
   busy=true;toggle();let url=null;
   try{
     if(file.size>32*1024*1024)throw Error("Draft PNG exceeds the 32 MiB local file limit.");
     const bytes=await file.arrayBuffer();const exact=await straightRGBA(bytes);
     // Decode the exact validated bytes, not a second read of an input file.
     const blob=new Blob([bytes],{type:"image/png"});url=URL.createObjectURL(blob);
     const im=await load(url,true);
     remember(state());ctx.clearRect(0,0,w,h);ctx.drawImage(im,0,0);origin={exact,normalized:snapshot().data};selection=null;guides();
     note("Reopened a local registered PNG. The previous artwork is available through Undo; no source file was changed.");
   }catch(e){note(e.message,true);}finally{if(url)URL.revokeObjectURL(url);busy=false;toggle();}
 }
 // Integer translation or axis reflection of visible hard-selected native pixels only.
 // Transparent destination required; overlap is safe for a move because
 // the entire old raster is frozen before any write. The exact straight
 // bytes, including low-alpha color, travel with the copied ink.
 function shiftSettings(){
   const action=el("shift-mode").value;
   if(action==="flip-x"||action==="flip-y")return {gate:selection,dx:0,dy:0,duplicate:false,flip:action};
   const xs=el("shift-x").value,ys=el("shift-y").value,dx=Number(xs),dy=Number(ys);
   if(!xs.trim()||!ys.trim()||!Number.isSafeInteger(dx)||!Number.isSafeInteger(dy)||
      Math.abs(dx)>=w||Math.abs(dy)>=h||(!dx&&!dy))throw Error("Enter a nonzero whole-pixel offset smaller than the native canvas.");
   return {gate:selection,dx,dy,duplicate:action==="duplicate",flip:null};
 }
 function cancelShift(){if(!ready||busy||stroke||!shiftPreview)return;shiftPreview=null;selectionGuides();toggle();note("Canceled selection transform; artwork and history unchanged.");}
 function previewShift(){
   if(!ready||busy||stroke||!selection||selection.material||el("lock-alpha").checked)return;
   try{shiftPreview=shiftSettings();selectionGuides();toggle();note(shiftPreview.flip?"Mint outline and midline preview reflection geometry only. Apply checks occupied ink and registration.":"Mint outline previews destination bounds only. Apply checks occupied pixels, registration and canvas edges.");}
   catch(e){shiftPreview=null;selectionGuides();toggle();note(e.message,true);}
 }
 async function applyShift(){
   if(!ready||busy||stroke||!shiftPreview||shiftPreview.gate!==selection||selection.material||el("lock-alpha").checked)return;
   const {gate,dx,dy,duplicate,flip}=shiftPreview,old=state(),[l,t,r,b]=gate;
   busy=true;toggle();
   try{
     const exact=await restoreExact(old.image.data),result=new Uint8Array(exact);
     const selected=(x,y)=>x>=l&&x<r&&y>=t&&y<b&&(!gate.mask||gate.mask[y*w+x]);
     const targetX=x=>flip==="flip-x"?l+r-1-x:x+dx;
     const targetY=y=>flip==="flip-y"?t+b-1-y:y+dy;
     let count=0;
     for(let y=t;y<b;y++)for(let x=l;x<r;x++){
       const p=(y*w+x)*4;if(!selected(x,y)||!exact[p+3])continue;
       const xx=targetX(x),yy=targetY(y),q=(yy*w+xx)*4;
       if(xx<0||xx>=w||yy<0||yy>=h)throw Error("Translation would clip visible ink outside the native canvas.");
       if(exact[q+3]&&(duplicate||!selected(xx,yy)))throw Error("Destination overlaps existing ink. Choose a clear destination.");
       if(!duplicate)result.fill(0,p,p+4);
       count++;
     }
     if(!count)throw Error("The selection contains no visible ink.");
     for(let y=t;y<b;y++)for(let x=l;x<r;x++){
       const p=(y*w+x)*4;
       if(selected(x,y)&&exact[p+3])result.set(exact.subarray(p,p+4),(targetY(y)*w+targetX(x))*4);
     }
     for(const pin of d.pins){const [x,y]=pin.point;
       for(let yy=y-1;yy<=y+1;yy++)for(let xx=x-1;xx<=x+1;xx++){
         const p=(yy*w+xx)*4+3;
         if(exact[p]>=128&&result[p]<128)throw Error((flip?"Reflection":"Translation")+" would damage registration pin "+pin.id+".");
       }
     }
     if(flip&&result.every((byte,i)=>byte===exact[i]))throw Error("Reflection would leave the selected ink unchanged.");
     const im=ctx.createImageData(w,h);im.data.set(result);
     ctx.putImageData(im,0,0);const normalized=snapshot().data;
     remember(old);origin={exact:result,normalized};selection=null;selectionGuides();
     note((flip?"Reflected ":duplicate?"Duplicated ":"Moved ")+count+" visible native pixels. Selection cleared; Undo restores the previous artwork.");
   }catch(e){note(e.message,true);}finally{busy=false;toggle();}
 }
 async function download(draft=false){
   if(!ready||busy||stroke||!changed)return;
   busy=true;toggle();
   try{
     const display=snapshot().data,rgba=await restoreExact(display);
     if(!draft)validate(rgba,display);
     const blob=await nativePNG(rgba);
     if(blob.size>32*1024*1024)throw Error("Candidate PNG exceeds the 32 MiB local file limit.");
     const filename=draft?d.entry.slot+"-draft.png":d.entry.candidate;
     const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
     note(draft?"Downloaded work-in-progress "+filename+". Reopen it later and finish registration; it is not a reviewed candidate.":"Downloaded "+filename+". Move it to a separate drawings folder, then run the guarded project cel plan. No project edit applied.");
   }catch(e){note(e.message,true);}finally{busy=false;toggle();}
 }
 for(let i=0;i<PALETTE_LIMIT;i++)el("palette-"+i).addEventListener("click",()=>{
   if(!paletteReady()||!palette[i])return;el("color").value=palette[i];togglePalette();paletteNote("Ink selected: "+palette[i]+".");
 });
 el("color").addEventListener("input",togglePalette);
 el("color").addEventListener("change",togglePalette);
 el("palette-capture").addEventListener("click",()=>{
   if(!paletteReady())return;
   try{
     const color=paletteColor(el("color").value);if(palette.includes(color))return;
     palette=mergePalette(palette,[color]);togglePalette();paletteNote("Captured "+color+".");
   }catch(e){paletteNote(e.message);}
 });
 el("palette-remove").addEventListener("click",()=>{
   if(!paletteReady())return;
   const ink=el("color").value.toLowerCase();if(!palette.includes(ink))return;
   palette=palette.filter(color=>color!==ink);togglePalette();paletteNote("Removed "+ink+" from palette; current ink unchanged.");
 });
 el("palette-save").addEventListener("click",()=>{
   if(!paletteReady()||!palette.length)return;
   const blob=new Blob([encodePalette(palette)],{type:"application/json"}),url=URL.createObjectURL(blob),a=document.createElement("a");
   a.href=url;a.download="animei-palette.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
   paletteNote("Downloaded Animei palette JSON. Import it in another registered cel.");
 });
 el("palette-load").addEventListener("change",async()=>{
   const input=el("palette-load"),file=input.files?.[0];input.value="";
   if(!paletteReady()||!file)return;
   busy=true;toggle();
   try{
     if(!Number.isFinite(file.size)||file.size<=0||file.size>PALETTE_BYTES)throw Error("Choose a palette JSON file no larger than 2 KiB.");
     const incoming=parsePalette(new Uint8Array(await file.arrayBuffer())),merged=mergePalette(palette,incoming);
     const added=merged.length-palette.length;palette=merged;
     paletteNote("Imported "+added+" new swatches. Existing colors and current ink unchanged.");
   }catch(e){paletteNote(e.message);}finally{busy=false;toggle();}
 });
 el("title").textContent=d.entry.layer+" · draw native cel";
 el("summary").textContent=d.shot+" · project ["+d.project_interval.join(", ")+") · source ["+d.source_interval.join(", ")+") · "+w+" × "+h+" local pixels";
 el("identity").textContent="Prepared handoff "+d.handoff_sha256+" · candidate "+d.entry.candidate;
 for(const pin of d.pins){const li=document.createElement("li");li.textContent=pin.id+" · "+pin.point.join(", ");el("pin-list").append(li);}
 if(typeof d.context==="string"&&d.context.startsWith("data:image/png;base64,"))el("context").src=d.context;
 for(const k of ["brush","eraser","fill","pick","marquee","lasso","material","pan"])el(k).addEventListener("click",()=>select(k));
 for(const k of ["current","previous","following","blank"])el("seed-"+k).addEventListener("click",()=>seed(k));
 for(const k of ["previous","following","pin-guides"])el(k).addEventListener("change",guides);
 el("lock-alpha").addEventListener("change",()=>{if(shiftPreview)cancelShift();toggle();});
 el("straight").addEventListener("change",toggle);
 el("ink-reserve").addEventListener("change",toggle);
 el("ink-cutoff").addEventListener("input",()=>el("ink-cutoff-label").textContent=el("ink-cutoff").value+" / 255");
 el("material-feather").addEventListener("input",()=>el("material-feather-label").textContent=el("material-feather").value+" / 32");
 el("material-tolerance").addEventListener("input",()=>el("material-tolerance-label").textContent=el("material-tolerance").value+" / 64");
 // Zoom, mirror and rotation are display-only. The rotation shell's
 // layout uses the actual projected bounds so every corner remains
 // reachable by the existing visual Hand/scroll controls. Fit follows
 // the rotated footprint; Native stays one local pixel per CSS pixel.
 function viewCenter(){const v=scroll.getBoundingClientRect();return [v.left+scroll.clientLeft+scroll.clientWidth/2,v.top+scroll.clientTop+scroll.clientHeight/2];}
 function preserveView(change){
   const g=viewGeometry(),[x,y]=viewCenter();
   const [u,v]=g.sx>0&&g.sy>0?nativeAt(x,y,g):[w/2,h/2];
   change();
   const [nx,ny]=screenAt(Math.max(0,Math.min(w,u)),Math.max(0,Math.min(h,v))),[cx,cy]=viewCenter();
   scroll.scrollLeft+=nx-cx;scroll.scrollTop+=ny-cy;
 }
 function layoutView(){
   stage.className="stage"+(zoom?" "+zoom:"");
   shell.dataset.rotated=String(angle!==0);stage.dataset.angle=String(angle);
   if(!angle){shell.style.width="";shell.style.height="";shell.style.aspectRatio="";stage.style.width="";return;}
   const rad=angle*Math.PI/180,c=Math.abs(Math.cos(rad)),s=Math.abs(Math.sin(rad));
   const bw=c*w+s*h,bh=s*w+c*h;
   shell.style.width=zoom==="zNative"?Math.ceil(bw)+"px":({z150:"150%",z200:"200%",z300:"300%"}[zoom]||"100%");
   shell.style.height=zoom==="zNative"?Math.ceil(bh)+"px":"";
   shell.style.aspectRatio=bw+" / "+bh;
   stage.style.width=zoom==="zNative"?w+"px":100*w/bw+"%";
   stage.style.setProperty("--view-angle",angle+"deg");
 }
 function zoomView(){
   const input=el("zoom");
   if(!ready||busy||stroke){input.value=zoom;return;}
   const next=["z150","z200","z300","zNative"].includes(input.value)?input.value:"";
   if(next===zoom)return;
   preserveView(()=>{zoom=next;input.value=zoom;layoutView();});
 }
 el("zoom").addEventListener("change",zoomView);
 function mirrorView(){
   if(!ready||busy||stroke)return;
   preserveView(()=>{mirrored=!mirrored;stage.dataset.mirrored=String(mirrored);el("mirror").setAttribute("aria-pressed",String(mirrored));});
 }
 el("mirror").addEventListener("click",mirrorView);
 function rotateView(delta){
   if(!ready||busy||stroke)return;
   const next=delta===0?0:((angle+delta+180+360)%360)-180;
   if(next===angle)return;
   preserveView(()=>{angle=next;layoutView();});
   el("rotation-angle").textContent=angle+"°";el("rotate-reset").setAttribute("aria-label","Reset canvas rotation, currently "+angle+" degrees");toggle();
 }
 el("rotate-left").addEventListener("click",()=>rotateView(-15));
 el("rotate-right").addEventListener("click",()=>rotateView(15));
 el("rotate-reset").addEventListener("click",()=>rotateView(0));
 for(const k of ["size","opacity","hardness","tolerance","stabilizer"])el(k).addEventListener("input",()=>el(k+"-label").textContent=el(k).value+((k==="size"||k==="stabilizer")?" px":k==="tolerance"?" / 64":"%"));
 art.addEventListener("pointerdown",begin);art.addEventListener("pointermove",move);
 art.addEventListener("pointerup",e=>end(e));art.addEventListener("pointercancel",e=>end(e,true));art.addEventListener("lostpointercapture",e=>end(e,true));
 el("clear-selection").addEventListener("click",clearSelection);
 for(const id of ["shift-x","shift-y","shift-mode"])el(id).addEventListener("input",()=>{cancelShift();toggle();});
 el("shift-preview").addEventListener("click",previewShift);
 el("shift-cancel").addEventListener("click",cancelShift);
 el("shift-apply").addEventListener("click",applyShift);
 el("undo").addEventListener("click",undoStep);el("redo").addEventListener("click",redoStep);el("download").addEventListener("click",()=>download());el("draft").addEventListener("click",()=>download(true));el("reopen").addEventListener("change",reopen);
 document.addEventListener("keydown",e=>{
   if(["INPUT","TEXTAREA","SELECT"].includes(e.target?.tagName))return;
   const key=e.key.toLowerCase();if((e.ctrlKey||e.metaKey)&&key==="z"){e.preventDefault();e.shiftKey?redoStep():undoStep();}
   else if((e.ctrlKey||e.metaKey)&&key==="y"){e.preventDefault();redoStep();}
   else if(!e.ctrlKey&&!e.metaKey&&!e.altKey&&["b","e","f","i","m","l","c","h"].includes(key))select({b:"brush",e:"eraser",f:"fill",i:"pick",m:"marquee",l:"lasso",c:"material",h:"pan"}[key]);
   else if(!e.ctrlKey&&!e.metaKey&&!e.altKey&&key==="v"){e.preventDefault();if(!e.repeat)mirrorView();}
   else if(!e.ctrlKey&&!e.metaKey&&!e.altKey&&(key==="["||key==="]")){e.preventDefault();if(!e.repeat)rotateView(key==="["?-15:15);}
   else if(key==="escape"){if(shiftPreview)cancelShift();else clearSelection();}
 });
 toggle();
 try{
   for(const [name,url] of Object.entries(d.refs))refs.set(name,await load(url));
   if(typeof CompressionStream!=="function"||typeof DecompressionStream!=="function")throw Error("PNG exact-pixel browser streams are unavailable; use the prepared ORA in a local painter instead.");
   ctx.drawImage(refs.get(roles.current),0,0);origin={ref:roles.current};ready=true;guides();toggle();note("Ready. Start with the editable current drawing or choose a different seed. Onion/pin guides are never exported.");
 }catch(e){note(e.message,true);}
})();
"""

BODY = """
<header><div class="badge">Animei / artist painter</div><h1 id="title">Registered cel</h1><p id="summary"></p><small id="identity" class="meta"></small></header>
<main class="grid"><section class="panel"><div class="toolbar" aria-label="Paint tools">
<button id="brush" aria-pressed="true">Brush · B</button><button id="eraser" aria-pressed="false">Eraser · E</button><button id="fill" aria-pressed="false">Region fill · F</button><button id="pick" aria-pressed="false">Pick color · I</button><button id="marquee" aria-pressed="false">Select rectangle · M</button><button id="lasso" aria-pressed="false">Freehand lasso · L</button><button id="material" aria-pressed="false">Sample material · C</button><button id="clear-selection" disabled>Clear selection</button><button id="pan" aria-pressed="false">Hand · H</button>
<label>Ink <input id="color" type="color" value="#263847"></label>
<button id="undo" disabled>Undo</button><button id="redo" disabled>Redo</button>
<label>Zoom <select id="zoom"><option value="">Fit width</option><option value="z150">150% of fit</option><option value="z200">200% of fit</option><option value="z300">300% of fit</option><option value="zNative">Native 1:1</option></select></label><button id="mirror" aria-pressed="false" disabled>Mirror view · V</button><div class="toolbar rotation-controls" role="group" aria-label="Canvas rotation"><button id="rotate-left" aria-label="Rotate canvas left 15 degrees" disabled>↶ 15° · [</button><button id="rotate-reset" aria-label="Reset canvas rotation, currently 0 degrees" disabled><span id="rotation-angle">0°</span> · Reset</button><button id="rotate-right" aria-label="Rotate canvas right 15 degrees" disabled>↷ 15° · ]</button></div></div>
<div class="stage-scroll" id="stage-scroll" tabindex="0" aria-label="Artwork viewport"><div class="rotation-shell" id="rotation-shell"><div class="stage" id="stage" data-angle="0"><canvas id="art" aria-label="Editable native drawing"></canvas><canvas id="onion" class="overlay" aria-hidden="true"></canvas><canvas id="pins" class="overlay" aria-hidden="true"></canvas><div id="stabilizer-guide" aria-hidden="true" hidden><span id="brush-center"></span></div></div></div></div>
<small class="muted">Hand: drag to pan the zoomed canvas. Native 1:1 shows one image pixel per CSS pixel. Mirror and 15° rotation change only the display. Rotate to a comfortable stroke angle; reset any time. Pointer actions still edit corresponding native pixels. Selection and artwork stay fixed.</small>
<p id="selection-status" class="muted" role="status">Selection off · entire cel</p>
<details><summary>Transform selected ink</summary>
<p class="muted">Rectangle or lasso, silhouette lock off. Move/duplicate with native integer offsets (right/down positive), or flip inside the selection’s native bounding box. Independent of display angle or mirror. Only visible ink moves; occupied destination, clipping and registration damage are rejected.</p>
<div class="toolbar"><label>X <input id="shift-x" aria-label="Native X offset" type="number" step="1" value="1" style="width:85px" disabled></label><label>Y <input id="shift-y" aria-label="Native Y offset" type="number" step="1" value="0" style="width:85px" disabled></label><label>Action <select id="shift-mode" disabled><option value="move">Move ink</option><option value="duplicate">Duplicate ink</option><option value="flip-x">Flip horizontally</option><option value="flip-y">Flip vertically</option></select></label></div>
<div class="toolbar"><button id="shift-preview" disabled>Preview bounds</button><button id="shift-apply" disabled>Apply transform</button><button id="shift-cancel" disabled>Cancel</button></div></details>
<div class="toolbar"><span id="history" class="muted"></span><button id="draft" disabled>Save draft PNG</button><button class="primary" id="download" disabled>Download candidate PNG</button></div>
<p id="status" class="notice" role="status" aria-live="polite">Loading local native drawings…</p>
<p class="muted">Temporary session, no automatic save. Exact seeded straight RGBA is retained where displayed pixels remain unchanged. Save a draft PNG to reopen and continue painting, or download a validated candidate before closing. Paint and erase only the active raster; guides and original source remain separate. Translucent opacity applies once per entire stroke: repeated pointer samples do not repeatedly darken the stroke interior.</p></section>
<aside class="panel"><h2>Brush &amp; guides</h2>
<div class="palette-card"><h3>Ink palette</h3><small id="palette-count">0 / 12 swatches</small><div class="palette-grid" role="group" aria-label="Saved ink swatches"><button id="palette-0" aria-pressed="false" hidden disabled></button><button id="palette-1" aria-pressed="false" hidden disabled></button><button id="palette-2" aria-pressed="false" hidden disabled></button><button id="palette-3" aria-pressed="false" hidden disabled></button><button id="palette-4" aria-pressed="false" hidden disabled></button><button id="palette-5" aria-pressed="false" hidden disabled></button><button id="palette-6" aria-pressed="false" hidden disabled></button><button id="palette-7" aria-pressed="false" hidden disabled></button><button id="palette-8" aria-pressed="false" hidden disabled></button><button id="palette-9" aria-pressed="false" hidden disabled></button><button id="palette-10" aria-pressed="false" hidden disabled></button><button id="palette-11" aria-pressed="false" hidden disabled></button></div>
<div class="toolbar palette-actions"><button id="palette-capture" disabled>Capture current ink</button><button id="palette-remove" disabled>Remove current ink</button><button id="palette-save" disabled>Export palette JSON</button></div>
<label class="field">Import palette JSON (merge) <input id="palette-load" type="file" accept=".json,application/json" disabled></label>
<small id="palette-status" role="status" aria-live="polite">Capture favorite ink colors or import a saved palette. Palette changes never edit artwork.</small></div>
<label class="field">Width <span id="size-label">8 px</span><input id="size" type="range" min="1" max="96" value="8"></label>
<label class="field">Opacity <span id="opacity-label">100%</span><input id="opacity" type="range" min="1" max="100" value="100"></label>
<label class="field">Tip hardness <span id="hardness-label">100%</span><input id="hardness" type="range" min="0" max="100" value="100"></label>
<small>Lower hardness for soft, graduated light and shadow. 100% keeps crisp ink. Brush and eraser use the same tip; region fill does not.</small>
<p><label><input id="straight" type="checkbox"> Straight stroke</label></p>
<small>Drag to preview a straight segment; release to ink or erase once. Width and pressure are fixed at contact. Uses the same opacity, softness, silhouette and selection protections as freehand. Stabilizer pauses while straight mode is enabled.</small>
<label class="field">Stroke stabilizer <span id="stabilizer-label">0 px</span><input id="stabilizer" type="range" min="0" max="48" value="0"></label>
<small>Native-pixel trailing brush for steadier contours. 0 keeps direct ink; try 4–12 px at native scale. A small ring shows the actual brush center; the pointer pulls it outside the chosen radius. Stop when the ring reaches the desired endpoint, then lift to finish without a sudden tail. Works with brush and eraser; does not affect selection or fill.</small>
<p><label><input id="lock-alpha" type="checkbox"> Lock silhouette (recolor visible ink only)</label></p>
<label class="field">Tonal glaze <select id="glaze" disabled><option value="normal" selected>Normal color</option><option value="multiply">Multiply · shadow</option><option value="screen">Screen · reflected light</option></select></label>
<small>Enabled for the locked brush and region fill only. Multiply deepens existing tones without lightening dark ink; Screen lifts color without darkening it. Use a low opacity and select a local region. Unlocking the brush or choosing eraser pauses glaze; no alpha or selection behavior changes.</small>
<p><label><input id="ink-reserve" type="checkbox" disabled> Reserve dark ink during glazing</label></p>
<label class="field">Dark ink cutoff <span id="ink-cutoff-label">80 / 255</span><input id="ink-cutoff" type="range" min="32" max="160" value="80" disabled></label>
<small>Optional value protection for locked brush and region fill: colors at or below the cutoff stay untouched; the next 32 values receive a smooth partial glaze. Choose the cutoff to suit the cel. It preserves dark fills too, not just lines. For intentional ink recoloring, turn it off. The setting is inactive for unlocked brush or eraser.</small>
<label class="field">Region fill tolerance <span id="tolerance-label">0 / 64</span><input id="tolerance" type="range" min="0" max="64" value="0"></label>
<small>Region fill recolors contiguous similar visible pixels, keeps alpha, and never paints transparent background. Lock silhouette also protects α during brush strokes; turn it off to erase. Drag a rectangle or trace a closed freehand lasso, then choose brush, eraser or fill to work only inside its hard pixel boundary. A lasso closes on release and retains the previous selection if the contour is empty or exceeds 512 points. Clear selection with Escape or its button. Whole-image seed and reopen clear the selection; undo and redo affect artwork only.</small>
<label class="field">Material RGB tolerance <span id="material-tolerance-label">12 / 64</span><input id="material-tolerance" type="range" min="0" max="64" value="12" disabled></label>
<label class="field">Material feather <span id="material-feather-label">0 / 32</span><input id="material-feather" type="range" min="0" max="32" value="0" disabled></label>
<small>Feather the color range inside its RGB tolerance (0 keeps the exact hard gate). Matching colors near the tolerance limit get gradually less brush, fill or eraser coverage, never outside the existing selection. If feather exceeds tolerance, the effective feather is clamped to tolerance. Clear the selection to widen it deliberately.</small>
<small>Choose Sample material, set tolerance, and click the visible color you want to isolate. All similar visible pixels are selected, including separate shapes, but only within any existing selection. The gold contour is a guide, not artwork. Switch to brush, fill or eraser after sampling. The mask is frozen until you change/clear the selection; a new tolerance applies on your next sample.</small>
<p><label><input id="pressure" type="checkbox" checked> Pen pressure when available</label></p>
<p><label><input id="previous" type="checkbox" checked> Previous onion (blue)</label></p>
<p><label><input id="following" type="checkbox" checked> Following onion (pink)</label></p>
<p><label><input id="pin-guides" type="checkbox" checked> Registration crosshairs</label></p>
<ul id="pin-list"></ul>
<h3>Start from a drawing</h3><div class="toolbar"><button id="seed-current" disabled>Current</button><button id="seed-previous" disabled>Previous</button><button id="seed-following" disabled>Following</button><button id="seed-blank" disabled>Blank</button></div>
<small>Seeding replaces editable pixels, but can be undone. Existing cels are references, not automatically approved new artwork.</small><label class="field">Reopen registered RGBA8 PNG <input id="reopen" type="file" accept="image/png" disabled></label>
<h3>Prepared project context</h3><img id="context" class="context" alt="Actual prepared surrounding project frames"><small>Archived source frames; preview of painted artwork in the scene requires the existing guarded project-cel plan.</small>
</aside></main>
"""


def _csp(script=None):
    def digest(s):
        return base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()
    js = "'none'" if script is None else "'sha256-" + digest(script) + "'"
    return ("default-src 'none'; script-src " + js + "; style-src 'sha256-" + digest(CSS) +
            "'; img-src data: blob:; connect-src 'none'; form-action 'none'; base-uri 'none'; object-src 'none'")


def _head(title, script=None):
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="' + html.escape(_csp(script), quote=True) + '">'
            "<title>" + html.escape(title) + "</title><style>" + CSS + "</style></head><body>")


def page(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (_head("Animei native cel painter", SCRIPT) + BODY +
            '<script type="application/json" id="painter-data">' + payload + "</script><script>" + SCRIPT +
            "</script></body></html>")


def index_page(entries, hand, shot, interval):
    links = "".join('<a class="track" href="' + html.escape(e["file"], quote=True) + '">' +
                    html.escape(e["layer"]) + " · " + html.escape(e["candidate"]) + " · " +
                    " × ".join(map(str, e["size"])) + " pixels</a>" for e in entries)
    return (_head("Animei native painter tracks") +
            '<header><div class="badge">Animei / artist painter</div><h1>Paint registered cels</h1><p>' +
            html.escape(shot) + " · project [" + ", ".join(map(str, interval)) +
            ")</p><small class=\"meta\">Handoff " + hand + "</small></header><main>" +
            "<p>Open each drawing, paint with native local coordinates, and download its numbered transparent PNG. "
            "Place all numbered PNGs in a separate drawings folder. Download each before returning to this index; "
            "there is no automatic save or project mutation.</p>" + links +
            "<p>Run the existing project-cel plan to inspect the actual composed result before explicit approval.</p></main></body></html>")
