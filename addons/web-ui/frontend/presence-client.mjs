/** Presence-only UI adapter. Never writes nodes, drawings, links or configs. */
import {Collaboration} from './collaboration-ui.mjs';
import {Awareness,IDLE_MS,isActive} from './awareness.mjs';
export function groupSessions(sessions) {
  const users=new Map();
  for(const s of sessions){
    const row=users.get(s.user_id);
    if(row){row.tabs++;row.active ||= s.active;}
    else users.set(s.user_id,{...s,tabs:1});
  }
  return [...users.values()].sort((a,b)=>a.name.localeCompare(b.name));
}
export function screenPoint(m,p){return {x:m.a*p.x+m.c*p.y+m.e,y:m.b*p.x+m.d*p.y+m.f};}
export function canvasPoint(m,p){
  const det=m.a*m.d-m.b*m.c;if(!Number.isFinite(det)||Math.abs(det)<1e-12)return null;
  const x=p.x-m.e,y=p.y-m.f;
  return {x:(m.d*x-m.c*y)/det,y:(m.a*y-m.b*x)/det};
}
let current=null;
const STYLE=`
.csn-presence{display:flex;align-items:center;gap:6px;padding:0 8px;min-width:0;max-width:38vw}
.csn-presence-label{font:500 12px system-ui;white-space:nowrap;opacity:.75}
.csn-presence-people{display:flex;align-items:center;gap:4px;overflow:auto;padding:3px}
.csn-person{flex:0 0 28px;width:28px;height:28px;border-radius:50%;border:2px solid transparent;background:var(--person-color);color:white;font:700 11px system-ui;display:grid;place-items:center;cursor:default;padding:0}
.csn-person[data-self="true"]{outline:2px solid var(--person-color);outline-offset:1px;border-color:var(--mat-sys-surface,#fff)}
.csn-person[data-active="false"]{opacity:.5}
.csn-presence-state{font:11px system-ui;opacity:.75;white-space:nowrap}
.csn-cursor-layer{position:fixed;inset:0;pointer-events:none!important;z-index:900;overflow:hidden}
.csn-cursor{position:absolute;left:0;top:0;pointer-events:none;will-change:transform;transition:transform 65ms linear;display:none}
.csn-cursor svg{display:block;overflow:visible;filter:drop-shadow(0 1px 1px #0005)}
.csn-cursor-label{position:absolute;left:16px;top:18px;padding:3px 7px;border-radius:4px;background:var(--person-color);color:#fff;font:600 11px system-ui;white-space:nowrap;max-width:160px;overflow:hidden;text-overflow:ellipsis;box-shadow:0 1px 3px #0003}
@media(prefers-reduced-motion:reduce){.csn-cursor{transition:none}}
@media(max-width:700px){.csn-presence-label{display:none}.csn-presence{gap:3px;padding:0 3px;max-width:32vw}.csn-person{width:24px;height:24px;flex-basis:24px;font-size:10px}}
`;
function element(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;}

export function bind(owner,project){
  if(current?.owner===owner && current.project===project.project_id)return;
  current?.stop();
  current=new Presence(owner,project.project_id);
}
export function destroy(owner){if(current?.owner===owner){current.stop();current=null;}}

class Presence {
  constructor(owner,project){
    Object.assign(this,{owner,project,dead:false,ws:null,retry:0,sessions:[],self:null,cursors:new Map(),lastSend:0,pending:null,lastActivity:Date.now(),frame:0});
    if(!document.getElementById('csn-presence-style')){const style=element('style');style.id='csn-presence-style';style.textContent=STYLE;document.head.append(style);}
    this.bar=element('div','csn-presence');this.bar.setAttribute('role','group');this.bar.setAttribute('aria-label','Deelnemers in dit project');
    this.people=element('div','csn-presence-people');this.status=element('span','csn-presence-state','Verbinden…');this.bar.append(this.people,this.status);
    this.layer=element('div','csn-cursor-layer');this.layer.setAttribute('aria-hidden','true');
    this.collaboration=new Collaboration(this);
    this.awareness=new Awareness(this);
    this.activity=()=>this.recordActivity();
    for(const event of ['pointermove','pointerdown','keydown','wheel'])document.addEventListener(event,this.activity,{passive:true,capture:true});
    this.scheduleIdle();
    this.move=e=>this.onMove(e);
    this.leave=()=>{this.pending={x:null,y:null};this.flush();};
    this.visibility=()=>{if(document.hidden)this.leave();else this.recordActivity();this.ping();this.renderSoon();};
    this.resize=()=>{this.renderSoon();this.collaboration.schedulePublish();};
    this.pagehide=()=>this.stop();
    document.addEventListener('pointermove',this.move,{passive:true});
    document.addEventListener('visibilitychange',this.visibility);
    window.addEventListener('resize',this.resize,{passive:true});
    window.addEventListener('pagehide',this.pagehide);
    this.mountTimer=setInterval(()=>this.mount(),1000);this.mount();
    this.beat=setInterval(()=>this.ping(),10000);this.connect();
  }
  mount(){
    if(this.dead)return;
    const toolbar=document.querySelector('#project-titlebar .project-titlebar-actions');
    const host=toolbar || document.querySelector('.project-map');
    if(host&&!this.bar.isConnected){
      if(!toolbar)Object.assign(this.bar.style,{position:'fixed',top:'58px',right:'12px',zIndex:'15',background:'var(--mat-sys-surface,#fff)',padding:'4px 8px',borderRadius:'8px'});
      host.prepend(this.bar);
    }
    const svg=document.querySelector('app-d3-map svg#map'),canvas=svg?.querySelector('g.canvas');
    if(svg!==this.svg){
      this.svg?.removeEventListener('pointerleave',this.leave);this.svg=svg;svg?.addEventListener('pointerleave',this.leave);
    }
    if(canvas!==this.canvas){
      this.observer?.disconnect();this.canvas=canvas;
      if(canvas){this.observer=new MutationObserver(()=>this.renderSoon());this.observer.observe(canvas,{attributes:true,attributeFilter:['transform']});}
    }
    if(svg&&!this.layer.isConnected){document.querySelector('.project-map')?.append(this.layer);this.renderSoon();}
    this.collaboration?.mount();
  }
  connect(){
    if(this.dead)return;
    const url=new URL(`/v1/presence/${encodeURIComponent(this.project)}/ws`,location.origin);
    url.protocol=location.protocol==='https:'?'wss:':'ws:';
    this.status.textContent='Verbinden…';
    const ws=this.ws=new WebSocket(url);
    ws.onopen=()=>{
      const token=this.owner.controller.authToken;
      if(typeof token==='string' && token)ws.send(JSON.stringify({type:'auth',token}));
      else ws.close();
    };
    ws.onmessage=e=>{
      if(this.dead||ws!==this.ws)return;
      let data;try{data=JSON.parse(e.data);}catch{return;}
      if(data.type==='welcome'){this.self=data.id;this.retry=0;this.status.textContent='';this.ping();}
      if(data.type==='roster'){this.sessions=data.sessions.filter(s=>!s.console);this.drawPeople();}
      if(data.type==='cursor'){
        if(!this.sessions.some(s=>s.id===data.id))return;
        this.cursors.set(data.id,data);this.renderSoon();
      }
      this.collaboration.message(data);
    };
    ws.onerror=()=>{};
    ws.onclose=()=>{
      if(this.dead||ws!==this.ws)return;
      this.sessions=[];this.drawPeople();this.status.textContent='Opnieuw verbinden…';
      this.collaboration.disconnected();
      this.reconnect=setTimeout(()=>this.connect(),Math.min(30000,1000*2**Math.min(this.retry++,5)));
    };
  }
  send(data){if(this.ws?.readyState===WebSocket.OPEN)this.ws.send(JSON.stringify(data));}
  ping(){
    if(this.dead)return;
    this.send({type:'ping',active:isActive(this.lastActivity,Date.now(),document.hidden)});
  }
  recordActivity(){
    const wasActive=isActive(this.lastActivity,Date.now(),document.hidden);
    this.lastActivity=Date.now();if(!wasActive){this.ping();clearTimeout(this.activityPing);this.activityPing=setTimeout(()=>this.ping(),1100);}
  }
  scheduleIdle(){
    this.idleTimer=setTimeout(()=>{
      if(this.dead)return;
      if(!isActive(this.lastActivity,Date.now(),document.hidden))this.ping();
      this.scheduleIdle();
    },Math.max(1000,Date.now()-this.lastActivity>=IDLE_MS?IDLE_MS:IDLE_MS-(Date.now()-this.lastActivity)));
  }
  onMove(e){
    if(document.hidden||!this.canvas||!this.svg?.contains(e.target))return;
    const m=this.canvas.getScreenCTM();if(!m)return;
    const point=canvasPoint(m,{x:e.clientX,y:e.clientY});if(!point)return;
    this.pending=point;this.flush();
  }
  flush(){
    if(this.dead||!this.pending)return;
    const wait=70-(performance.now()-this.lastSend);
    if(wait>0){if(!this.sendTimer)this.sendTimer=setTimeout(()=>{this.sendTimer=null;this.flush();},wait);return;}
    this.send({type:'cursor',...this.pending});this.pending=null;this.lastSend=performance.now();
  }
  drawPeople(){
    const selfUser=this.sessions.find(s=>s.id===this.self)?.user_id;
    this.people.replaceChildren();
    for(const user of groupSessions(this.sessions)){
      const badge=element('button','csn-person',user.initials);badge.type='button';
      badge.style.setProperty('--person-color',user.color);badge.dataset.user=user.user_id;badge.dataset.active=String(user.active);badge.dataset.self=String(user.user_id===selfUser);
      const label=`${user.name}${user.user_id===selfUser?' (jij)':''} — ${user.active?'actief':'even afwezig'}${user.tabs>1?` · ${user.tabs} tabbladen`:''}`;
      badge.title=label;badge.setAttribute('aria-label',label);this.people.append(badge);
      badge.setAttribute('aria-haspopup','menu');badge.setAttribute('aria-expanded','false');badge.addEventListener('click',()=>this.collaboration.menuFor(user.user_id,badge));
    }
    const valid=new Set(this.sessions.map(s=>s.id));
    for(const [id,point] of this.cursors)if(!valid.has(id)){point.el?.remove();this.cursors.delete(id);}
    for(const child of this.layer.children)if(!valid.has(child.dataset.session))child.remove();
    this.bar.dataset.sessions=String(this.sessions.length);this.bar.dataset.users=String(groupSessions(this.sessions).length);
    this.collaboration.roster();
    this.awareness.roster();
    this.renderSoon();
  }
  renderSoon(){if(!this.dead&&!this.frame)this.frame=requestAnimationFrame(()=>{this.frame=0;this.render();});}
  render(){
    if(!this.canvas||!this.svg)return;
    const m=this.canvas.getScreenCTM();if(!m)return;
    const r=this.svg.getBoundingClientRect(),top=document.querySelector('#project-titlebar')?.getBoundingClientRect(),side=document.querySelector('#project-toolbar')?.getBoundingClientRect();
    const left=Math.max(0,r.left,side?.right||0),upper=Math.max(0,r.top,top?.bottom||0);
    this.layer.style.clipPath=`inset(${upper}px ${Math.max(0,innerWidth-r.right)}px ${Math.max(0,innerHeight-r.bottom)}px ${left}px)`;
    for(const [id,point] of this.cursors){
      const user=this.sessions.find(s=>s.id===id);if(!user||id===this.self)continue;
      let el=this.layer.querySelector(`.csn-cursor[data-session="${id}"]`);
      if(!el){
        el=element('div','csn-cursor');el.dataset.session=id;el.style.setProperty('--person-color',user.color);
        const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');icon.setAttribute('width','20');icon.setAttribute('height','24');icon.setAttribute('viewBox','0 0 20 24');
        const path=document.createElementNS(icon.namespaceURI,'path');path.setAttribute('d','M2 2 L2 20 L7 15 L11 23 L15 21 L11 13 L18 13 Z');path.setAttribute('fill',user.color);path.setAttribute('stroke','white');path.setAttribute('stroke-width','1.5');icon.append(path);
        el.append(icon,element('span','csn-cursor-label',user.name));this.layer.append(el);
      }
      if(point.x===null||document.hidden){el.style.display='none';continue;}
      const p=screenPoint(m,point);el.style.transform=`translate(${p.x}px,${p.y}px)`;el.style.display='block';
    }
    this.collaboration.render();
  }
  stop(){
    if(this.dead)return;this.dead=true;
    this.collaboration.stop();
    this.awareness.stop();clearTimeout(this.idleTimer);clearTimeout(this.activityPing);
    for(const event of ['pointermove','pointerdown','keydown','wheel'])document.removeEventListener(event,this.activity,true);
    clearInterval(this.mountTimer);clearInterval(this.beat);clearTimeout(this.reconnect);clearTimeout(this.sendTimer);cancelAnimationFrame(this.frame);
    this.observer?.disconnect();this.ws?.close();this.bar.remove();this.layer.remove();
    document.removeEventListener('pointermove',this.move);document.removeEventListener('visibilitychange',this.visibility);
    window.removeEventListener('resize',this.resize);window.removeEventListener('pagehide',this.pagehide);this.svg?.removeEventListener('pointerleave',this.leave);
    this.owner=null;
  }
}
