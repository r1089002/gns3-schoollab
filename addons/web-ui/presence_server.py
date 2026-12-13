"""Ephemeral, authenticated project presence. No console or project writes."""
import asyncio
import contextlib
import hashlib
import json
import math
import re
import time
import uuid
from dataclasses import dataclass, field

import aiohttp
from aiohttp import web

DEFAULT_ORIGIN = 'https://lab.example.test'
LOCAL_API = 'http://127.0.0.1:3080/v3'
PATH = re.compile(r'^/v1/presence/([0-9a-f-]{36})/ws$')
PALETTE = ['#2563eb','#dc2626','#059669','#9333ea','#c2410c','#0891b2',
           '#be185d','#4f46e5','#4d7c0f','#0f766e','#a16207','#7e22ce']

def identity(user):
    uid = str(user['user_id'])
    name = str(user.get('full_name') or user.get('username') or 'Gebruiker')
    name = ''.join(c for c in name if c.isprintable()).strip()[:60] or 'Gebruiker'
    words = name.split()
    initials = ''.join(w[0] for w in (words if len(words)<2 else [words[0],words[-1]]))[:2].upper()
    return dict(user_id=uid,name=name,initials=initials,
                color=PALETTE[int(hashlib.sha256(uid.encode()).hexdigest()[:8],16)%len(PALETTE)])

@dataclass(eq=False)
class Peer:
    ws: web.WebSocketResponse
    user: dict
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=64))
    last_seen: float = field(default_factory=time.monotonic)
    last_cursor: float = 0
    last_ping: float = 0
    budget_start: float = field(default_factory=time.monotonic)
    budget_count: int = 0
    active: bool = True
    shared: dict = field(default_factory=dict)
    following: str | None = None
    follow_request: int | None = None
    last_events: dict = field(default_factory=dict)
    follow_window: float = field(default_factory=time.monotonic)
    follow_count: int = 0
    console: str | None = None
    observer: bool = False
    def public(self):
        data=dict(self.user,id=self.id,active=self.active,following=self.following)
        if self.console:data['console']=self.console
        return data

def install(app, *, origin=DEFAULT_ORIGIN, api=LOCAL_API, authorize=None, auth_interval=30, idle_timeout=35, max_connections=128):
    rooms = {}
    peers = set()
    connecting = set()
    auth_slots = asyncio.Semaphore(4)
    metrics = dict(received=0,sent=0,sent_bytes=0,dropped=0)

    async def gns3_authorize(token, project):
        # Never trust a client-supplied name or user ID. No admin credential.
        headers={'Authorization':'Bearer '+token}
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5),trust_env=False) as client:
            async with client.get(api+'/access/users/me',headers=headers,allow_redirects=False) as response:
                if response.status!=200:return None
                user=await response.json()
            async with client.get(api+'/projects/'+project,headers=headers,allow_redirects=False) as response:
                if response.status!=200:return None
                data=await response.json()
                if data.get('project_id')!=project:return None
            return user
    underlying_auth = authorize or gns3_authorize
    async def auth(token,project):
        async def limited():
            async with auth_slots:return await underlying_auth(token,project)
        return await asyncio.wait_for(limited(),timeout=8)

    def emit(peer, message):
        try:peer.queue.put_nowait(message)
        except asyncio.QueueFull:
            metrics['dropped']+=1
            asyncio.create_task(peer.ws.close(code=1013,message=b'Slow receiver'))

    def roster(room):
        data=dict(type='roster',sessions=[p.public() for p in room.values() if not p.observer or p.console])
        for p in tuple(room.values()):emit(p,data)

    def broadcast(room,message,exclude=None):
        for target in tuple(room.values()):
            if target is not exclude:emit(target,message)

    def unfollow(room,peer,reason,request=None):
        if peer.following is not None:
            if request is None:request=peer.follow_request
            peer.following=None
            peer.follow_request=None
            broadcast(room,dict(type='follow',id=peer.id,target=None,reason=reason,request=request))
        elif request is not None:emit(peer,dict(type='follow',id=peer.id,target=None,request=request))

    async def writer(peer):
        while True:
            message=await peer.queue.get()
            raw=json.dumps(message,separators=(',',':'),ensure_ascii=False)
            await peer.ws.send_str(raw)
            metrics['sent']+=1;metrics['sent_bytes']+=len(raw.encode())

    async def watch(peer, token, project):
        next_auth=time.monotonic()+auth_interval
        while not peer.ws.closed:
            await asyncio.sleep(min(1,auth_interval))
            now=time.monotonic()
            if now-peer.last_seen>idle_timeout:
                await peer.ws.close(code=1001,message=b'Presence timeout');return
            if now>=next_auth:
                try:user=await auth(token,project)
                except Exception:user=None
                if not user or str(user.get('user_id'))!=peer.user['user_id']:
                    await peer.ws.close(code=1008,message=b'Authorization expired');return
                updated=identity(user)
                if updated!=peer.user:
                    peer.user=updated;roster(rooms.get(project,{}))
                next_auth=now+auth_interval

    async def socket(request):
        match=PATH.fullmatch(request.path)
        if request.method!='GET' or not match:raise web.HTTPNotFound()
        if request.headers.get('Origin')!=origin:raise web.HTTPForbidden()
        if request.query:raise web.HTTPBadRequest()
        try:project=str(uuid.UUID(match[1]))
        except ValueError:raise web.HTTPBadRequest()
        if len(peers)+len(connecting)>=max_connections:raise web.HTTPServiceUnavailable()
        reservation=object();connecting.add(reservation)
        ws=web.WebSocketResponse(heartbeat=15,max_msg_size=2048,compress=False)
        peer=None;tasks=[]
        try:
            await ws.prepare(request)
            data=await asyncio.wait_for(ws.receive_json(),timeout=5)
            token=data.get('token') if isinstance(data,dict) else None
            if (not isinstance(token,str) or not 1<=len(token)<=1800
                    or any(ord(c)<33 or ord(c)>126 for c in token)
                    or data.get('type')!='auth'):
                await ws.close(code=1008,message=b'Authentication required');return ws
            try:user=await auth(token,project)
            except Exception:user=None
            if not user:
                await ws.close(code=1008,message=b'Access denied');return ws
            room=rooms.setdefault(project,{})
            if len(room)>=32:
                await ws.close(code=1013,message=b'Room full');return ws
            peer=Peer(ws,identity(user),observer=data.get('observer') is True)
            room[peer.id]=peer;peers.add(peer);connecting.discard(reservation)
            tasks=[asyncio.create_task(writer(peer)),asyncio.create_task(watch(peer,token,project))]
            emit(peer,dict(type='welcome',id=peer.id,max_hz=15));roster(room)
            snapshot=[dict(id=p.id,**p.shared) for p in room.values() if p is not peer and p.shared]
            if snapshot:emit(peer,dict(type='snapshot',peers=snapshot))
            async for msg in ws:
                if msg.type!=aiohttp.WSMsgType.TEXT:break
                metrics['received']+=1
                now=time.monotonic()
                if now-peer.budget_start>=1:peer.budget_start=now;peer.budget_count=0
                peer.budget_count+=1
                if peer.budget_count>120:
                    await ws.close(code=1008,message=b'Message rate exceeded');break
                try:data=json.loads(msg.data)
                except (ValueError,TypeError):continue
                if not isinstance(data,dict):continue
                now=time.monotonic();kind=data.get('type')
                if kind=='console':
                    node=data.get('node')
                    if (peer.console is None and isinstance(node,str)
                            and re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}',node)):
                        peer.console=node
                        roster(room)
                    continue
                if kind=='ping':
                    if now-peer.last_ping<1:continue
                    peer.last_ping=now
                    peer.last_seen=now
                    active=data.get('active') is True
                    if active!=peer.active:peer.active=active;roster(room)
                    continue
                if kind=='follow':
                    target=data.get('target')
                    request=data.get('request')
                    if request is not None and (type(request) is not int or not 0<=request<=2**53):continue
                    if target is None:
                        unfollow(room,peer,'stopped',request);continue
                    if not isinstance(target,str) or target==peer.id or target not in room:
                        emit(peer,dict(type='notice',request=request,message='Deze deelnemer is niet meer beschikbaar.'));continue
                    if room[target].following is not None:
                        emit(peer,dict(type='notice',request=request,message='Deze sessie volgt al iemand anders.'));continue
                    if now-peer.follow_window>=1:peer.follow_window=now;peer.follow_count=0
                    peer.follow_count+=1
                    if peer.follow_count>5:
                        await ws.close(code=1008,message=b'Follow rate exceeded');break
                    peer.last_seen=now
                    for follower in tuple(room.values()):
                        if follower.following==peer.id:unfollow(room,follower,'presenter-following')
                    peer.following=target;peer.follow_request=request
                    broadcast(room,dict(type='follow',id=peer.id,target=target,request=request))
                    continue
                if kind in ('view','selection','point'):
                    interval=1 if kind=='point' else .2
                    if now-peer.last_events.get(kind,0)<interval:continue
                    payload=None
                    if kind=='view':
                        values=[data.get(k) for k in ('cx','cy','k')]
                        if (all(type(v) in (int,float) and math.isfinite(v) for v in values)
                                and abs(values[0])<=1e7 and abs(values[1])<=1e7 and .01<=values[2]<=5):
                            payload=dict(cx=round(values[0],3),cy=round(values[1],3),k=round(values[2],6))
                    elif kind=='selection':
                        nodes=data.get('nodes')
                        if isinstance(nodes,list) and len(nodes)<=16 and all(isinstance(n,str) and len(n)==36 for n in nodes):
                            try:
                                canonical=[str(uuid.UUID(n)) for n in nodes]
                                if canonical==nodes:payload=dict(nodes=list(dict.fromkeys(nodes)))
                            except ValueError:pass
                    else:
                        values=[data.get(k) for k in ('x','y')]
                        if all(type(v) in (int,float) and math.isfinite(v) and abs(v)<=1e7 for v in values):payload=dict(x=round(values[0],2),y=round(values[1],2))
                    if payload is None:continue
                    peer.last_events[kind]=now;peer.last_seen=now
                    if kind!='point':peer.shared[kind]=payload
                    broadcast(room,dict(type=kind,id=peer.id,**payload),exclude=None if kind=='point' else peer)
                    continue
                if kind!='cursor':continue
                # Enforced on server as well as client, before broadcast.
                if now-peer.last_cursor<1/15:
                    metrics['dropped']+=1;continue
                x,y=data.get('x'),data.get('y')
                hidden=x is None and y is None
                if not hidden and not all(type(v) in (int,float) and math.isfinite(v) and abs(v)<=1e7 for v in (x,y)):continue
                peer.last_seen=now;peer.last_cursor=now
                event=dict(type='cursor',id=peer.id,x=None if hidden else round(x,2),y=None if hidden else round(y,2))
                peer.shared['cursor']={k:event[k] for k in ('x','y')}
                for target in tuple(room.values()):
                    if target is not peer:emit(target,event)
        except (asyncio.TimeoutError,ValueError,TypeError,ConnectionError):
            await ws.close(code=1008,message=b'Invalid presence session')
        finally:
            connecting.discard(reservation)
            for task in tasks:task.cancel()
            for task in tasks:
                with contextlib.suppress(asyncio.CancelledError,Exception):await task
            if peer:
                peers.discard(peer)
                room=rooms.get(project,{})
                room.pop(peer.id,None)
                for follower in tuple(room.values()):
                    if follower.following==peer.id:unfollow(room,follower,'presenter-left')
                if room:roster(room)
                else:rooms.pop(project,None)
        return ws

    @web.middleware
    async def boundary(request, handler):
        if request.path.startswith('/v1/presence/'):
            try:return await socket(request)
            except web.HTTPException:raise
            except asyncio.CancelledError:raise
            except Exception:return web.json_response({'error':'Presence unavailable'},status=503)
        return await handler(request)

    async def shutdown(_app):
        await asyncio.gather(*(p.ws.close(code=1001,message=b'Service restart') for p in tuple(peers)),return_exceptions=True)
    app.middlewares.insert(0,boundary)
    app.on_shutdown.append(shutdown)
    # Kept in memory; available for controlled local resource measurements only.
    return metrics
