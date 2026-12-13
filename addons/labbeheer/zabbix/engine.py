"""Root-owned, staged Kea/BIND/UFW administration. No network connections.

A successful validate reports syntax only. apply also checks local service health;
client DHCP/DNS operation must be tested separately. Alternate roots never run
host commands unless a runner is explicitly injected (test-only facility).
"""
from __future__ import annotations
import configparser
from contextlib import contextmanager
from datetime import datetime, timezone
import difflib
import hashlib
from functools import wraps
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import subprocess
import sys
import time
import uuid

KEA='/etc/kea/kea-dhcp4.conf'
OPT='/etc/bind/named.conf.options'
LOCAL='/etc/bind/named.conf.local'
FW='/etc/labbeheer/firewall.ini'
UFW=('/etc/ufw/user.rules','/etc/ufw/user6.rules')
SCOPES=('dhcp','dns','firewall','all')


def strip_comments(text, semicolon=False):
    # Keep quoted strings (including URLs and comment characters) intact.
    pattern=r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|\#[^\n]*'
    return re.sub(pattern,lambda m:m[0] if m[0].startswith('"') else '',text)


def digest(data): return hashlib.sha256(data).hexdigest() if data is not None else None


def _normal_mutation(event=None):
    """Exclude interactive editors without holding the transaction/watchdog lock."""
    def decorate(method):
        @wraps(method)
        def guarded(self,*args,**kwargs):
            with self.editing():
                scope=kwargs.get('scope',args[0] if args else 'all')
                backup_id=None;paths=[]
                if event=='restore':
                    backup_id=args[0] if args else kwargs.get('backup_id')
                    try:
                        meta,_=self._backupdata(backup_id);scope=meta['scope'];paths=meta['paths']
                    except (ValueError,OSError):scope='all'
                elif scope in SCOPES:
                    paths=list(self._selected(scope))
                else:scope='all'
                try:result=method(self,*args,**kwargs)
                except Exception:
                    if event:
                        try:self._audit(event,scope,paths,backup_id,'mislukt')
                        except (OSError,ValueError):pass
                    raise
                if event:
                    if event=='backup':
                        backup_id=result;metadata,_=self._backupdata(backup_id);paths=metadata['paths']
                    elif event=='apply':
                        match=re.search(r'Backup: (\d{8}T\d{6}-[a-f0-9]{12})',result)
                        if match:backup_id=match[1]
                    try:self._audit(event,scope,paths,backup_id,'geslaagd')
                    except OSError as exc:raise ValueError('Beheeractie uitgevoerd; auditopslag mislukt: '+str(exc)) from exc
                return result
        return guarded
    return decorate


class Manager:
    def __init__(self,root='/',runner=None):
        self.root=Path(root).absolute()
        if self.root.is_symlink(): raise ValueError('Root mag geen symlink zijn')
        self.runner=runner
        self.state=self._path('/var/lib/zabbixbeheer')
        self.state.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.state.chmod(0o700)
        self._depth=0
        self._editor_depth=0
        self._draft=self.state/'draft'
        self._draft.mkdir(mode=0o700,exist_ok=True)
        self._manifest=self.state/'staging.json'
        self._backups=self.state/'backups'; self._backups.mkdir(mode=0o700,exist_ok=True)
        self._validation=self.state/'validation'

    def _path(self,path):
        if not isinstance(path,str) or not path.startswith('/') or '\\' in path or '\0' in path: raise ValueError('Ongeldig absoluut pad')
        p=PurePosixPath(path)
        if '..' in p.parts or '.' in path.split('/') or str(p)!=path: raise ValueError('Padnormalisatie/traversal geweigerd')
        out=self.root.joinpath(*p.parts[1:])
        cur=self.root
        for part in p.parts[1:]:
            cur=cur/part
            if cur.is_symlink(): raise ValueError('Symlink geweigerd: '+path)
        return out

    @staticmethod
    def _allowed(path):
        if path not in (KEA,OPT,LOCAL,FW) and not re.fullmatch(r'/etc/bind/zones/db\.[A-Za-z0-9_.-]+',path): raise ValueError('Pad buiten bewerkbare allowlist')

    @staticmethod
    def _scope(path):
        if path==KEA:return 'dhcp'
        if path==FW or path in UFW:return 'firewall'
        return 'dns'

    @staticmethod
    def _check_scope(scope):
        if scope not in SCOPES: raise ValueError('Onbekend bereik: '+str(scope))

    def _statepath(self,path):
        # Every persistent file is checked again immediately before use.
        return self._path('/'+str(path.relative_to(self.root)).replace('\\','/'))

    @contextmanager
    def _lock(self,wait=0):
        if self._depth:
            self._depth+=1
            try: yield
            finally:self._depth-=1
            return
        lock=self._statepath(self.state/'lock')
        with open(lock,'a+b') as handle:
            deadline=time.monotonic()+wait
            while True:
                try:
                    if os.name=='nt':
                        import msvcrt
                        if handle.tell()==0:handle.write(b'0');handle.flush()
                        handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                    else:
                        import fcntl
                        fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                    break
                except OSError as exc:
                    if time.monotonic()>=deadline:raise ValueError('Ander labbeheerproces actief') from exc
                    time.sleep(.2)
            self._depth=1
            try:yield
            finally:
                self._depth=0
                if os.name=='nt':handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
                else:fcntl.flock(handle.fileno(),fcntl.LOCK_UN)

    @contextmanager
    def editing(self):
        """Hold around stage+nano; other normal mutations fail immediately.

        This lock is separate from _lock so a watchdog can restore the active
        firewall even when a person has an editor open indefinitely.
        """
        if self._editor_depth:
            self._editor_depth+=1
            try:yield
            finally:self._editor_depth-=1
            return
        path=self._statepath(self.state/'editor.lock')
        with open(path,'a+b') as handle:
            try:
                if os.name=='nt':
                    import msvcrt
                    if handle.tell()==0:handle.write(b'0');handle.flush()
                    handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError as exc:raise ValueError('Een ander beheervenster bewerkt momenteel een werkkopie; sluit eerst die editor.') from exc
            self._editor_depth=1
            try:yield
            finally:
                self._editor_depth=0
                if os.name=='nt':handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
                else:fcntl.flock(handle.fileno(),fcntl.LOCK_UN)

    @staticmethod
    def _result_group(group):
        if group not in ('dhcp','dns','firewall','health','backup','all','diagnostics','backups','manual','probleemonderzoek','handleiding'):
            raise ValueError('Onbekende resultaatgroep')
        return group

    @staticmethod
    def _safe_result(title,text):
        title=str(title)[:200];text=str(text)
        if re.search(r'(?im)^(?:--- |\+\+\+ |@@ |\s*"(?:Dhcp4|subnet4)"\s*:|\s*(?:zone\s+"|options\s*\{))',text):
            text='Configuratie-inhoud of verschillen worden niet in laatste resultaten opgeslagen; lees de actuele werkkopie opnieuw.'
        text=re.sub(r'-----BEGIN[^\n]*PRIVATE KEY-----[\s\S]*?-----END[^\n]*PRIVATE KEY-----','[PRIVESLEUTEL GEMASKEERD]',text)
        text=re.sub(r'(?i)(\b(?:password|passwd|wachtwoord|secret|token|community|private[-_ ]?key)\b[\"\']?\s*[=:]\s*)(?:"[^"\n]*"|\'[^\'\n]*\'|[^\s,;]+)',r'\1[GEMASKEERD]',text)
        text=''.join(c for c in text if c in '\n\t' or ord(c)>=32)
        return title,text[:65536]

    def record_result(self,group,title,text):
        group=self._result_group(group);title,text=self._safe_result(title,text)
        with self._lock():
            data={'group':group,'title':title,'text':text,'time':datetime.now(timezone.utc).isoformat()}
            self._save(self.state/'result'/('last-'+group+'.json'),data)
        return data

    def last_result(self,group):
        group=self._result_group(group)
        with self._lock():return self._json(self.state/'result'/('last-'+group+'.json'),None)

    def _audit(self,event,scope='all',paths=(),backup=None,result='geslaagd'):
        # Fixed metadata only: no command output, exception text or config diffs.
        if event not in ('apply','restore','backup','discard'):raise ValueError('Onbekende auditgebeurtenis')
        self._check_scope(scope)
        safe_paths=[]
        for path in paths:
            if path not in UFW:self._allowed(path)
            safe_paths.append(path)
        if backup is not None and not re.fullmatch(r'\d{8}T\d{6}-[a-f0-9]{12}',str(backup)):backup=None
        record={'time':datetime.now(timezone.utc).isoformat(),'event':event,'scope':scope,'paths':safe_paths,'backup':backup,'result':result}
        with self._lock():
            path=self._statepath(self.state/'history.jsonl')
            previous=path.read_bytes() if path.exists() else b''
            self._write(path,previous+(json.dumps(record,ensure_ascii=False)+'\n').encode())

    def history(self):
        with self._lock():
            path=self._statepath(self.state/'history.jsonl')
            if not path.exists():return 'Nog geen beheerwijzigingen vastgelegd.'
            entries=[json.loads(line) for line in path.read_text().splitlines() if line.strip()]
            return '\n'.join(item['time']+' | '+item['event']+' | '+item['scope']+' | '+item['result']+' | backup='+(item.get('backup') or '-')+' | '+', '.join(item['paths']) for item in entries[-200:])

    def _json(self,path,default):
        p=self._statepath(path)
        return json.loads(p.read_text()) if p.exists() else default

    def _write(self,path,data,mode=0o600,uid=None,gid=None):
        # Atomic same-directory replacement; fsync file before publishing.
        path=self._statepath(path);path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        previous=path.stat() if path.exists() else None
        if uid is None and previous is not None:uid=previous.st_uid
        if gid is None and previous is not None:gid=previous.st_gid
        if gid is None and '/etc/bind/' in str(path).replace('\\','/'):gid=path.parent.stat().st_gid
        tmp=path.with_name('.'+path.name+'.'+uuid.uuid4().hex)
        try:
            fd=os.open(str(tmp),os.O_WRONLY|os.O_CREAT|os.O_EXCL,mode)
            with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
            tmp.chmod(mode)
            if os.name!='nt' and (uid is not None or gid is not None):os.chown(tmp,uid if uid is not None else -1,gid if gid is not None else -1)
            os.replace(tmp,path)
        finally:
            if tmp.exists():tmp.unlink()

    def _save(self,path,data):self._write(path,json.dumps(data,indent=2).encode())
    def _entries(self):return self._json(self._manifest,{})
    def _bytes(self,path):
        p=self._path(path)
        return p.read_bytes() if p.exists() else None
    def _draftpath(self,path):return self._statepath(self._draft/path.lstrip('/'))

    @_normal_mutation()
    def stage(self,path):
        self._allowed(path)
        with self._lock():
            self._path(path);entries=self._entries()
            if path not in entries:
                source=self._path(path);data=self._bytes(path)
                entries[path]={'hash':digest(data),'mode':stat.S_IMODE(source.stat().st_mode) if source.exists() else (0o644 if path.startswith('/etc/bind/') else 0o640)}
                dependencies=list(UFW) if path==FW else []
                if self._scope(path)=='dns':
                    dependencies.extend('/'+str(p.relative_to(self.root)).replace('\\','/') for p in self._path('/etc/bind').rglob('*') if p.is_file())
                entries[path]['uid']=source.stat().st_uid if source.exists() else (os.geteuid() if hasattr(os,'geteuid') else 0)
                entries[path]['gid']=source.stat().st_gid if source.exists() else source.parent.stat().st_gid if source.parent.exists() else 0
                entries[path]['dependencies']={p:digest(self._bytes(p)) for p in dependencies}
                self._write(self._draftpath(path),data or b'');self._save(self._manifest,entries)
            return str(self._draftpath(path))

    def read(self,path,staged=False):
        self._allowed(path)
        if staged and path in self._entries():return self._draftpath(path).read_text()
        data=self._bytes(path)
        if data is None:raise ValueError('Bestand bestaat niet: '+path)
        return data.decode()

    @_normal_mutation('discard')
    def discard(self,scope):
        self._check_scope(scope)
        with self._lock():
            entries=self._entries()
            for path in list(entries):
                if scope=='all' or self._scope(path)==scope:
                    self._draftpath(path).unlink(missing_ok=True);del entries[path]
            self._save(self._manifest,entries)
        return 'Werkkopieën verwijderd; actieve bestanden behouden.'

    def _selected(self,scope):
        self._check_scope(scope)
        return {p:e for p,e in self._entries().items() if scope=='all' or self._scope(p)==scope}

    def _drift(self,entries):
        for path,e in entries.items():
            self._allowed(path)
            if digest(self._bytes(path))!=e['hash']:raise ValueError('Extern gewijzigd sinds openen: '+path)
            for dep,expected in e.get('dependencies',{}).items():
                if dep not in UFW and not dep.startswith('/etc/bind/'):raise ValueError('Onveilige afhankelijkheid in stagingmanifest')
                if digest(self._bytes(dep))!=expected:raise ValueError('Externe afhankelijkheid gewijzigd: '+dep)

    def _run(self,args):
        if self.runner is None:
            if self.root!=Path('/').absolute():raise ValueError('Alternatieve root: externe opdrachten geblokkeerd')
            run=subprocess.run
        else:run=self.runner
        try:r=run(list(args),capture_output=True,text=True,timeout=45,check=False)
        except (OSError,subprocess.SubprocessError) as exc:raise ValueError('Opdracht niet uitgevoerd: '+args[0]+': '+str(exc)) from exc
        if r.returncode:raise ValueError('Opdracht mislukt: '+' '.join(args)+'\n'+(r.stderr or r.stdout or '')[:4000])
        return r.stdout or ''

    def _kea(self):
        data=self.read(KEA,True).encode()
        try:conf=json.loads(strip_comments(data.decode()))['Dhcp4']
        except (ValueError,KeyError,TypeError) as exc:raise ValueError('Ongeldige Kea JSON/Dhcp4') from exc
        if not isinstance(conf,dict):raise ValueError('Dhcp4 moet een object zijn')
        def placeholders(value):
            if isinstance(value,str) and re.search(r'(?i)(?:\bCHANGEME\b|\bTODO\b|\bREPLACE_ME\b|\bVUL_IN\b|<[^>]+>|X\.X\.X\.X)',value):raise ValueError('Actieve DHCP-placeholder')
            if isinstance(value,dict):
                for child in value.values():placeholders(child)
            elif isinstance(value,list):
                for child in value:placeholders(child)
        placeholders(conf)
        networks=[];ids=set();global_ips=set()
        subnets=list(conf.get('subnet4',[]))
        for shared in conf.get('shared-networks',[]):subnets.extend(shared.get('subnet4',[]))
        for subnet in subnets:
            global_macs=set()  # Kea reservation identifiers are subnet-scoped.
            timers=[subnet.get(k,conf.get(k)) for k in ('renew-timer','rebind-timer','valid-lifetime')]
            known=[v for v in timers if v is not None]
            if any(isinstance(v,bool) or not isinstance(v,int) or v<=0 for v in known) or any(a>=b for a,b in zip(known,known[1:])):raise ValueError('DHCP-timers vereisen renew < rebind < valid')
            try:net=ipaddress.IPv4Network(subnet['subnet'],strict=True)
            except (ValueError,KeyError,TypeError) as exc:raise ValueError('Ongeldig DHCP-subnet') from exc
            if any(net.overlaps(n) for n in networks):raise ValueError('Overlappende DHCP-subnetten')
            networks.append(net)
            if 'id' in subnet:
                if subnet['id'] in ids:raise ValueError('Dubbel subnet-ID')
                ids.add(subnet['id'])
            pools=[]
            for pool in subnet.get('pools',[]):
                try:
                    val=pool['pool']
                    if '/' in val:n=ipaddress.IPv4Network(val,strict=True);first,last=n.network_address,n.broadcast_address
                    else:first,last=[ipaddress.IPv4Address(s.strip()) for s in val.split('-')]
                except (ValueError,KeyError,TypeError) as exc:raise ValueError('Ongeldige DHCP-pool') from exc
                if first not in net or last not in net or int(first)>int(last) or first==net.network_address or last==net.broadcast_address:raise ValueError('Pool buiten bruikbaar subnet')
                if any(int(first)<=b and int(last)>=a for a,b in pools):raise ValueError('Overlappende DHCP-pools')
                pools.append((int(first),int(last)))
            for reservation in subnet.get('reservations',[]):
                ip=ipaddress.IPv4Address(reservation['ip-address']) if 'ip-address' in reservation else None
                if ip and (ip not in net or ip in (net.network_address,net.broadcast_address)):raise ValueError('Reservering buiten subnet')
                if ip and ip in global_ips:raise ValueError('Dubbel reserveringsadres')
                if ip:global_ips.add(ip)
                for key in ('hw-address','client-id','duid','flex-id','circuit-id'):
                    if key in reservation:
                        identity=(key,reservation[key].lower())
                        if identity in global_macs:raise ValueError('Dubbele reserveringsidentiteit')
                        global_macs.add(identity)
            routers=[]
            for option in conf.get('option-data',[])+subnet.get('option-data',[]):
                if option.get('name')=='routers' or option.get('code')==3:
                    routers.extend(ipaddress.IPv4Address(v.strip()) for v in option['data'].split(','))
            for router in routers:
                if router not in net or router in (net.network_address,net.broadcast_address) or router in global_ips or any(a<=int(router)<=b for a,b in pools):raise ValueError('Gateway buiten subnet of botsing met pool/reservering')
        # Kea's AppArmor profile allows configuration files under /etc/kea,
        # not our private state directory. Do not relax the security profile.
        check=self._path('/etc/kea/.labbeheer-check-'+uuid.uuid4().hex+'.conf')
        try:
            self._write(check,data,0o600)
            self._run(['kea-dhcp4','-t',str(check)])
            if check.read_bytes()!=data:raise ValueError('Validatiekopie gewijzigd')
        finally:check.unlink(missing_ok=True)

    def zones(self):
        text=strip_comments(self.read(LOCAL,True))
        result=[]
        for header in re.finditer(r'zone\s+"([^"]+)"\s*(?:IN\s*)?\{',text,re.I):
            name=header[1];start=header.end();depth=1;end=start
            while end<len(text) and depth:
                if text[end]=='{':depth+=1
                elif text[end]=='}':depth-=1
                end+=1
            if depth:raise ValueError('Niet afgesloten zoneblok')
            body=text[start:end-1]
            found=re.search(r'\bfile\s+"([^"]+)"',body,re.I)
            if found:result.append((name,found[1]))
        return result

    @staticmethod
    def _serial(text):
        # SOA is mandatory for zones created/edited by this tool; support RFC2308 layout.
        text=re.sub(r';[^\n]*','',text)
        m=re.search(r'\bSOA\s+\S+\s+\S+\s+\(?\s*(\d+)',text,re.I)
        if not m:raise ValueError('Geen leesbare SOA-serie')
        value=int(m[1])
        if not 0<=value<=4294967295:raise ValueError('SOA-serie buiten 32 bits')
        return value

    def _zone_checks(self,path,text,origin=""):
        serial=self._serial(text);old=self._bytes(path)
        def tokens(value):
            value=re.sub(r'"(?:\\.|[^"\\])*"|;[^\n]*',lambda m:m[0] if m[0].startswith('"') else '',value)
            return re.findall(r'"(?:\\.|[^"\\])*"|[^\s]+',value)
        if old is not None and tokens(text)!=tokens(old.decode()):
            delta=(serial-self._serial(old.decode()))%4294967296
            if not 0<delta<2147483648:raise ValueError('Gewijzigde zone vereist hogere SOA-serie: '+path)
        aliases={};other=set();origin=origin.lower().rstrip('.')
        def absolute(value):
            if value=='@':return origin
            return value.lower().rstrip('.') if value.endswith('.') else value.lower()+'.'+origin
        # named-checkzone performs full RR grammar; these checks add human-friendly cycle errors.
        for line in text.splitlines():
            line=line.split(';',1)[0].strip()
            if line.upper().startswith('$ORIGIN '):origin=line.split()[1].lower().rstrip('.');continue
            match=re.match(r'([^\s]+)\s+(?:(?:\d+|IN)\s+)*(CNAME|A|AAAA|MX|NS|TXT|PTR)\s+([^\s]+)',line,re.I)
            if not match:continue
            owner,kind,target=match.groups();owner=absolute(owner);target=absolute(target)
            if kind.upper()=='CNAME':
                if owner in aliases:raise ValueError('Meerdere CNAME-records voor '+owner)
                aliases[owner]=target
            else:other.add(owner)
        if aliases.keys() & other:raise ValueError('CNAME deelt naam met ander record')
        for owner in aliases:
            seen=set();node=owner
            while node in aliases:
                if node in seen:raise ValueError('CNAME-lus')
                seen.add(node);node=aliases[node]

    def _dns(self):
        # Copy all BIND dependencies into a private tree. Rewrite quoted absolute
        # filesystem references, preserving DNS names/ACLs. Never validate live zones
        # while a staged counterpart is available.
        self._statepath(self._validation).mkdir(mode=0o700,exist_ok=True)
        base=self._path('/etc/bind');mapping={}
        for source in base.rglob('*'):
            rel='/'+str(source.relative_to(self.root)).replace('\\','/')
            self._path(rel)
            if source.is_file():mapping[rel]=self._validation/rel.lstrip('/')
        for path in self._entries():
            if self._scope(path)=='dns':mapping[path]=self._validation/path.lstrip('/')
        cache=self._validation/'cache';cache.mkdir(exist_ok=True)
        for original,target in mapping.items():
            text=self.read(original,True) if original in self._entries() else self._path(original).read_text()
            def quoted(m):
                if not m[0].startswith('"'):return m[0]
                val=m[1]
                if val in mapping:return '"'+str(mapping[val]).replace('\\','/')+'"'
                if val=='/var/cache/bind':return '"'+str(cache).replace('\\','/')+'"'
                if val.startswith('/etc/bind/'):
                    raise ValueError('Ontbrekende BIND-afhankelijkheid: '+val)
                return m[0]
            text=re.sub(r'"([^"\n]+)"|//[^\n]*|/\*[\s\S]*?\*/|\#[^\n]*',quoted,text)
            self._write(target,text.encode(),0o600)
        main=mapping.get('/etc/bind/named.conf')
        if not main:raise ValueError('named.conf ontbreekt')
        for name,path in self.zones():
            if path not in mapping:
                raise ValueError('Zonepad buiten beheerde absolute BIND-boom: '+path)
            text=self.read(path,True) if path in self._entries() else self._path(path).read_text()
            self._zone_checks(path,text,name)
            self._run(['named-checkzone',name,str(mapping[path])])
        self._run(['named-checkconf','-z',str(main)])

    @_normal_mutation()
    def new_zone(self,kind,zone,filename):
        if kind not in ('forward','reverse','voorwaarts','omgekeerd'):raise ValueError('Kies forward/reverse')
        zone=zone.rstrip('.').lower()
        if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]+',zone) or len(zone)>253:raise ValueError('Ongeldige zonenaam')
        if kind in ('reverse','omgekeerd') and not zone.endswith(('.in-addr.arpa','.ip6.arpa')):raise ValueError('Reverse-zone moet in-addr.arpa/ip6.arpa zijn')
        if '/' in filename or not filename.startswith('db.'):raise ValueError('Alleen db.bestandsnaam')
        path='/etc/bind/zones/'+filename;self._allowed(path)
        with self._lock():
            if any(z==zone or p==path for z,p in self.zones()) or self._path(path).exists():raise ValueError('Zone/bestand bestaat reeds')
            serial=datetime.now(timezone.utc).strftime('%Y%m%d')+'01'
            nameserver='ns.'+zone+'.'
            for existing_zone,existing_path in self.zones():
                try:
                    records=self.read(existing_path,True)
                    found=re.search(r'^\s*[^;\s]+\s+(?:IN\s+)?NS\s+(\S+)',records,re.I|re.M)
                    if found:
                        nameserver=found[1] if found[1].endswith('.') else found[1]+'.'+existing_zone+'.'
                        break
                except (OSError,ValueError):continue
            text=('; ============================================================\n'
                  '; NIEUWE DNS-ZONE: '+zone+'\n'
                  '; Bestand: '+path+'\n'
                  '; Werkkopie: opslaan activeert niets. Controleer, bekijk diff en pas toe.\n'
                  '; SOA-serienummer verhogen na iedere inhoudelijke wijziging.\n'
                  '; $TTL is de cacheduur in seconden; SOA beschrijft de zonebeheerder.\n'
                  '; NS verwijst naar de bestaande DNS-server: '+nameserver+'\n'
                  '; Een nieuw NS-doel binnen deze zone vereist ook een echt A/AAAA-record.\n'
                  '; Korte namen horen bij deze zone; volledige namen eindigen met een punt.\n'
                  '; Templates zijn commentaar. Vul eerst alle <...>-velden in.\n'
                  '; Verwijder daarna alleen de eerste ; van de gekozen recordregel.\n'
                  '; ============================================================\n'
                  '$TTL 300\n@ IN SOA '+nameserver+' hostmaster.'+zone+'. (\n'
                  '    '+serial+' ; serienummer\n'
                  '    3600       ; refresh\n'
                  '    600        ; retry\n'
                  '    86400      ; expire\n'
                  '    300 )      ; negatieve cacheduur\n'
                  '@ IN NS '+nameserver+'\n')
            for index in range(1,4):
                if kind in ('reverse','omgekeerd'):
                    text+='\n; PTR-TEMPLATE '+str(index)+' - NIET ACTIEF\n; <ADRESDEEL> IN PTR <VOLLEDIGE-HOSTNAAM>.\n'
                else:
                    text+='\n; A-TEMPLATE '+str(index)+' - NIET ACTIEF\n; <KORTE-NAAM> IN A <IPV4-ADRES>\n'
                    text+='; CNAME-TEMPLATE '+str(index)+' - NIET ACTIEF\n; <ALIAS> IN CNAME <BESTAANDE-HOSTNAAM>.\n'
            self._write(Path(self.stage(path)),text.encode(),0o644)
            local=Path(self.stage(LOCAL));self._write(local,(local.read_text()+'\nzone "'+zone+'" { type master; file "'+path+'"; };\n').encode())
        return path

    def _firewall_config(self,text):
        parser=configparser.ConfigParser(interpolation=None,strict=True)
        try:parser.read_string(text)
        except configparser.Error as exc:raise ValueError('Ongeldige firewall-INI: '+str(exc)) from exc
        allowed_server={'interface','bestemming'};allowed_policy={'inkomend','uitgaand'}
        if parser.has_section('server') and set(parser['server'])-allowed_server:raise ValueError('Onbekende serversleutel')
        if parser.has_section('beleid') and set(parser['beleid'])-allowed_policy:raise ValueError('Onbekende beleidssleutel')
        interface=parser.get('server','interface',fallback='')
        if interface and not re.fullmatch(r'[A-Za-z0-9_.:-]{1,32}',interface):raise ValueError('Ongeldige interface')
        dest=parser.get('server','bestemming',fallback='any')
        if dest!='any':dest=str(ipaddress.ip_address(dest))
        policies=(parser.get('beleid','inkomend',fallback='deny'),parser.get('beleid','uitgaand',fallback='allow'))
        if policies!=('deny','allow'):raise ValueError('Defaultbeleid wijzigen wordt geweigerd; bestaande defaults behouden')
        result={};explicit=set();ssh=[]
        for section in parser.sections():
            if section in ('server','beleid'):continue
            if not re.fullmatch(r'(regel_[A-Za-z0-9_-]+|uitbreiding_[A-Za-z0-9_-]+)',section):raise ValueError('Onbekende regelsectie '+section)
            cfg=parser[section]
            if set(cfg)-{'actief','omschrijving','actie','richting','bronnen','protocollen','poorten','verwijderen'}:raise ValueError('Onbekende regelsleutel')
            active=cfg.get('actief','nee');remove=cfg.get('verwijderen','nee')
            if active not in ('ja','nee') or remove not in ('ja','nee'):raise ValueError('actief/verwijderen vereist ja/nee')
            if remove=='ja':explicit.add(section)
            if active=='nee':continue
            if remove=='ja':raise ValueError('Regel kan niet tegelijk actief en verwijderd zijn')
            action=cfg.get('actie','allow');direction=cfg.get('richting','in')
            if action not in ('allow','deny','reject','limit') or direction not in ('in','out'):raise ValueError('Ongeldige actie/richting')
            sources=[s.strip() for s in cfg.get('bronnen','any').split(',')]
            protocols=[s.strip() for s in cfg.get('protocollen','tcp').split(',')]
            ports=[s.strip() for s in cfg.get('poorten','').split(',')]
            commands=[]
            for source in sources:
                if source!='any':source=str(ipaddress.ip_network(source,strict=False))
                for proto in protocols:
                    if proto not in ('tcp','udp'):raise ValueError('Protocol vereist tcp of udp')
                    for port in ports:
                        if not re.fullmatch(r'\d{1,5}(?::\d{1,5})?',port):raise ValueError('Ongeldige poort')
                        nums=[int(n) for n in port.split(':')]
                        if any(not 1<=n<=65535 for n in nums) or nums!=sorted(nums):raise ValueError('Ongeldig poortbereik')
                        argv=['ufw',action,direction]
                        if interface:argv+=['on',interface]
                        argv+=['proto',proto,'from',source,'to',dest,'port',port]
                        commands.append(argv)
                        if action in ('allow','limit') and direction=='in' and proto=='tcp' and nums[0]<=22<=nums[-1]:ssh.append((source,dest,interface))
            result[section]=commands
        flat=[tuple(c) for commands in result.values() for c in commands]
        if len(flat)!=len(set(flat)):raise ValueError('Dubbele uitgewerkte firewallregel; veilige verwijdering niet mogelijk')
        if not ssh:raise ValueError('Beschermde actieve SSH-beheerregel ontbreekt')
        return result,explicit,ssh

    @staticmethod
    def _rule_key(argv):
        # Canonicalize UFW's own show-added output, whose token order differs
        # from our fixed argv. Unrecognized rules remain outside our ownership.
        try:
            if argv[0]!='ufw' or argv[1] not in ('allow','deny','reject','limit'):return None
            def value(key,default):return argv[argv.index(key)+1] if key in argv else default
            if 'route' in argv:return None
            if argv.count('port')>1:return None
            if 'port' in argv and ('to' not in argv or argv.index('port')<argv.index('to')):return None
            source=value('from','any');dest=value('to','any')
            source=str(ipaddress.ip_network(source,strict=False)) if source!='any' else source
            dest=str(ipaddress.ip_network(dest,strict=False)) if dest!='any' else dest
            return (argv[1],'out' if 'out' in argv else 'in',value('on',''),value('proto','any'),source,dest,value('port',''))
        except (ValueError,IndexError):return None

    def _live_firewall(self,declared):
        text=self._run(['ufw','show','added']);actual=set();unknown=[]
        for line in text.splitlines():
            if not line.startswith('ufw '):continue
            try:key=self._rule_key(shlex.split(line))
            except ValueError:key=None
            if key:actual.add(key)
            else:unknown.append(line)
        for section,commands in declared.items():
            for command in commands:
                if self._rule_key(command) not in actual:raise ValueError('INI-baselineregel ontbreekt in werkelijke UFW-config: '+section)
        return actual,unknown

    @staticmethod
    def _rules_overlap(a,b):
        # Keys: action, direction, interface, protocol, source, destination, port.
        if a[1]!=b[1] or (a[2] and b[2] and a[2]!=b[2]) or (a[3]!='any' and b[3]!='any' and a[3]!=b[3]):return False
        for idx in (4,5):
            if a[idx]=='any' or b[idx]=='any':continue
            na,nb=ipaddress.ip_network(a[idx]),ipaddress.ip_network(b[idx])
            if na.version!=nb.version or not na.overlaps(nb):return False
        def bounds(value):
            if not value:return (1,65535)
            if not re.fullmatch(r'\d+(?::\d+)?',value):return (1,65535)
            parts=[int(x) for x in value.split(':')];return parts[0],parts[-1]
        amin,amax=bounds(a[6]);bmin,bmax=bounds(b[6])
        return amin<=bmax and bmin<=amax

    def _firewall_plan(self):
        old,_,oldssh=self._firewall_config(self.read(FW))
        actual,unknown=self._live_firewall(old)
        new,explicit,newssh=self._firewall_config(self.read(FW,True))
        if not set(oldssh)<=set(newssh):raise ValueError('SSH-beheerbereik mag niet verdwijnen of vernauwen')
        for name in old:
            if name not in new and name not in explicit:raise ValueError('Verwijderen vereist behouden sectie met actief=nee en verwijderen=ja: '+name)
        before={self._rule_key(c):c for commands in old.values() for c in commands}
        desired={self._rule_key(c):c for commands in new.values() for c in commands}
        additions=[c for k,c in desired.items() if k not in before]
        removals=[c for k,c in before.items() if k not in desired]
        retained=actual-(before.keys()-desired.keys())
        future=retained|desired.keys()
        for command in additions:
            candidate=self._rule_key(command)
            if unknown and candidate[0] in ('deny','reject'):raise ValueError('Onbekende externe UFW-regel blokkeert automatische deny/reject-volgordeanalyse')
            for other in future:
                opposite=(candidate[0] in ('deny','reject'))!=(other[0] in ('deny','reject'))
                if opposite and self._rules_overlap(candidate,other):raise ValueError('Overlappende allow/deny-regels; volgordeconflict vereist gerichte aanpassing')
        return additions,removals

    def firewall_details(self):
        with self._lock():
            additions,removals=self._firewall_plan()
            declared,_,_=self._firewall_config(self.read(FW))
            managed={self._rule_key(c) for commands in declared.values() for c in commands}
            external=[]
            for line in self._run(['ufw','show','added']).splitlines():
                if not line.startswith('ufw '):continue
                try:key=self._rule_key(shlex.split(line))
                except ValueError:key=None
                if key is None or key not in managed:external.append(line)
            current,_,_=self._firewall_config(self.read(FW));draft,_,_=self._firewall_config(self.read(FW,True))
            modified=[name+': '+str(len(current[name]))+' oude / '+str(len(draft[name]))+' nieuwe uitgewerkte regels' for name in current.keys() & draft.keys() if current[name]!=draft[name]]
            return {'add':[' '.join(c) for c in additions],'modify':modified,
                    'remove':[' '.join(c) for c in removals],'external':external}

    def firewall_diff(self):
        with self._lock():
            add,delete=self._firewall_plan()
            return '\n'.join(['+ '+' '.join(c) for c in add]+['- '+' '.join(c) for c in delete]) or 'Geen wijzigingen aan actieve UFW-regels.'

    def validate(self,scope):
        self._check_scope(scope)
        with self._lock():
            selected=self._selected(scope);self._drift(selected)
            if scope in ('dhcp','all'):self._kea()
            if scope in ('dns','all'):self._dns()
            if scope in ('firewall','all'):self._firewall_plan()
        return 'Syntaxis en lokale consistentie gecontroleerd; geen clienttest uitgevoerd.'

    def diff(self,scope):
        with self._lock():
            parts=[]
            for path in self._selected(scope):
                parts.extend(difflib.unified_diff((self._bytes(path) or b'').decode().splitlines(True),self.read(path,True).splitlines(True),fromfile=path,tofile='werkkopie'+path))
            if scope in ('firewall','all'):parts.append(self.firewall_diff())
            return ''.join(parts) or 'Geen tekstverschillen.'

    def _scope_paths(self,scope):
        paths=[]
        if scope in ('dhcp','all'):paths.append(KEA)
        if scope in ('dns','all'):
            paths.extend((OPT,LOCAL));paths.extend('/'+str(p.relative_to(self.root)).replace('\\','/') for p in self._path('/etc/bind/zones').glob('db.*') if p.is_file())
        if scope in ('firewall','all'):paths.extend((FW,*UFW))
        return sorted(set(paths)|set(self._selected(scope)))

    def _backup(self,scope,paths=None):
        self._check_scope(scope)
        ident=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'-'+uuid.uuid4().hex[:12]
        folder=self._backups/ident;folder.mkdir(mode=0o700)
        manifest={'id':ident,'scope':scope,'created_at':datetime.now(timezone.utc).isoformat(),'directory':str(folder),'files':{}}
        for path in paths or self._scope_paths(scope):
            p=self._path(path);data=self._bytes(path)
            manifest['files'][path]={'hash':digest(data),'mode':stat.S_IMODE(p.stat().st_mode) if data is not None else 0o644,'exists':data is not None,'uid':p.stat().st_uid if data is not None else 0,'gid':p.stat().st_gid if data is not None else 0}
            if data is not None:self._write(folder/path.lstrip('/'),data)
        manifest['paths']=list(manifest['files']);self._save(folder/'manifest.json',manifest)
        return ident

    @_normal_mutation('backup')
    def backup(self,scope='all'):
        with self._lock():return self._backup(scope)

    def backups(self,scope='all'):
        self._check_scope(scope)
        with self._lock():
            result=[]
            for folder in sorted(self._backups.iterdir(),reverse=True):
                self._statepath(folder)
                if folder.is_dir():
                    meta=self._json(folder/'manifest.json',{})
                    if meta and (scope=='all' or meta['scope'] in (scope,'all')):result.append(meta)
            return result

    def _backupdata(self,ident):
        if not isinstance(ident,str) or not re.fullmatch(r'\d{8}T\d{6}-[a-f0-9]{12}',ident):raise ValueError('Ongeldig backup-ID')
        folder=self._backups/ident;meta=self._json(folder/'manifest.json',{})
        if not meta or meta.get('id')!=ident:raise ValueError('Backup ontbreekt')
        self._check_scope(meta.get('scope'))
        contents={}
        for path,entry in meta['files'].items():
            if path not in UFW:self._allowed(path)
            data=self._statepath(folder/path.lstrip('/')).read_bytes() if entry['exists'] else None
            if digest(data)!=entry['hash']:raise ValueError('Backup-integriteit mislukt')
            contents[path]=(data,entry['mode'],entry.get('uid'),entry.get('gid'))
        return meta,contents

    def compare_backup(self,backup_id):
        with self._lock():
            meta,contents=self._backupdata(backup_id)
            parts=[]
            for path,(data,mode,uid,gid) in contents.items():
                current=self._bytes(path)
                parts.extend(difflib.unified_diff((current or b'').decode().splitlines(True),(data or b'').decode().splitlines(True),fromfile=path,tofile='backup:'+backup_id+path))
            return ''.join(parts) or 'Backup en actieve bestanden zijn gelijk.'

    def _restorefiles(self,contents):
        for path,(data,mode,uid,gid) in contents.items():
            p=self._path(path)
            if data is None:p.unlink(missing_ok=True)
            else:self._write(p,data,mode,uid,gid)

    def _reload(self,scopes):
        for scope in ('dhcp','dns','firewall'):
            if scope not in scopes:continue
            if scope=='firewall':
                self._run(['ufw','reload']);out=self._run(['ufw','status','verbose'])
                if 'Status: active' not in out:raise ValueError('UFW niet actief')
            else:
                service='kea-dhcp4-server' if scope=='dhcp' else 'named'
                if scope=='dhcp':
                    since=time.time()
                    self._run(['systemctl','kill','--kill-whom=main','--signal=HUP',service])
                    deadline=time.monotonic()+8
                    while True:
                        log=self._run(['journalctl','-u',service,'--since=@'+format(since,'.6f'),'--no-pager','-o','cat'])
                        if any(word in log for word in ('DHCP4_CONFIG_LOAD_FAIL','DHCP4_PARSER_FAIL','DHCP4_CONFIG_SYNTAX_WARNING')):raise ValueError('Kea-herconfiguratie meldt fout/waarschuwing: '+log[-2000:])
                        if 'DHCP4_CONFIG_COMPLETE' in log:break
                        if time.monotonic()>=deadline:raise ValueError('Nieuwe Kea-configuratie niet bevestigd in dienstlog')
                        time.sleep(.2)
                else:self._run(['systemctl','reload',service])
                self._run(['systemctl','is-active','--quiet',service])

    def pending_firewall(self):
        with self._lock():return self._json(self.state/'pending-firewall.json',None)

    def _arm_firewall(self,backup_id):
        if self.pending_firewall():raise ValueError('Vorige firewallwijziging wacht op bevestiging/herstel')
        token=uuid.uuid4().hex;unit='labbeheer-rollback-'+token
        pending={'token':token,'backup':backup_id,'unit':unit,'deadline':time.time()+120}
        self._save(self.state/'pending-firewall.json',pending)
        try:self._run(['systemd-run','--unit='+unit,'--on-active=120s','--timer-property=AccuracySec=1s','--property=Restart=on-failure','--property=RestartSec=5s','--property=StartLimitIntervalSec=0',sys.executable,str(Path(__file__).absolute()),'--rollback-firewall',token])
        except Exception:
            self._statepath(self.state/'pending-firewall.json').unlink(missing_ok=True);raise
        return pending

    def confirm_firewall(self,token):
        with self._lock():
            pending=self.pending_firewall()
            if not pending or pending['token']!=token or time.time()>=pending['deadline']:raise ValueError('Geen geldige lopende firewallbevestiging')
            self._run(['systemctl','stop',pending['unit']+'.timer'])
            self._statepath(self.state/'pending-firewall.json').unlink()
        return 'Firewallwijziging bevestigd; terugroltimer gestopt.'

    def rollback_firewall(self,token):
        # systemd callback waits for an in-flight apply transaction rather than
        # losing the watchdog when the normal nonblocking manager lock is held.
        with self._lock(wait=180):
            pending=self.pending_firewall()
            if not pending or pending['token']!=token:return 'Geen bijbehorende pending wijziging.'
            _,contents=self._backupdata(pending['backup'])
            self._restorefiles({p:v for p,v in contents.items() if self._scope(p)=='firewall'})
            self._reload({'firewall'})
            self._statepath(self.state/'pending-firewall.json').unlink()
        return 'Firewall automatisch hersteld uit gecontroleerde backup.'

    @_normal_mutation('apply')
    def apply(self,scope):
        self._check_scope(scope)
        with self._lock():
            if scope in ('firewall','all') and self.pending_firewall():raise ValueError('Bevestig/herstel eerst de lopende firewallwijziging')
            snapshots={p:self._draftpath(p).read_bytes() for p in self._selected(scope)}
            self.validate(scope);selected=self._selected(scope);self._drift(selected)
            for p in selected:
                if p not in snapshots:snapshots[p]=self._draftpath(p).read_bytes()
                elif self._draftpath(p).read_bytes()!=snapshots[p]:raise ValueError('Werkkopie gewijzigd tijdens validatie: '+p)
            changed={p:e for p,e in selected.items() if digest(self._draftpath(p).read_bytes())!=e['hash']}
            if not changed:return 'Geen gewijzigde bestanden; niets geactiveerd.'
            fw=FW in changed;add,delete=self._firewall_plan() if fw else ([],[])
            if fw:
                status=self._run(['ufw','status','verbose'])
                if 'Status: active' not in status or 'deny (incoming)' not in status or 'allow (outgoing)' not in status:raise ValueError('Actief UFW-baselinebeleid niet bevestigd')
            paths=set(changed)
            if fw:paths.update(UFW)
            backup_id=self._backup(scope,sorted(paths));_,before=self._backupdata(backup_id)
            pending=self._arm_firewall(backup_id) if fw else None
            scopes={self._scope(p) for p in changed}
            mutation_started=False
            try:
                # Recheck after validators and timer setup immediately before writes.
                self._drift(selected)
                for p,data in snapshots.items():
                    if self._draftpath(p).read_bytes()!=data:raise ValueError('Werkkopie gewijzigd na validatie: '+p)
                mutation_started=True
                for p,e in changed.items():self._write(self._path(p),snapshots[p],e['mode'],e.get('uid'),e.get('gid'))
                if fw:
                    for cmd in add:self._run(cmd)
                    for cmd in delete:self._run(['ufw','--force','delete',*cmd[1:]])
                self._reload(scopes)
            except (Exception,KeyboardInterrupt) as exc:
                recovery='';recovered=False
                if mutation_started:
                    try:self._restorefiles(before);self._reload(scopes);recovered=True;recovery='Vorige bestanden en lokale diensten hersteld.'
                    except Exception as rollback:recovery='HERSTEL NIET BEVESTIGD: '+str(rollback)
                else:
                    recovered=True;recovery='Geen beheerde wijziging uitgevoerd; externe toestand behouden.'
                if pending and recovered:
                    # Remove the recovery authority before stopping the timer: a
                    # racing/retrying callback must not overwrite an external edit
                    # after a transaction aborted before its first managed write.
                    try:
                        self._statepath(self.state/'pending-firewall.json').unlink(missing_ok=True)
                        self._run(['systemctl','stop',pending['unit']+'.timer'])
                    except Exception as stop:recovery+=' Timer stoppen niet bevestigd: '+str(stop)
                raise ValueError(str(exc)+'\n'+recovery) from exc
            entries=self._entries()
            for p in selected:self._draftpath(p).unlink(missing_ok=True);entries.pop(p,None)
            self._save(self._manifest,entries)
            return 'Bestanden toegepast; lokale dienstcontrole geslaagd. Backup: '+backup_id+('. Firewall binnen 120 seconden expliciet bevestigen.' if fw else '')+' Geen clienttest uitgevoerd.'

    @_normal_mutation('restore')
    def restore(self,backup_id):
        with self._lock():
            if self.pending_firewall():raise ValueError('Eerst lopende firewallwijziging afhandelen')
            meta,contents=self._backupdata(backup_id)
            if self._entries():raise ValueError('Eerst bestaande werkkopieën toepassen of verwerpen')
            # UFW raw state is used only for automatic transaction rollback. User
            # restores replay the INI delta against current UFW, preserving unknowns.
            if any(data is None for p,(data,mode,uid,gid) in contents.items() if p not in UFW):raise ValueError('Backup bevat bestandsverwijdering; herstel vraagt handmatige afhankelijksheidscontrole')
            try:
                for p,(data,mode,uid,gid) in contents.items():
                    if p in UFW:continue
                    if p.startswith('/etc/bind/zones/db.') and self._bytes(p) is not None and data!=self._bytes(p):
                        current=self._serial(self._bytes(p).decode())
                        text=data.decode();self._serial(text)
                        text=re.sub(r'(\bSOA\s+\S+\s+\S+\s+\(?\s*)\d+',lambda m:m[1]+str((current+1)%4294967296),text,count=1,flags=re.I)
                        data=text.encode()
                    if p==FW:
                        current=configparser.ConfigParser(interpolation=None);current.read_string(self.read(FW))
                        restored=configparser.ConfigParser(interpolation=None);restored.read_string(data.decode())
                        for section in current.sections():
                            if section not in ('server','beleid') and section not in restored:
                                restored[section]=dict(current[section]);restored[section]['actief']='nee';restored[section]['verwijderen']='ja'
                        import io
                        buf=io.StringIO();restored.write(buf);data=buf.getvalue().encode()
                    self._write(Path(self.stage(p)),data,mode)
                return self.apply(meta['scope'])
            except Exception:
                # Leave reviewable failed restore drafts; never bypass normal validation.
                raise


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--rollback-firewall':
        try:print(Manager().rollback_firewall(sys.argv[2]))
        except Exception as exc:print('Automatisch firewallherstel mislukt: '+str(exc),file=sys.stderr);sys.exit(1)
    else:print('Gebruik beheer of --rollback-firewall TOKEN',file=sys.stderr);sys.exit(2)
