"""Zabbix adapter op de beproefde staging/lock/backup-engine van DHCP/DNS."""
from pathlib import Path
from contextlib import contextmanager
import difflib, gzip, hashlib, json, os, re, subprocess, sys, time, uuid, glob
import engine

SERVER='/etc/zabbix/zabbix_server.conf'
AGENT='/etc/zabbix/zabbix_agentd.conf'
FW='/etc/zabbixbeheer/firewall.ini'
READONLY=('/etc/zabbix/apache.conf','/etc/zabbix/web/zabbix.conf.php')
engine.SCOPES=('zabbix','agent','firewall','all')
engine.FW=FW

class Manager(engine.Manager):
    @staticmethod
    def _allowed(path):
        if path not in (SERVER,AGENT,FW):raise ValueError('Pad buiten bewerkbare allowlist')
    @staticmethod
    def _scope(path):
        if path==SERVER:return 'zabbix'
        if path==AGENT:return 'agent'
        if path==FW or path in engine.UFW:return 'firewall'
        raise ValueError('Onbekend configuratiepad')
    @staticmethod
    def _result_group(group):
        if group not in (*engine.SCOPES,'health','backup','diagnostics','manual'):raise ValueError('Onbekende resultaatgroep')
        return group
    @staticmethod
    def _safe_result(title,text):
        text=re.sub(r'(?im)^(\s*(?:DBPassword|TLSPSK|TLSPSKIdentity|TLSKeyFile|TLSPSKFile)\s*=).*',r'\1[GEMASKEERD]',str(text))
        return engine.Manager._safe_result(title,text)
    def _scope_paths(self,scope):
        self._check_scope(scope)
        return [p for p in (SERVER,AGENT,FW,*engine.UFW) if scope=='all' or self._scope(p)==scope]
    def _dependencies(self):
        folder=self._path('/etc/zabbix')
        return {'/'+str(p.relative_to(self.root)).replace('\\','/'):engine.digest(p.read_bytes()) for p in folder.rglob('*') if p.is_file() and not p.name.startswith('.zabbixbeheer-check-') and not p.is_symlink()}
    @engine._normal_mutation()
    def stage(self,path):
        if self._json(self.state/'initial-firewall.json',None):raise ValueError('Eerste firewallactivering loopt; wacht op bevestiging/herstel')
        with self._lock():
            new=path not in self._entries();result=super().stage(path)
            if new and path in (SERVER,AGENT):
                entries=self._entries();entries[path]['zabbix_dependencies']=self._dependencies();self._save(self._manifest,entries)
            return result
    def _drift(self,entries):
        super()._drift(entries)
        for entry in entries.values():
            if 'zabbix_dependencies' in entry and entry['zabbix_dependencies']!=self._dependencies():
                raise ValueError('Externe Zabbix-config of include gewijzigd sinds openen; concept opnieuw vergelijken')
    @contextmanager
    def checkfile(self,path):
        # Native validator runs under the service user's privileges. Only the
        # random temporary file is group readable; saved drafts stay root-only.
        folder=self._path('/etc/zabbix');folder.mkdir(parents=True,exist_ok=True)
        target=folder/('.zabbixbeheer-check-'+uuid.uuid4().hex+'.conf')
        gid=self._path(path).stat().st_gid
        self._write(target,self.read(path,True).encode(),0o640,0,gid)
        try:yield str(target)
        finally:target.unlink(missing_ok=True)
    def _config_check(self,path):
        text=self.read(path,True);keys={}
        for line in text.splitlines():
            line=line.strip()
            if not line or line.startswith('#'):continue
            if '=' not in line:raise ValueError('Elke actieve regel vereist Sleutel=Waarde')
            key,value=line.split('=',1)
            if not re.fullmatch('[A-Za-z][A-Za-z0-9]*',key) or not value.strip():raise ValueError('Ongeldige of lege configuratieregel')
            if re.search(r'<[^>]+>',value):raise ValueError('Vul actieve placeholders eerst in; voorbeelden blijven commentaar')
            if key in keys and key not in ('Include','LoadModule','UserParameter','Alias'):raise ValueError('Dubbele configuratiesleutel: '+key)
            keys[key]=value
            if key=='Include':
                if not value.startswith('/etc/zabbix/') or '..' in Path(value).parts or not value.endswith('.conf'):raise ValueError('Includes uitsluitend .conf-bestanden binnen /etc/zabbix')
                for match in glob.glob(str(self.root/value.lstrip('/'))):
                    self._path('/'+str(Path(match).relative_to(self.root)).replace('\\','/'))
        # Included files are kept external; their bytes are captured as validation
        # dependencies so an external edit cannot race activation.
        if path==SERVER:
            if keys.get('DBName','zabbix')!='zabbix' or keys.get('DBHost','localhost') not in ('localhost','127.0.0.1',''):
                raise ValueError('Databaseverhuizing vereist apart migratieplan; bestaande lokale database behouden')
        with self.checkfile(path) as name:
            args=['zabbix_server','-T','-c',name] if path==SERVER else ['zabbix_agentd','-t','agent.ping','-c',name]
            output=self._run(args)
            if path==AGENT and '[u|1]' not in output:raise ValueError('Agentconfig-test gaf geen geldige agent.ping')
        if path==SERVER:self._database_credentials(keys)
    def _database_credentials(self,keys):
        # mysql CLI reads credentials from a short-lived root-only option file.
        # No password appears in command arguments, output or saved results.
        name=self._statepath(self.state/('.dbcheck-'+uuid.uuid4().hex+'.cnf'))
        def quoted(value):return '"'+value.replace('\\','\\\\').replace('"','\\"')+'"'
        values={'user':keys.get('DBUser','zabbix'),'password':keys.get('DBPassword',''),'host':keys.get('DBHost','localhost') or 'localhost','database':keys.get('DBName','zabbix')}
        if keys.get('DBPort'):values['port']=keys['DBPort']
        if keys.get('DBSocket'):values['socket']=keys['DBSocket']
        self._write(name,('[client]\n'+''.join(k+'='+quoted(v)+'\n' for k,v in values.items())).encode())
        try:
            try:result=self._run(['mysql','--defaults-extra-file='+str(name),'-NBe','SELECT 1; SELECT COUNT(*) FROM hosts;'])
            except ValueError:raise ValueError('Databaseverbinding met de ingestelde Zabbix-credentials mislukt') from None
            if not result.strip().startswith('1'):raise ValueError('Databasecontrole gaf geen geldig resultaat')
        finally:name.unlink(missing_ok=True)
    def _firewall_plan(self):
        status=self._run(['ufw','status'])
        old,_,_=self._firewall_config(self.read(FW));new,_,_=self._firewall_config(self.read(FW,True))
        def webkeys(rules):
            return {self._rule_key(c) for rows in rules.values() for c in rows if c[1] in ('allow','limit') and self._rule_key(c)[1]=='in' and self._rule_key(c)[3]=='tcp' and self._rule_key(c)[6] in ('80','443')}
        if not webkeys(old)<=webkeys(new):raise ValueError('HTTP/HTTPS-beheerbereik mag niet verdwijnen of vernauwen; voeg eerst een gecontroleerde beheerroute toe')
        if 'Status: inactive' in status:
            if old==new:return [],[]
            return [c for v in new.values() for c in v],[]
        return super()._firewall_plan()
    def validate(self,scope):
        self._check_scope(scope)
        with self._lock():
            self._drift(self._selected(scope))
            for path in (SERVER,AGENT):
                if scope in (self._scope(path),'all'):self._config_check(path)
            if scope in ('firewall','all'):self._firewall_plan()
        return 'Configuratiesyntaxis gecontroleerd. Dit bewijst nog geen monitoring. UFW-activering is geen menuactie.'
    def _reload(self,scopes):
        for scope,service in [('zabbix','zabbix-server'),('agent','zabbix-agent')]:
            if scope in scopes:
                self._run(['systemctl','restart',service])
                self._run(['systemctl','is-active','--quiet',service])
                time.sleep(.3)
                self._run(['systemctl','is-active','--quiet',service])
        if 'firewall' in scopes:
            self._run(['ufw','reload'])
            if 'Status: active' not in self._run(['ufw','status']):raise ValueError('UFW niet actief')
    def apply(self,scope):
        with self.editing():
            if self._json(self.state/'initial-firewall.json',None):raise ValueError('Eerste firewallactivering loopt; wacht op bevestiging/herstel')
            if scope in ('firewall','all') and FW in self._selected(scope):
                if self.read(FW,True)!=self.read(FW) and 'Status: inactive' in self._run(['ufw','status']):
                    raise ValueError('UFW is inactief. Concept bewaard; activering vereist een afzonderlijk beoordeeld firewallplan.')
            return super().apply(scope)
    def _arm_firewall(self,backup_id):
        # Engine uses its own __file__ for the watchdog; route to this adapter.
        old=engine.__file__
        try:
            engine.__file__=__file__
            return super()._arm_firewall(backup_id)
        finally:engine.__file__=old
    def snapshots(self):
        folder=self.state/'snapshots';folder.mkdir(mode=0o700,exist_ok=True)
        self._statepath(folder)
        return [json.loads(self._statepath(p/'manifest.json').read_text()) for p in sorted(folder.iterdir(),reverse=True) if p.is_dir() and self._statepath(p/'manifest.json').exists()]
    @staticmethod
    def _snapshot_allowed(name):
        if name in READONLY:return
        if name.startswith('/etc/zabbix/') and name.endswith('.conf') and name not in (SERVER,AGENT) and '..' not in Path(name).parts:return
        raise ValueError('Onveilig aanvullend backuppad')
    def _snapshot_paths(self):
        paths=set(READONLY)
        for file in self._path('/etc/zabbix').rglob('*.conf'):
            if file.is_file() and not file.name.startswith('.zabbixbeheer-check-'):
                name='/'+str(file.relative_to(self.root)).replace('\\','/')
                if name not in (SERVER,AGENT):
                    self._snapshot_allowed(name);self._path(name);paths.add(name)
        return sorted(paths)
    def _verify_snapshot_layout(self,meta):
        if set(meta.get('readonly',{}))!=set(self._snapshot_paths()):
            raise ValueError('Include-bestandsset is sinds backup gewijzigd; eerst afzonderlijk beoordelen, geen database overschreven')
    def verify_snapshot(self,ident):
        if not re.fullmatch(r'\d{8}T\d{6}-[a-f0-9]{12}',ident):raise ValueError('Ongeldig backup-ID')
        folder=self._statepath(self.state/'snapshots'/ident)
        meta=self._json(folder/'manifest.json',{})
        if meta.get('id')!=ident:raise ValueError('Backup ontbreekt')
        self._backupdata(meta['config'])
        sql=self._statepath(folder/'zabbix.sql.gz')
        if hashlib.sha256(sql.read_bytes()).hexdigest()!=meta['database_sha256']:raise ValueError('Database-integriteit mislukt')
        with gzip.open(sql,'rb') as f:
            while f.read(1024*1024):pass
        for name,item in meta.get('readonly',{}).items():
            self._snapshot_allowed(name)
            if hashlib.sha256(self._statepath(folder/name.lstrip('/')).read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Webconfig-integriteit mislukt')
        return meta,sql
    def full_backup(self):
        if self.root!=Path('/').absolute():raise ValueError('Databasebackup uitsluitend op eigen server')
        with self.editing(),self._lock():
            # All application tables must support a consistent transaction.
            foreign=self._run(['mysql','-NBe',"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='zabbix' AND table_type='BASE TABLE' AND engine <> 'InnoDB'"])
            if foreign.strip()!='0':raise ValueError('Niet-transactionele tabellen gevonden; afzonderlijke backupmethode nodig')
            config=self._backup('all');ident=config
            folder=self.state/'snapshots'/ident;folder.mkdir(parents=True,mode=0o700)
            self._statepath(folder)
            sql=folder/'zabbix.sql.gz'
            fd=os.open(sql,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            try:
                with os.fdopen(fd,'wb') as stream:
                    p=subprocess.Popen(['mysqldump','--single-transaction','--quick','--hex-blob','--skip-lock-tables','--routines','--events','--triggers','zabbix'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                    with gzip.GzipFile(fileobj=stream,mode='wb') as zipped:
                        for block in iter(lambda:p.stdout.read(1024*1024),b''):zipped.write(block)
                    error=p.stderr.read();rc=p.wait()
                    if rc:raise ValueError('Databasebackup mislukt; geen volledig snapshot geregistreerd')
                readonly={}
                for name in self._snapshot_paths():
                    src=self._path(name);data=src.read_bytes();st=src.stat()
                    self._write(folder/name.lstrip('/'),data)
                    readonly[name]={'sha256':hashlib.sha256(data).hexdigest(),'mode':st.st_mode&511,'uid':st.st_uid,'gid':st.st_gid}
                meta={'id':ident,'created_at':engine.datetime.now(engine.timezone.utc).isoformat(),'config':config,'database':'zabbix','database_sha256':hashlib.sha256(sql.read_bytes()).hexdigest(),'database_bytes':sql.stat().st_size,'readonly':readonly,'method':'mysqldump single-transaction; alle tabellen InnoDB'}
                self._save(folder/'manifest.json',meta)
                self.verify_snapshot(ident);self._audit('backup','all',self._scope_paths('all'),ident)
                return meta
            except BaseException:
                # Incomplete snapshots lack manifest and never appear as usable.
                if 'p' in locals() and p.poll() is None:p.kill();p.wait()
                (folder/'manifest.json').unlink(missing_ok=True)
                raise
    def _import_database(self,sql,database='zabbix'):
        if database!='zabbix' and not re.fullmatch('zabbixbeheer_proef_[a-f0-9]{8}',database):raise ValueError('Onveilige databasedoelnaam')
        # No SQL dump, password or CLI credential goes into logs or argv.
        with gzip.open(sql,'rb') as stream:
            p=subprocess.Popen(['mysql',database],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                for block in iter(lambda:stream.read(1024*1024),b''):p.stdin.write(block)
                p.stdin.close();err=p.stderr.read();rc=p.wait()
            except BaseException:p.kill();p.wait();raise
            if rc:raise ValueError('Database-import mislukt; inhoud niet naar uitvoer geschreven')
    def restore_database(self,ident):
        if self.root!=Path('/').absolute():raise ValueError('Databaseherstel uitsluitend op eigen server')
        with self.editing(),self._lock():
            if self._entries() or self.pending_firewall():raise ValueError('Eerst concepten en lopende firewallwijziging afhandelen')
            meta,sql=self.verify_snapshot(ident)
            self._verify_snapshot_layout(meta)
            for service in ('zabbix-server','apache2','mysql'):self._run(['systemctl','is-active','--quiet',service])
            safety=self.full_backup();_,safe_sql=self.verify_snapshot(safety['id'])
            try:
                self._run(['systemctl','stop','zabbix-server','apache2'])
                self._import_database(sql)
                self._restore_snapshot_configs(meta)
                self._run(['systemctl','start','zabbix-server','apache2'])
                self._working()
            except (Exception,KeyboardInterrupt) as exc:
                try:
                    self._run(['systemctl','stop','zabbix-server','apache2']);self._import_database(safe_sql)
                    self._restore_snapshot_configs(safety);self._run(['systemctl','start','zabbix-server','apache2']);self._working()
                except Exception as recover:raise ValueError('Herstel en veiligheidsherstel niet bevestigd. Veiligheidsbackup '+safety['id']) from recover
                raise ValueError('Herstel mislukt; veiligheidsbackup teruggezet: '+safety['id']) from exc
            self._audit('restore','all',self._scope_paths('all'),ident)
            return 'Database en bijbehorende Zabbix/webconfigs hersteld. Veiligheidsbackup: '+safety['id']+'. UFW niet teruggedraaid. Controleer hosts en recente meetgegevens in de webinterface.'
    def _restore_snapshot_configs(self,meta):
        _,data=self._backupdata(meta['config'])
        self._restorefiles({p:v for p,v in data.items() if p in (SERVER,AGENT)})
        for name,item in meta.get('readonly',{}).items():
            self._snapshot_allowed(name)
            content=self._statepath(self.state/'snapshots'/meta['id']/name.lstrip('/')).read_bytes()
            self._write(self._path(name),content,item['mode'],item['uid'],item['gid'])
        for path in (SERVER,AGENT):self._config_check(path)
        self._run(['apache2ctl','configtest']);self._run(['php','-l',READONLY[1]])
        self._run(['systemctl','restart','zabbix-agent'])
    def _working(self):
        for service in ('mysql','zabbix-server','zabbix-agent','apache2'):self._run(['systemctl','is-active','--quiet',service])
        code=self._run(['curl','--max-time','10','-sS','-o','/dev/null','-w','%{http_code}','http://127.0.0.1/zabbix/'])
        if code.strip()!='200':raise ValueError('Webinterface niet HTTP 200')
        self._run(['mysql','-NBe','SELECT COUNT(*) FROM zabbix.hosts'])

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--rollback-firewall':print(Manager().rollback_firewall(sys.argv[2]))
    else:raise SystemExit('Start via beheer')
