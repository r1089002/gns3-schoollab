#!/usr/bin/env python3
"""Zabbix Linux menus met dezelfde terminalbediening als DHCP/DNS."""
from pathlib import Path
import argparse, json, os, re, shutil, socket, subprocess, sys
import terminal as t
from core import Manager, SERVER, AGENT, FW, READONLY
Menu,leaf,Navigation=t.Menu,t.leaf,t.Navigation

def changes(scope):
    return Menu(scope+'_changes','Controleren en toepassen',tuple(leaf(scope+'_'+a,title,a+':'+scope) for a,title in [('validate','Configuratie controleren'),('diff','Verschillen bekijken'),('apply','Wijzigingen toepassen'),('discard','Werkkopie verwerpen')]))
def configmenu(scope,title,path):
    return Menu(scope,title,(leaf(scope+'_view','Configuratie bekijken','view:'+path,path),leaf(scope+'_edit','Configuratie bewerken','edit:'+path,path),changes(scope),leaf(scope+'_help','Uitleg en blanco voorbeelden','help:'+scope,path)))
def diagmenu(key,title,options):
    return Menu(key,title,tuple(leaf(key+'_'+name,label,'diag:'+name,path) for name,label,path in options))
def menu_tree():
    return Menu('main','ZABBIX / LINUX BEHEER',(
        diagmenu('status','Status en werking controleren', [('health','Diensten en actuele status','systemd'),('working','Web, database en recente meetgegevens','http://10.4.5.66/zabbix/'),('listeners','Luisterende poorten','ss'),('agent','Eigen agent testen',AGENT)]),
        Menu('config','Zabbix-configuratie beheren',(configmenu('zabbix','Zabbix Server',SERVER),configmenu('agent','Linux-agent',AGENT),leaf('config_workflow','Uitleg bewerken en toepassen','help:workflow'))),
        Menu('web','Webinterface en database controleren',(
            leaf('web_check','Webinterface en Apache controleren','diag:web',READONLY[0]),
            leaf('web_config','Apache-configuratie bekijken','view:'+READONLY[0],READONLY[0]),
            leaf('web_php','Frontend-configuratie bekijken','view:'+READONLY[1],READONLY[1]),
            leaf('db_check','Databaseverbinding en tabellen controleren','diag:db','MySQL zabbix'),
            leaf('db_history','Recente monitoringgegevens controleren','diag:history','MySQL history_uint'),
            leaf('web_help','Wat beheer je via de webinterface','help:web'))),
        diagmenu('network','Netwerk, DNS en tijd controleren', [('network','IP-adressen en routes','ens3'),('dns','DNS-instellingen en naamomzetting','resolvectl'),('gateway','Gateway bereiken','10.4.5.126'),('time','Tijd en synchronisatie controleren','timedatectl')]),
        Menu('firewall','Firewall beheren',(
            leaf('fw_status','Status en standaardbeleid','diag:firewall','UFW'),
            leaf('fw_rules','Actieve en voorbereide regels tonen','diag:fw_rules','UFW'),
            leaf('fw_view','Beheerconfiguratie bekijken','view:'+FW,FW),
            leaf('fw_edit','Firewallregels bewerken als werkkopie','edit:'+FW,FW),changes('firewall'),
            leaf('fw_help','Uitleg beheer, monitoring en herstel','help:firewall',FW))),
        diagmenu('logs','Logs bekijken en problemen onderzoeken', [('log_server','Zabbix Server-log','/var/log/zabbix/zabbix_server.log'),('log_agent','Zabbix Agent-log','/var/log/zabbix/zabbix_agentd.log'),('log_web','Apache-log','journalctl -u apache2'),('log_db','MySQL-log','journalctl -u mysql'),('log_system','Systeemfouten en schijfruimte','journalctl / df'),('audit','Beheerwijzigingen en laatste resultaat','/var/lib/zabbixbeheer/history.jsonl')]),
        Menu('backups','Back-up maken of herstellen',tuple(leaf('backup_'+a,title,'backup:'+a,'/var/lib/zabbixbeheer') for a,title in [('full','Volledige database- en configuratiebackup maken'),('list','Volledige backups tonen'),('verify','Backupintegriteit controleren'),('config','Configuratiebackup maken'),('compare','Configuratiebackup vergelijken'),('restore','Configuratie herstellen'),('database','Database en bijbehorende configs herstellen'),('help','Uitleg back-ups en herstel')])),
        Menu('guide','Handleiding en serverinformatie',tuple(leaf('help_'+k,label,'help:'+k) for k,label in [('paths','Server en bestandspaden'),('workflow','Bewerken, controleren en toepassen'),('zabbix','Zabbix Server en voorbeelden'),('agent','Agent en voorbeelden'),('colors','Editor en kleuren'),('recovery','Herstel en beperkingen')]))))

HELP={
'paths':'''ZABBIX-BRU | 10.4.5.66/26 | gateway 10.4.5.126 | ens3
Linux-login: admin. Bestaand account ubuntu blijft behouden.
Webinterface: http://10.4.5.66/zabbix/ | webaccount Admin.
Server: /etc/zabbix/zabbix_server.conf
Klassieke agent: /etc/zabbix/zabbix_agentd.conf
Apache: /etc/zabbix/apache.conf (hier alleen bekijken)
Frontend: /etc/zabbix/web/zabbix.conf.php (bevat wachtwoord)
Werkkopieen, backups en resultaten: /var/lib/zabbixbeheer (alleen root)
Menu: /usr/local/sbin/beheer | opnieuw openen: ./beheer.sh in je home.''',
'workflow':'''1. Kies Bekijken voor de actieve config, of Bewerken voor een werkkopie.
2. Pas alleen de gewenste regels aan. Laat voorbeelden met # uitgeschakeld.
3. Sla op en sluit Nano met F2 of Ctrl+X. Opslaan activeert nog niets.
4. Controleer de configuratie en bekijk de verschillen.
5. Toepassen vereist TOEPASSEN. Eerst backup, dan native controle en dienstcontrole.
Fouten of externe wijzigingen blokkeren toepassen. Bij mislukte activatie volgt herstel.
Wijzig een blok tegelijk. Controleer daarna Web, database en recente meetgegevens.
Hosts, templates, triggers en dashboards beheer je via de webinterface.
B/Esc keert terug, 0 sluit het menu en brengt je in /home/admin. In Nano is 0 een cijfer.
Niet-interactieve SSH en bestaande accounts blijven bruikbaar.''',
'zabbix':'''Zabbix Server verwerkt de monitoring en schrijft naar de database.
De bestaande DBName, DBUser en DBPassword horen bij de lokale installatie.
Verander database of credentials alleen via een apart migratieplan.
Timeout, CacheSize en LogSlowQueries zijn unieke parameters: wijzig de bestaande
actieve regel; voeg nooit een tweede actieve regel met dezelfde sleutel toe.
Onderin de config staan drie blanco voorbeelden met # en <INVULVELD>.
Verwijder # pas nadat je de uitleg hebt gelezen en de waarde hebt ingevuld.
Grote cachewaarden kosten RAM. Nieuwe hosts voeg je toe in de webinterface.''',
'agent':'''Dit is zabbix-agent (zabbix_agentd), geen agent2.
Server bepaalt welke servers passief mogen opvragen; ServerActive bepaalt het
doel van actieve checks. Hostname moet overeenkomen met de Zabbix-hostnaam.
Drie blanco voorbeelden staan als commentaar in de config. Wijzig de bestaande
regel als een sleutel al actief is. UserParameter kan systeemcommando's uitvoeren;
voeg alleen zelf gecontroleerde scripts toe. Nooit opdrachten uit onbekende bron.''',
'firewall':'''UFW is gecontroleerd geactiveerd op 21 oktober 2026.
Status hierboven en bij Status toont de werkelijk uitgelezen toestand.
SSH (TCP22) en webbeheer (TCP80): alleen PC-ADMIN 10.4.5.3 naar 10.4.5.66.
Inkomend/doorgestuurd standaard blokkeren, uitgaand toestaan. Loopback,
antwoordverkeer en bestaande ICMP/IPv6-basisregels blijven behouden.
SNMP-monitoring is UITGAAND UDP161 naar de Cisco-toestellen. De lokale agent,
Zabbix-server en MySQL hebben geen externe 10050/10051/3306-uitzondering nodig.
Drie blanco uitbreidingen blijven actief=nee. Bewerken maakt een werkkopie.
Controleer en bekijk verschillen. TOEPASSEN start een terugroltimer van 120s.
Open daarna een NIEUWE SSH-verbinding en webaanmelding vanaf PC-ADMIN.
Bevestig pas na bereikbaarheid en monitoring; zonder token volgt herstel.
SSH- en bestaande HTTP/HTTPS-beheerregels mogen niet verdwijnen of vernauwen.
Verwijderen van andere regels: actief=nee EN verwijderen=ja in dezelfde sectie.
Als UFW onverwacht inactief is, stopt toepassen; het menu zet UFW nooit blind aan.''',
'web':'''Open http://10.4.5.66/zabbix/ in de beheerbrowser.
Voeg hosts, SNMP-interfaces, templates, triggers en dashboards daar toe.
Dit Linux-menu controleert diensten, HTTP, MySQL en recente history.
HTTP 200 alleen bewijst geen geldige login of gegevens van alle hosts.
Apache en frontend-configs kun je hier bekijken. Databasewachtwoorden niet
fotograferen of delen. Web-, PHP- of MySQL-wijzigingen vragen gerichte controle.''',
'colors':'''Hetzelfde leesbare Nano-profiel bij bekijken en bewerken.
Lichtgrijs: uitleg/commentaar. Cyaan: sleutels. Groen: waarden/IP-adressen.
Geel: getallen en invulvelden. Heldere koppen: uitgecommentarieerde voorbeelden.
Regelnummers en visueel afbreken helpen lezen; de oorspronkelijke syntax blijft.
Bekijken is --view en schrijft niets. F2 of Ctrl+X sluit Nano; daarna 0 naar CLI.''',
'recovery':'''Volledige backup: consistente MySQL-dump plus configs, alleen root op de server.
Databaseherstel overschrijft de bestaande gegevens en stopt tijdelijk Server en
Apache. Vereist DATABASE HERSTELLEN, integriteitscontrole en een veiligheidsbackup.
Bij een fout wordt de veiligheidsbackup teruggezet; controleer de werking daarna.
UFW blijft bij databaseherstel behouden. Configherstel gebruikt normale validatie.
Geen automatische OS-upgrades, database-import van het installatiepakket of VM-reset.
Kopieer periodiek afgeschermde backups naar aparte opslag; lokale backup alleen
beschermt niet tegen schijfverlies. Dit menu plant zelf geen externe backups.''',
'backup':'''Kies Volledige backup voor database + configs. Configuratiebackup alleen
bevat GEEN monitoringdatabase. Alleen root kan backups lezen.
Controleer het backup-ID en de integriteit voordat je herstelt.
Configherstel maakt eerst een backup en loopt door dezelfde controles.
Databaseherstel stopt de schrijvende applicaties en maakt eerst een volledige
veiligheidsbackup; vereist DATABASE HERSTELLEN. Historische gegevens worden
teruggezet naar het gekozen tijdstip. Eerst concepten afhandelen.
De herstelmethode wordt bij oplevering in een tijdelijke database getest.'''}

BANNER=(r' _____    _    ____  ____ _____  __',r'|__  /   / \  | __ )| __ )_ _\ \/ /',r'  / /   / _ \ |  _ \|  _ \| | \  /',r' / /__ / ___ \| |_) | |_) | | /  \ ',r'/_____/_/   \_\____/|____/___/_/\_\ ',r'         L I N U X   B E H E E R')

def syntax_for(path):return 'lab-firewall' if path==FW else 'lab-apache' if path==READONLY[0] else 'lab-php' if path==READONLY[1] else 'lab-zabbix'

COMMANDS={
 'working':[['curl','--max-time','10','-sS','-o','/dev/null','-w','HTTP %{http_code}','http://127.0.0.1/zabbix/'],['mysql','-NBe',"SELECT COUNT(*) AS hosts FROM zabbix.hosts; SELECT MAX(clock), UNIX_TIMESTAMP()-MAX(clock) AS age_seconds FROM zabbix.history_uint;"]],
 'web':[['apache2ctl','configtest'],['php','-l',READONLY[1]],['curl','--max-time','10','-sS','-o','/dev/null','-w','HTTP %{http_code}','http://127.0.0.1/zabbix/']],
 'db':[['mysql','-NBe',"SELECT VERSION(); SELECT COUNT(*) AS tables_count FROM information_schema.tables WHERE table_schema='zabbix'; SELECT COUNT(*) AS hosts FROM zabbix.hosts;"]],
 'history':[['mysql','-NBe',"SELECT FROM_UNIXTIME(MAX(clock)),UNIX_TIMESTAMP()-MAX(clock) AS age_seconds FROM zabbix.history_uint;"]],
 'agent':[['zabbix_agentd','-t','agent.ping','-c',AGENT]],
 'listeners':[['ss','-lntup']], 'network':[['ip','-brief','address'],['ip','route']],
 'dns':[['resolvectl','status'],['getent','hosts','zabbix.allsafe.test']],
 'gateway':[['ping','-c','3','-W','2','10.4.5.126']],
 'time':[['timedatectl','status'],['timedatectl','timesync-status']],
 'firewall':[['ufw','status','verbose']], 'fw_rules':[['ufw','status','numbered'],['ufw','show','added']],
 'log_server':[['tail','-n','100','/var/log/zabbix/zabbix_server.log']],
 'log_agent':[['tail','-n','100','/var/log/zabbix/zabbix_agentd.log']],
 'log_web':[['journalctl','-u','apache2','-n','80','--no-pager']], 'log_db':[['journalctl','-u','mysql','-n','80','--no-pager']],
 'log_system':[['journalctl','-p','err','-n','50','--no-pager'],['df','-h']]}

class Diagnostics(t.Diagnostics):
    def health(self):
        return {'captured_at':t.timestamp(),'hostname':socket.gethostname(),'scope':'lokale diensten; afzonderlijke functionele test nodig','checks':[self.command(['systemctl','is-active',s]) for s in ('zabbix-server','zabbix-agent','mysql','apache2')]+[self.command(['ufw','status'])],'network':self.command(['ip','-brief','address','show','dev','ens3'])}
def service_states(health):
    result=[]
    for label,row in zip(('Server','Agent','MySQL','Apache','UFW'),health['checks']):
        value=row['output'].strip();ok=row['returncode']==0
        first=value.splitlines()[0] if value else ''
        active=ok and first in ('active','Status: active')
        state='actief' if active else 'inactief' if 'inactive' in value else 'niet bevestigd'
        result.append({'label':label,'state':state,'kind':'success' if active else 'attention','source':row['source']})
    return result

def menu_inventory():
    out=[]
    def visit(node,route):
        out.append({'id':node.key,'title':node.title,'action':node.action,'path':node.path,'route':route})
        for i,child in enumerate(node.children,1):visit(child,route+[i])
    visit(menu_tree(),[]);return out

class TerminalUI(t.TerminalUI):
    def _nano(self,path,filename,readonly=False):
        nano=shutil.which('nano')
        if not nano:raise ValueError('Nano ontbreekt')
        args=[nano,'--rcfile=/usr/local/lib/zabbixbeheer/editor.nanorc','--syntax='+syntax_for(path),'--linenumbers','--constantshow','--softwrap','--atblanks','--tabsize=2','--tabstospaces']
        if readonly:args+=['--view']
        args+=['--',str(filename)]
        t.curses.def_prog_mode();t.curses.endwin()
        try:return subprocess.run(args,check=False).returncode
        finally:
            t.curses.reset_prog_mode();t.curses.curs_set(0);self.screen.keypad(True);self.screen.clear();self.screen.refresh()
    def view_config(self,path):
        if path not in (SERVER,AGENT,FW,*READONLY):raise ValueError('Pad niet toegestaan')
        if path not in READONLY:self.manager.read(path)
        self._nano(path,self.manager._path(path),readonly=True)
        self.status='Bekijken gesloten; actieve configuratie behouden.'
    def investigate(self,kind):
        if kind=='health':
            self.refresh_health();text=json.dumps(self.health,indent=2,ensure_ascii=False)
        elif kind=='audit':text=self.manager.history()
        else:
            if kind not in COMMANDS:raise ValueError('Onbekende controle')
            text='\n\n'.join(self.command_text(a) for a in COMMANDS[kind])
        _,text=self.manager._safe_result('Controle',text)
        self.remember('health','Controle '+kind,text+'\n\nMomentopname. Een fout of oude history betekent dat de werking verder onderzocht moet worden.')
    def backup_action(self,action):
        if action=='help':self.viewer('Backup en herstel',HELP['backup']);return
        if action=='full':self.remember('backup','Volledige backup',json.dumps(self.manager.full_backup(),indent=2));return
        if action in ('list','verify','database'):
            backups=self.manager.snapshots()
            if action=='list':self.viewer('Volledige backups',json.dumps(backups,indent=2));return
            index=self.pick('Volledige backup kiezen',[(b['id']+' '+b['created_at'],'database + configs') for b in backups])
            if index is None:return
            ident=backups[index]['id']
            if action=='verify':self.manager.verify_snapshot(ident);self.remember('backup','Integriteit','Gzip, SHA256 en configuratiebestanden gecontroleerd: '+ident);return
            if self.confirm('Database OVERSCHRIJVEN met '+ident+'; Server en Apache stoppen tijdelijk','DATABASE HERSTELLEN'):
                self.remember('backup','Databaseherstel',self.manager.restore_database(ident))
            return
        if action=='config':self.remember('backup','Configbackup (zonder database)',self.manager.backup('all'));return
        backups=self.manager.backups('all');index=self.pick('Configuratiebackup kiezen',[(b['id']+' '+b['scope'],'configs; geen database') for b in backups])
        if index is None:return
        ident=backups[index]['id']
        if action=='compare':self.viewer('Configuratieverschil',self.manager.compare_backup(ident))
        elif self.confirm('Configuratie herstellen uit '+ident,'HERSTELLEN'):self.remember('backup','Configuratieherstel',self.manager.restore(ident))
    def post_firewall(self):
        pending=self.manager.pending_firewall()
        if not pending:return
        self.viewer('Bereikbaarheid bevestigen','Test vanaf PC-ADMIN een nieuwe SSH-verbinding naar 10.4.5.66 en meld opnieuw aan op http://10.4.5.66/zabbix/. Controleer ook verse monitoringgegevens.\nBevestig alleen als alle controles slagen. Zonder token volgt automatisch herstel binnen 120 seconden.\n'+json.dumps(pending,indent=2))
        if not self.nav.exited:
            token=self.prompt('Token na geslaagde SSH-, web- en monitoringcontrole')
            if token:self.viewer('Firewall',self.manager.confirm_firewall(token))
    def dispatch(self,item):
        action,_,arg=item.action.partition(':')
        if action=='diag':self.investigate(arg)
        elif action=='backup':self.backup_action(arg)
        elif action=='view':self.view_config(arg)
        else:super().dispatch(item)

# Configure the shared presentation layer once; DHCP's installed files are untouched.
t.menu_tree=menu_tree;t.BANNER=BANNER;t.HELP=HELP;t.Diagnostics=Diagnostics;t.service_states=service_states
t.menu_inventory=menu_inventory;t.make_manager=lambda root:Manager(root);t.TerminalUI=TerminalUI
def main(argv=None):return t.main(argv)
if __name__=='__main__':raise SystemExit(main())
