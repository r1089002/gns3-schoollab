/** Local cursor visibility and activity helpers; no overview UI. */
export const IDLE_MS=120000;
export function isActive(lastActivity,now,hidden){return !hidden&&now-lastActivity<IDLE_MS;}
const key=(host,user)=>`csn-cursors:${host}:${user}`;
export function loadCursors(storage,host,user){try{return storage.getItem(key(host,user))!=='false';}catch{return true;}}
export function saveCursors(storage,host,user,visible){try{storage.setItem(key(host,user),String(visible));}catch{}}
const CSS=`
.csn-cursor-toggle{display:flex;align-items:center;justify-content:center;gap:5px;flex:0 0 auto;min-width:64px;height:30px;padding:4px 7px;border:1px solid #ffffff80;border-radius:6px;background:#ffffff14;color:inherit;cursor:pointer;font:600 11px system-ui}
.csn-cursor-toggle svg{display:block;flex:0 0 20px;width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.csn-cursor-toggle[aria-pressed="false"]{background:#fff;color:#183d69;border-color:#fff}
.csn-cursor-slash{stroke:#b91c1c;stroke-width:2.7}
.csn-cursor-toggle:focus-visible{outline:2px solid currentColor;outline-offset:2px}
.csn-cursors-hidden .csn-cursor{display:none!important}
@media(max-width:700px){.csn-cursor-toggle{min-width:58px;padding:3px 5px}}
`;
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text)e.textContent=text;return e;}
function svg(tag,attrs={}){const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));return e;}
export class Awareness {
 constructor(p){
  this.p=p;this.showCursors=true;
  if(!document.getElementById('csn-awareness-style')){const s=el('style');s.id='csn-awareness-style';s.textContent=CSS;document.head.append(s);}
  this.toggle=el('button','csn-cursor-toggle');this.toggle.type='button';
  const icon=svg('svg',{viewBox:'0 0 24 24','aria-hidden':'true'});icon.append(svg('path',{d:'M5 3v16l4-4 4 6 3-2-4-6h7Z'}));
  this.slash=svg('path',{class:'csn-cursor-slash',d:'M3 21 21 3'});icon.append(this.slash);this.label=el('span','csn-cursor-state');this.toggle.append(icon,this.label);
  this.toggle.addEventListener('click',()=>{this.showCursors=!this.showCursors;if(this.user)saveCursors(this.storage(),this.host(),this.user,this.showCursors);this.applyPreference();});
  p.bar.insertBefore(this.toggle,p.status);this.applyPreference();
 }
 storage(){try{return localStorage;}catch{return null;}}
 host(){return `${this.p.owner.controller.host}:${this.p.owner.controller.port}`;}
 roster(){
  const user=this.p.sessions.find(s=>s.id===this.p.self)?.user_id;
  if(user&&user!==this.user){this.user=user;this.showCursors=loadCursors(this.storage(),this.host(),user);this.applyPreference();}
 }
 applyPreference(){
  this.p.layer.classList.toggle('csn-cursors-hidden',!this.showCursors);
  this.toggle.setAttribute('aria-pressed',String(this.showCursors));
  this.label.textContent=this.showCursors?'Aan':'Uit';this.slash.style.display=this.showCursors?'none':'';
  this.toggle.title=this.showCursors?'Cursors aan — klik om te verbergen':'Cursors uit — klik om te tonen';
  this.toggle.setAttribute('aria-label',this.showCursors?'Cursors verbergen':'Cursors tonen');
 }
 stop(){this.toggle.remove();}
}
