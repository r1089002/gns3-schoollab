import {sessionLabel} from './session-details.mjs';

// Each console owns its own short-lived connection. No terminal data is copied.
function connect(project,token,node,update) {
  let stopped=false, socket, retry, heartbeat;
  function open(){
    if(stopped || !token || !/^[a-f0-9-]{36}$/.test(project)) return;
    socket=new WebSocket('wss://'+location.host+'/v1/presence/'+project+'/ws');
    const send=data=>{if(socket.readyState===1)socket.send(JSON.stringify(data));};
    socket.onopen=()=>send({type:'auth',token,observer:true});
    socket.onmessage=event=>{
      const data=JSON.parse(event.data);
      if(data.type==='welcome'){
        if(node)send({type:'console',node});
        heartbeat=setInterval(()=>send({type:'ping',active:true}),10000);
      }
      if(data.type==='roster')update?.(data.sessions.filter(s=>s.console));
    };
    socket.onclose=event=>{
      clearInterval(heartbeat);
      if(stopped)return;
      update?.(null);
      if(event.code!==1008)retry=setTimeout(open,4000);
    };
  }
  open();
  return ()=>{stopped=true;clearTimeout(retry);clearInterval(heartbeat);socket?.close();};
}

export function track(socket,controller,node) {
  socket.addEventListener('open',()=>{
    const stop=connect(node.project_id,controller.authToken,node.node_id);
    socket.addEventListener('close',stop,{once:true});
  },{once:true});
}

export function reportVnc(rfb,url){
  const ws=new URL(url);
  const match=ws.pathname.match(/^\/v3\/projects\/([a-f0-9-]{36})\/nodes\/([a-f0-9-]{36})\/console\/vnc$/);
  if(!match || ws.protocol!=='wss:' || ws.host!==location.host)return;
  rfb.addEventListener('disconnect',connect(match[1],ws.searchParams.get('token'),match[2]),{once:true});
}

let current;
export function destroy(owner){
  if(current?.owner!==owner)return;
  current.stop();current=null;
}
export function bind(owner,project){
  if(current)destroy(current.owner);
  const panel=document.createElement('details');
  panel.style.cssText='position:fixed;bottom:32px;right:22px;z-index:1010;min-width:215px;max-width:85vw;background:#102936;color:#fff;border-radius:12px;padding:12px 16px;box-shadow:0 6px 24px #071d3033;font:15px/1.5 system-ui';
  const heading=document.createElement('summary'), list=document.createElement('div');
  heading.style.cssText='cursor:pointer;font-weight:650;color:#b8f5c2';
  list.style.cssText='max-height:42vh;overflow:auto';
  panel.append(heading,list);
  document.body.append(panel);
  let entries=null;
  function render(){
    const nodes=new Map((owner.nodesDataSource?.getItems()??[]).map(n=>[n.node_id,n.name]));
    const users=(entries||[]).filter(s=>nodes.has(s.console));
    heading.textContent='Webconsoles · '+(entries?users.length:'offline');
    list.replaceChildren();
    if(!users.length)list.textContent=entries?'Geen actieve webconsole':'Controleer de samenwerkingsdienst';
    for(const user of users){
      const row=document.createElement('div');
      row.style.cssText='padding:9px 0 2px;border-top:1px solid #ffffff30;margin-top:8px;overflow-wrap:anywhere';
      row.textContent=nodes.get(user.console)+'  ·  '+sessionLabel(user,false);
      list.append(row);
    }
  }
  panel.addEventListener('toggle',render);
  render();
  const close=connect(project.project_id,owner.controller.authToken,null,data=>{entries=data;render();});
  current={owner,stop(){close();panel.remove();}};
}
