import * as Camera from './camera-control.mjs';

const CSS=`
.csn-person{cursor:pointer}.csn-person:focus-visible{outline:3px solid white;outline-offset:2px}
.csn-collab-menu{position:fixed;z-index:10020;width:260px;max-width:calc(100vw - 16px);padding:8px;border-radius:10px;background:var(--mat-sys-surface,#fff);color:var(--mat-sys-on-surface,#172b4d);box-shadow:0 5px 24px #0004;font:13px system-ui}
.csn-collab-menu strong,.csn-collab-menu small{display:block;padding:5px 8px}.csn-collab-menu small{opacity:.75}
.csn-collab-menu button{display:block;width:100%;padding:9px 10px;border:0;border-radius:6px;background:transparent;color:inherit;text-align:left;font:inherit;cursor:pointer}
.csn-collab-menu button:hover,.csn-collab-menu button:focus-visible{background:var(--mat-sys-surface-container-high,#e8edf4)}
.csn-collab-menu button:disabled{opacity:.45;cursor:default}
.csn-follow-bar{position:fixed;top:64px;left:50%;transform:translateX(-50%);z-index:10010;display:flex;align-items:center;gap:12px;padding:8px 12px;border:1px solid var(--person-color);border-radius:8px;background:var(--mat-sys-surface,#fff);color:var(--mat-sys-on-surface,#172b4d);box-shadow:0 3px 12px #0002;font:13px system-ui}
.csn-follow-bar button{border:0;border-radius:5px;padding:6px 10px;background:var(--person-color);color:white;cursor:pointer;font:600 12px system-ui}
.csn-selection{position:absolute;left:0;top:0;box-sizing:border-box;border:2px solid var(--person-color);border-radius:6px;pointer-events:none}
.csn-selection-name{position:absolute;left:-2px;top:-19px;padding:2px 5px;border-radius:3px;background:var(--person-color);color:white;font:600 10px system-ui;white-space:nowrap}
.csn-point{position:absolute;left:0;top:0;width:1px;height:1px;pointer-events:none}
.csn-point-ring{position:absolute;left:-18px;top:-18px;width:36px;height:36px;border:3px solid var(--person-color);border-radius:50%;box-sizing:border-box;animation:csn-point-pulse 2.5s ease-out forwards}
.csn-point-name{position:absolute;left:22px;top:-10px;padding:3px 6px;border-radius:4px;background:var(--person-color);color:white;font:600 11px system-ui;white-space:nowrap}
@keyframes csn-point-pulse{0%{transform:scale(.5);opacity:1}35%{transform:scale(1.3);opacity:1}100%{transform:scale(1.9);opacity:0}}
@media(prefers-reduced-motion:reduce){.csn-point-ring{animation:none}}
`;
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text)e.textContent=text;return e;}

export class Collaboration {
  constructor(p){
    this.p=p;this.views=new Map();this.selections=new Map();this.points=new Set();this.following=null;this.desiredTarget=null;this.request=0;this.savedView=null;this.dead=false;
    if(!document.getElementById('csn-collaboration-style')){const s=el('style');s.id='csn-collaboration-style';s.textContent=CSS;document.head.append(s);}
    this.pointer=e=>{
      const inMap=p.svg?.contains(e.target);
      if(inMap&&e.altKey&&e.button===0){
        const matrix=p.canvas?.getScreenCTM();if(!matrix)return;
        e.preventDefault();e.stopImmediatePropagation();
        const point=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());p.send({type:'point',x:point.x,y:point.y});return;
      }
      if((this.following||this.desiredTarget)&&(inMap||e.target.closest?.('#project-toolbar')))this.endFollow(false);
    };
    this.mouse=e=>{if(e.altKey&&e.button===0&&p.svg?.contains(e.target)){e.preventDefault();e.stopImmediatePropagation();}};
    this.wheel=e=>{if((this.following||this.desiredTarget)&&p.svg?.contains(e.target))this.endFollow(false);};
    this.outside=e=>{if(this.menu&&!this.menu.contains(e.target)&&!e.target.closest?.('.csn-person'))this.closeMenu();};
    this.key=e=>{
      if((e.ctrlKey||e.metaKey)&&['+','=','-','0'].includes(e.key)&&(this.following||this.desiredTarget))this.endFollow(false);
      if(e.key==='Escape'){if(this.menu)this.closeMenu();else if(this.following||this.desiredTarget)this.endFollow(true);}
    };
    document.addEventListener('pointerdown',this.pointer,true);document.addEventListener('mousedown',this.mouse,true);
    document.addEventListener('wheel',this.wheel,{capture:true,passive:true});document.addEventListener('click',this.outside,true);document.addEventListener('keydown',this.key,true);
  }
  mount(){
    if(this.dead)return;
    const canvas=this.p.canvas;
    if(canvas!==this.canvas){
      this.observer?.disconnect();this.canvas=canvas;
      if(canvas){this.observer=new MutationObserver(records=>{
        if(records.some(r=>r.target===canvas&&r.attributeName==='transform'))this.schedulePublish();
        if(records.some(r=>r.attributeName==='class'||r.type==='childList'))this.schedulePublish();
        this.p.renderSoon();
      });this.observer.observe(canvas,{attributes:true,attributeFilter:['class','transform'],subtree:true,childList:true});}
    }
    this.schedulePublish();
  }
  schedulePublish(){if(!this.dead&&!this.publishTimer)this.publishTimer=setTimeout(()=>{this.publishTimer=null;this.publish();},210);}
  publish(){
    const p=this.p;if(this.dead||p.ws?.readyState!==WebSocket.OPEN||!p.self)return;
    const view=Camera.readView();
    if(view&&!this.following){
      const pose={cx:+view.cx.toFixed(3),cy:+view.cy.toFixed(3),k:+view.k.toFixed(6)},key=JSON.stringify(pose);
      if(key!==this.viewSent){p.send({type:'view',...pose});this.viewSent=key;}
    }
    const nodes=[...p.svg?.querySelectorAll('g.node_body.selected')||[]].map(n=>n.closest('g.node')?.getAttribute('node_id')).filter(Boolean).sort().slice(0,16),key=JSON.stringify(nodes);
    if(key!==this.selectionSent){p.send({type:'selection',nodes});this.selectionSent=key;}
  }
  message(data){
    const p=this.p;
    if(data.type==='welcome'){this.viewSent=null;this.selectionSent=null;this.schedulePublish();}
    if(data.type==='snapshot'){
      for(const peer of data.peers||[]){
        if(!p.sessions.some(s=>s.id===peer.id))continue;
        if(peer.view)this.views.set(peer.id,peer.view);
        if(peer.selection)this.selections.set(peer.id,peer.selection.nodes);
        if(peer.cursor)p.cursors.set(peer.id,{id:peer.id,...peer.cursor});
      }
      p.renderSoon();return;
    }
    if(['view','selection','point','follow'].includes(data.type)&&!p.sessions.some(s=>s.id===data.id))return;
    if(data.type==='view'){
      this.views.set(data.id,{cx:data.cx,cy:data.cy,k:data.k});
      if(this.following===data.id)Camera.writeView(this.views.get(data.id));
    }
    if(data.type==='selection'){this.selections.set(data.id,data.nodes);p.renderSoon();}
    if(data.type==='point'){
      const point={...data,element:el('div','csn-point')};point.element.dataset.session=data.id;
      const user=p.sessions.find(s=>s.id===data.id);point.element.style.setProperty('--person-color',user.color);
      point.element.append(el('div','csn-point-ring'),el('span','csn-point-name',user.name));p.layer.append(point.element);this.points.add(point);
      point.timer=setTimeout(()=>{point.element.remove();this.points.delete(point);},2500);p.renderSoon();
    }
    if(data.type==='follow'){
      if(data.id===p.self&&data.request!=null&&data.request!==this.request)return;
      const session=p.sessions.find(s=>s.id===data.id);if(session)session.following=data.target;
      if(data.id===p.self){
        if(data.target){
          if(data.target!==this.desiredTarget)return;
          if(!this.following)this.savedView=this.pendingSaved||Camera.readView();
          this.pendingSaved=null;this.following=data.target;this.followBar();
          const pose=this.views.get(data.target);if(pose)Camera.writeView(pose);
        }else if(this.following)this.endFollow(true,false);
      }
    }
    if(data.type==='notice'){
      if(data.request!=null&&data.request!==this.request)return;
      this.pendingSaved=null;this.desiredTarget=this.following;p.status.textContent=data.message;clearTimeout(this.noticeTimer);this.noticeTimer=setTimeout(()=>{if(!this.dead)p.status.textContent='';},4000);
    }
  }
  roster(){
    const p=this.p,valid=new Set(p.sessions.map(s=>s.id));
    for(const map of [this.views,this.selections])for(const id of map.keys())if(!valid.has(id))map.delete(id);
    if(this.following&&!valid.has(this.following))this.endFollow(true);
    if(this.menu)this.closeMenu();
  }
  disconnected(){
    this.endFollow(true,false);this.views.clear();this.selections.clear();this.viewSent=null;this.selectionSent=null;this.closeMenu();
    for(const point of this.points){clearTimeout(point.timer);point.element.remove();}this.points.clear();
  }
  viewFor(id){
    const visited=new Set();let session=this.p.sessions.find(s=>s.id===id);
    while(session?.following&&!visited.has(session.id)){visited.add(session.id);session=this.p.sessions.find(s=>s.id===session.following);}
    return this.views.get(session?.id||id);
  }
  goTo(id){
    this.endFollow(false);const cursor=this.p.cursors.get(id),view=this.viewFor(id),own=Camera.readView();
    const pose=cursor&&cursor.x!==null?{cx:cursor.x,cy:cursor.y,k:own?.k||view?.k||1}:view;
    if(pose)Camera.writeView(pose);this.closeMenu();
  }
  beginFollow(id){this.pendingSaved=Camera.readView();this.desiredTarget=id;this.p.send({type:'follow',target:id,request:++this.request});this.closeMenu();}
  endFollow(restore=true,notify=true){
    if(!this.following&&!this.pendingSaved&&!this.desiredTarget)return;
    const old=this.savedView;this.following=null;this.desiredTarget=null;this.savedView=null;this.pendingSaved=null;this.followElement?.remove();this.followElement=null;
    const self=this.p.sessions.find(s=>s.id===this.p.self);if(self)self.following=null;
    if(notify)this.p.send({type:'follow',target:null,request:++this.request});
    if(restore&&old)Camera.writeView(old);
    this.viewSent=null;this.schedulePublish();
  }
  followBar(){
    this.followElement?.remove();const user=this.p.sessions.find(s=>s.id===this.following);if(!user)return;
    const bar=this.followElement=el('div','csn-follow-bar');bar.setAttribute('role','status');bar.style.setProperty('--person-color',user.color);
    const stop=el('button',null,'Stoppen');stop.type='button';stop.addEventListener('click',()=>this.endFollow(true));
    bar.append(el('span',null,'Je volgt '+user.name),stop);document.body.append(bar);
  }
  menuFor(userId,button){
    if(this.menuUser===userId&&this.menu){this.closeMenu();return;}
    this.closeMenu();const p=this.p,sessions=p.sessions.filter(s=>s.user_id===userId&&s.id!==p.self);
    const menu=this.menu=el('div','csn-collab-menu');this.menuUser=userId;this.menuButton=button;menu.setAttribute('role','menu');
    menu.append(el('strong',null,p.sessions.find(s=>s.user_id===userId)?.name||'Deelnemer'));
    if(!sessions.length)menu.append(el('small',null,'Dit is jouw huidige tabblad.'));
    sessions.forEach((session,i)=>{
      if(sessions.length>1)menu.append(el('small',null,`Tabblad ${i+1} · ${session.active?'actief':'project open'}`));
      const cursor=p.cursors.get(session.id),view=this.viewFor(session.id);
      const go=el('button',null,'Ga naar persoon');go.type='button';go.setAttribute('role','menuitem');go.disabled=!(view||(cursor&&cursor.x!==null));go.addEventListener('click',()=>this.goTo(session.id));
      const follow=el('button',null,'Volg persoon');follow.type='button';follow.setAttribute('role','menuitem');follow.disabled=!!session.following||!this.views.has(session.id);follow.addEventListener('click',()=>this.beginFollow(session.id));
      menu.append(go,follow);if(session.following)menu.append(el('small',null,'Deze sessie volgt al iemand anders.'));
    });
    document.body.append(menu);const r=button.getBoundingClientRect();menu.style.left=Math.max(8,Math.min(innerWidth-menu.offsetWidth-8,r.right-menu.offsetWidth))+'px';menu.style.top=Math.min(innerHeight-menu.offsetHeight-8,r.bottom+8)+'px';
    button.setAttribute('aria-expanded','true');menu.querySelector('button:not(:disabled)')?.focus();
  }
  closeMenu(){this.menu?.remove();this.menu=null;this.menuUser=null;this.menuButton?.setAttribute('aria-expanded','false');this.menuButton=null;}
  render(){
    const p=this.p;if(!p.canvas)return;
    const matrix=p.canvas.getScreenCTM();if(!matrix)return;
    const active=new Set();let order=0;
    for(const [id,nodes] of this.selections){
      const user=p.sessions.find(s=>s.id===id);if(!user||id===p.self)continue;
      for(const nodeId of nodes){
        const body=p.svg.querySelector(`g.node[node_id="${nodeId}"] g.node_body`);if(!body)continue;
        const r=body.getBoundingClientRect();if(!r.width||!r.height)continue;
        const key=id+':'+nodeId;active.add(key);
        let frame=p.layer.querySelector(`.csn-selection[data-key="${key}"]`);
        if(!frame){frame=el('div','csn-selection');frame.dataset.session=id;frame.dataset.key=key;frame.style.setProperty('--person-color',user.color);frame.append(el('span','csn-selection-name',user.name));p.layer.append(frame);}
        const padding=5+(order%3)*2;frame.style.transform=`translate(${r.left-padding}px,${r.top-padding}px)`;frame.style.width=r.width+padding*2+'px';frame.style.height=r.height+padding*2+'px';
      }order++;
    }
    for(const frame of p.layer.querySelectorAll('.csn-selection'))if(!active.has(frame.dataset.key))frame.remove();
    for(const point of this.points){const q=new DOMPoint(point.x,point.y).matrixTransform(matrix);point.element.style.transform=`translate(${q.x}px,${q.y}px)`;}
  }
  stop(){
    this.dead=true;this.endFollow(false,false);this.observer?.disconnect();clearTimeout(this.publishTimer);clearTimeout(this.noticeTimer);this.closeMenu();this.followElement?.remove();
    for(const point of this.points){clearTimeout(point.timer);point.element.remove();}this.points.clear();
    document.removeEventListener('pointerdown',this.pointer,true);document.removeEventListener('mousedown',this.mouse,true);document.removeEventListener('wheel',this.wheel,true);document.removeEventListener('click',this.outside,true);document.removeEventListener('keydown',this.key,true);
  }
}
