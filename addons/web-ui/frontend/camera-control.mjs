/** Camera-only adapter for the fingerprinted GNS3 3.1 web release.
 * No project API calls or node/link/drawing writes. The Angular camera service
 * remains authoritative; its normal scale event still redraws/anchors the grid.
 */
const MIN=.01, MAX=5;
export function zoomAt(t,k,c) {
  if (![t.x,t.y,t.k,k,c.x,c.y].every(Number.isFinite) || t.k<=0 || k<=0) return {...t};
  k=Math.min(MAX,Math.max(MIN,k));
  return {x:c.x-(c.x-t.x)*k/t.k,y:c.y-(c.y-t.y)*k/t.k,k};
}
export function fitBounds(b,v,padding=32) {
  if (!b || !v || ![b.x,b.y,b.width,b.height,v.x,v.y,v.width,v.height].every(Number.isFinite)) return null;
  if (b.width<0 || b.height<0 || (b.width===0&&b.height===0) || v.width<=padding*2 || v.height<=padding*2) return null;
  const k=Math.min(MAX,Math.max(MIN,Math.min((v.width-padding*2)/Math.max(b.width,1),(v.height-padding*2)/Math.max(b.height,1))));
  return {x:v.x+v.width/2-(b.x+b.width/2)*k,y:v.y+v.height/2-(b.y+b.height/2)*k,k};
}
export function intersect(a,b) {
  const x=Math.max(a.x,b.x),y=Math.max(a.y,b.y);
  const right=Math.min(a.x+a.width,b.x+b.width),bottom=Math.min(a.y+a.height,b.y+b.height);
  return right>x&&bottom>y?{x,y,width:right-x,height:bottom-y}:null;
}
export function unobscured(v,overlay) {
  const cut=intersect(v,overlay);if(!cut)return v;
  const candidates=[
    {x:v.x,y:v.y,width:cut.x-v.x,height:v.height},
    {x:cut.x+cut.width,y:v.y,width:v.x+v.width-cut.x-cut.width,height:v.height},
    {x:v.x,y:v.y,width:v.width,height:cut.y-v.y},
    {x:v.x,y:cut.y+cut.height,width:v.width,height:v.y+v.height-cut.y-cut.height},
  ].filter(r=>r.width>64&&r.height>64);
  return candidates.sort((a,b)=>b.width*b.height-a.width*a.height)[0]||v;
}
const state={service:null,pending:null,frame:null,installed:false,initial:null,autoClick:null,opening:null};
const rect=r=>({x:r.left,y:r.top,width:r.width,height:r.height});
function activeSvg(){return document.querySelector('app-d3-map svg#map');}
function point(svg,x,y){
  const matrix=svg.getScreenCTM();if(!matrix)return null;
  const p=svg.createSVGPoint();p.x=x;p.y=y;return p.matrixTransform(matrix.inverse());
}
function visible(svg) {
  let v=intersect(rect(svg.getBoundingClientRect()),{x:0,y:0,width:document.documentElement.clientWidth,height:document.documentElement.clientHeight});
  for(let p=svg.parentElement;p&&v;p=p.parentElement){
    const style=getComputedStyle(p),r=p.getBoundingClientRect();
    const clipX=/(auto|scroll|hidden|clip)/.test(style.overflowX),clipY=/(auto|scroll|hidden|clip)/.test(style.overflowY);
    if(clipX||clipY){
      const box={x:clipX?r.left+p.clientLeft:v.x,y:clipY?r.top+p.clientTop:v.y,width:clipX?p.clientWidth:v.width,height:clipY?p.clientHeight:v.height};
      v=intersect(v,box);
    }
  }
  if(!v)return null;
  // These are fixed overlays, not clipping ancestors of the SVG.
  const top=document.querySelector('#project-titlebar')?.getBoundingClientRect();
  const side=document.querySelector('#project-toolbar')?.getBoundingClientRect();
  if(top?.height&&top.bottom>v.y)v=intersect(v,{x:v.x,y:top.bottom,width:v.width,height:Math.max(0,v.y+v.height-top.bottom)});
  if(v&&side?.width&&side.right>v.x)v=intersect(v,{x:side.right,y:v.y,width:Math.max(0,v.x+v.width-side.right),height:v.height});
  if(!v)return null;
  for(const panel of document.querySelectorAll('.topology-inspector')){
    const r=panel.getBoundingClientRect();
    if(r.width&&r.height&&getComputedStyle(panel).visibility!=='hidden')v=unobscured(v,rect(r));
  }
  const a=point(svg,v.x,v.y),b=point(svg,v.x+v.width,v.y+v.height);
  return a&&b?{local:{x:a.x,y:a.y,width:b.x-a.x,height:b.y-a.y},client:v}:null;
}
function transform(context){const o=context.getZeroZeroTransformationPoint();const t=context.transformation;return {x:o.x+t.x,y:o.y+t.y,k:t.k};}
function writeTransform(svg,context){
  const t=transform(context),canvas=svg.querySelector('g.canvas');
  if(canvas)canvas.setAttribute('transform',`translate(${t.x}, ${t.y}) scale(${t.k})`);
  syncPan(svg,context);
}
function syncPan(svg,context){
  // Preserve D3's Transform prototype (invert/apply/rescale methods).
  // D3 initializes __zoom when pan mode is activated; update it BEFORE its
  // mousedown handler reads it, not after the start event has cached it.
  const old=svg.__zoom;if(!old)return;
  svg.__zoom=Object.assign(Object.create(Object.getPrototypeOf(old)),context.transformation);
}
export function bind(service){
  state.service=service;
  if(typeof document!=='undefined'&&!state.installed){
    state.installed=true;
    document.addEventListener('mousedown',e=>{
      const svg=activeSvg();if(svg&&svg.contains(e.target)&&state.service)syncPan(svg,state.service.context);
    },true);
    document.addEventListener('pointerdown',cancelInitialFit,true);
    document.addEventListener('wheel',cancelInitialFit,{capture:true,passive:true});
    document.addEventListener('keydown',cancelInitialFit,true);
    let scheduled=false;
    new MutationObserver(()=>{if(!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;ensureButton();maybeInitialFit();});}}).observe(document.documentElement,{childList:true,subtree:true});
    ensureButton();
  }
}
export function anchor(context,newScale){
  const svg=activeSvg(),v=svg&&visible(svg),old=transform(context);
  if(!v)return Number.isFinite(newScale)&&newScale>0?Math.min(MAX,Math.max(MIN,newScale)):old.k;
  const c={x:v.local.x+v.local.width/2,y:v.local.y+v.local.height/2};
  const next=zoomAt(old,newScale,c),origin=context.getZeroZeroTransformationPoint();
  if(!(old.k>0))return next.k;
  state.pending={svg,context,world:{x:(c.x-old.x)/old.k,y:(c.y-old.y)/old.k},client:{x:v.client.x+v.client.width/2,y:v.client.y+v.client.height/2}};
  context.transformation.x=next.x-origin.x;context.transformation.y=next.y-origin.y;
  return next.k;
}
export function afterScale(){
  if(state.frame!==null)return;
  // The native scale emitter queued its resize first. Correct any browser
  // scroll clamping caused by that resize using the original screen anchor.
  state.frame=requestAnimationFrame(()=>{
    state.frame=null;const p=state.pending;state.pending=null;
    if(!p||!p.svg.isConnected||activeSvg()!==p.svg)return;
    // Scrollbars and a dismissed inspector can change the visible viewport
    // during Angular's redraw. Preserve the map point at its NEW midpoint.
    const v=visible(p.svg);
    const c=v?{x:v.local.x+v.local.width/2,y:v.local.y+v.local.height/2}:point(p.svg,p.client.x,p.client.y);if(!c)return;
    const origin=p.context.getZeroZeroTransformationPoint(),t=p.context.transformation;
    t.x=c.x-origin.x-p.world.x*t.k;t.y=c.y-origin.y-p.world.y*t.k;
    writeTransform(p.svg,p.context);
    // Native grid positioning reads the same context on the next normal draw.
    // Update pattern x/y immediately for the corrected post-resize translation.
    const view=transform(p.context);
    for(const pattern of p.svg.querySelectorAll('pattern#gridNode,pattern#gridDrawing')){
      const w=Number(pattern.getAttribute('width')),h=Number(pattern.getAttribute('height'));
      if(w>0)pattern.setAttribute('x',String((view.x%w+w)%w));
      if(h>0)pattern.setAttribute('y',String((view.y%h+h)%h));
    }
  });
}
function fit(){
  const svg=activeSvg(),service=state.service,v=svg&&visible(svg),canvas=svg?.querySelector('g.canvas');
  if(!v||!canvas||!service)return !v?"no-viewport":!canvas?"no-canvas":"no-service";
  let box;try{box=canvas.getBBox();}catch{return "no-bounds";}
  const next=fitBounds(box,v.local);if(!next)return "invalid-bounds";
  const context=service.context,origin=context.getZeroZeroTransformationPoint();
  context.transformation.x=next.x-origin.x;context.transformation.y=next.y-origin.y;context.transformation.k=next.k;
  service.setScale(next.k);return "fit-applied";
}
function ensureViewportStyle(){
  if(document.getElementById('csn-camera-viewport'))return;
  const style=document.createElement('style');style.id='csn-camera-viewport';
  // Pan navigates the SVG camera, so the document must not grow with it.
  // Keep selection mode's native document scrolling unchanged.
  style.textContent='.project-map.pan-mode{width:100%;height:100dvh;overflow:hidden}app-d3-map svg#map:not([data-csn-initial-view="ready"]) > g.canvas{visibility:hidden}';
  document.head.appendChild(style);
}
function ensureButton(){
  ensureViewportStyle();
  const reset=document.querySelector('#project-toolbar .reset-zoom-button');
  if(!reset||document.querySelector('#project-toolbar .fit-project-button'))return;
  // Cloning preserves the installed Material theme without cloning Angular
  // event listeners. No dependency on minified Angular component internals.
  const button=reset.cloneNode(true);button.classList.remove('reset-zoom-button');button.classList.add('fit-project-button');
  button.removeAttribute('aria-describedby');button.removeAttribute('id');button.type='button';
  button.setAttribute('aria-label','Hele project in beeld');button.setAttribute('title','Hele project in beeld');
  const icon=button.querySelector('mat-icon');if(icon)icon.textContent='fit_screen';
  let fitRequest=0;
  button.addEventListener('click',e=>{
    e.preventDefault();e.stopPropagation();const request=++fitRequest;
    const initial=state.autoClick;
    if(!initial)releaseInitialView();
    const pan=document.querySelector('#project-toolbar .pan-button');
    if(pan&&!pan.classList.contains('tool-active'))pan.click();
    button.dataset.cameraResult='fit-pending';
    // Native tool activation changes layout and wheel listeners. Measure only
    // after Angular has rendered that mode, with scrollbar-free dimensions.
    requestAnimationFrame(()=>requestAnimationFrame(()=>{
      if(request!==fitRequest||!button.isConnected)return;
      if(initial&&state.initial!==initial){button.dataset.initialCameraResult='cancelled';return;}
      button.dataset.cameraResult=fit();
      if(initial){
        const svg=activeSvg(),result=button.dataset.cameraResult;
        // setScale and afterScale queue their native render/correction first.
        // Reveal on the following frame, never the intermediate scale-1 view.
        requestAnimationFrame(()=>{
          if(state.initial!==initial||activeSvg()!==svg||!svg?.isConnected||!onProject(initial.projectId))return;
          releaseInitialView();button.dataset.initialCameraResult=result;
        });
      }
    }));
  });
  reset.parentElement.appendChild(button);
}

function onProject(projectId){return typeof location==='undefined'||location.pathname.endsWith('/project/'+projectId);}
export function beginInitialView(projectId){
  ensureViewportStyle();state.initial=null;state.opening={projectId,cancelled:false};
  const svg=activeSvg();if(svg)svg.dataset.csnInitialView='pending';
}
function releaseInitialView(){
  const svg=activeSvg();if(svg)svg.dataset.csnInitialView='ready';
  state.initial=null;
  if(state.opening)state.opening.cancelled=true;
}
// Called only by the initial project-load completion, never WS resync.
export function initialFit(projectId,expected){
  if(state.opening?.projectId===projectId&&state.opening.cancelled){releaseInitialView();return;}
  const request={projectId,expected,running:false,fontsReady:!document.fonts||document.fonts.status==='loaded'};
  state.initial=request;
  if(!request.fontsReady)document.fonts.ready.then(()=>{
    if(state.initial!==request)return;
    request.fontsReady=true;maybeInitialFit();
  });
  maybeInitialFit();
}
function cancelInitialFit(event){
  if(event.isTrusted&&(state.initial||state.opening&&onProject(state.opening.projectId)))releaseInitialView();
}
function maybeInitialFit(){
  const request=state.initial;
  if(!request||request.running||!request.fontsReady)return;
  request.running=true;
  requestAnimationFrame(()=>requestAnimationFrame(()=>{
    if(state.initial!==request)return;
    if(typeof location!=='undefined'&&!location.pathname.endsWith('/project/'+request.projectId)){
      state.initial=null;return;
    }
    const svg=activeSvg(),canvas=svg?.querySelector('g.canvas');
    const button=document.querySelector('#project-toolbar .fit-project-button');
    if(!svg?.isConnected||!canvas||!button||!state.service){request.running=false;return;}
    if(!request.expected.nodes&&!request.expected.links&&!request.expected.drawings){
      button.dataset.initialCameraResult='empty-project';releaseInitialView();return;
    }
    for(const [key,selector] of [['nodes','g.node'],['links','g.link'],['drawings','g.drawing']]){
      if(canvas.querySelectorAll(selector).length<request.expected[key]){request.running=false;return;}
    }
    let bounds;try{bounds=canvas.getBBox();}catch{request.running=false;return;}
    if((!bounds.width&&!bounds.height)||!visible(svg)){request.running=false;return;}
    button.dataset.initialCameraResult='pending';
    state.autoClick=request;
    try{button.click();}finally{state.autoClick=null;}
  }));
}

// Collaboration bridge: original camera functions above are unchanged.
export function viewTransform(view,viewport){
  if(!view||!viewport||![view.cx,view.cy,view.k,viewport.x,viewport.y,viewport.width,viewport.height].every(Number.isFinite)||view.k<MIN||view.k>MAX||viewport.width<=0||viewport.height<=0)return null;
  return {x:viewport.x+viewport.width/2-view.cx*view.k,y:viewport.y+viewport.height/2-view.cy*view.k,k:view.k};
}
export function viewFromTransform(t,viewport){
  if(!t||!viewport||![t.x,t.y,t.k,viewport.x,viewport.y,viewport.width,viewport.height].every(Number.isFinite)||t.k<=0)return null;
  return {cx:(viewport.x+viewport.width/2-t.x)/t.k,cy:(viewport.y+viewport.height/2-t.y)/t.k,k:t.k};
}
export function readView(){
  const svg=activeSvg(),service=state.service,v=svg&&visible(svg);
  return v&&service?viewFromTransform(transform(service.context),v.local):null;
}
export function writeView(view){
  const svg=activeSvg(),service=state.service,v=svg&&visible(svg),next=v&&viewTransform(view,v.local);
  if(!next||!service)return false;
  const context=service.context,origin=context.getZeroZeroTransformationPoint();
  // Set the authoritative context before invoking the existing scale emitter.
  context.transformation.x=next.x-origin.x;context.transformation.y=next.y-origin.y;context.transformation.k=next.k;
  service.setScale(next.k);
  // Retain the requested world point through the adapter's post-resize pass.
  state.pending={svg,context,world:{x:view.cx,y:view.cy},client:{x:v.client.x+v.client.width/2,y:v.client.y+v.client.height/2}};
  writeTransform(svg,context);
  return true;
}

// Read-only dimensions for presence overview, in canvas/world coordinates.
export function readViewport(){
  const svg=activeSvg(),service=state.service,v=svg&&visible(svg);
  if(!v||!service)return null;
  const view=viewFromTransform(transform(service.context),v.local);
  return view?{...view,w:v.local.width/view.k,h:v.local.height/view.k}:null;
}
