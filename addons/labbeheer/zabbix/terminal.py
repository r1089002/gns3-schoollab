#!/usr/bin/env python3
"""Gedeelde terminalbediening overgenomen uit DHCP/DNS-beheer."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import csv
import datetime as dt
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import textwrap
import time
from dataclasses import dataclass

try:
    import curses
except ImportError:
    curses = None

KEA = '/etc/kea/kea-dhcp4.conf'
LEASES = '/var/lib/kea/kea-leases4.csv'
OPTIONS = '/etc/bind/named.conf.options'
LOCAL = '/etc/bind/named.conf.local'
FORWARD = '/etc/bind/zones/db.allsafe.test'
REVERSE = '/etc/bind/zones/db.10.4.5'
FIREWALL = '/etc/labbeheer/firewall.ini'
ACTIONS = {'view', 'edit', 'leases', 'validate', 'diff', 'apply', 'discard', 'zonepick', 'newzone', 'dnstest', 'last', 'fw', 'fw_diff', 'diag', 'backup', 'help', 'noop'}



@dataclass(frozen=True)
class Menu:
    key: str
    title: str
    children: tuple = ()
    action: str = ''
    path: str = ''


def leaf(key, title, action, path=''):
    return Menu(key, title, action=action, path=path)


def change_menu(scope, title):
    return Menu(scope + '_check', title, (
        leaf(scope + '_validate', 'Configuratie controleren', 'validate:' + scope),
        leaf(scope + '_diff', 'Verschillen bekijken', 'diff:' + scope),
        leaf(scope + '_apply', 'Wijzigingen toepassen', 'apply:' + scope),
        leaf(scope + '_discard', 'Werkkopieen verwerpen', 'discard:' + scope)))


def menu_tree():
    leases = Menu('dhcp_leases', 'DHCP leases', (
        leaf('leases_active', 'Actieve leases', 'leases:active', LEASES),
        leaf('leases_group', 'Per netwerk / subnet', 'leases:groups', LEASES),
        leaf('leases_search', 'Zoeken op IP, MAC of hostnaam', 'leases:search', LEASES),
        leaf('leases_utilization', 'Poolgebruik en vrije adressen', 'leases:usage', KEA),
        leaf('leases_refresh', 'Leases opnieuw uitlezen', 'leases:refresh', LEASES)))
    fwactive = Menu('firewall_active', 'Actieve firewallregels', tuple(leaf('firewall_' + key, title, 'fw:' + key, 'UFW (actief)') for key, title in (
        ('status', 'Status en standaardbeleid'), ('rules', 'Alle regels genummerd'), ('ssh', 'SSH / beheer'), ('dhcp', 'DHCP'), ('dns', 'DNS'), ('raw', 'Volledige ruwe uitvoer'))))
    fwdiff = Menu('firewall_differences', 'Firewallverschillen', tuple(leaf('firewall_diff' if key == 'full' else 'firewall_diff_' + key, title, 'fw_diff:' + key, FIREWALL) for key, title in (
        ('add', 'Toevoegingen'), ('modify', 'Wijzigingen'), ('remove', 'Verwijderingen'), ('external', 'Externe / onbeheerde regels'), ('full', 'Volledig verschil'))))
    fwcheck = Menu('firewall_check', 'Firewall controleren en toepassen', (
        leaf('firewall_validate', 'INI en regels controleren', 'validate:firewall', FIREWALL),
        leaf('firewall_impact', 'Impact en beheerpad bekijken', 'fw_diff:full', FIREWALL),
        leaf('firewall_apply', 'Toepassen en bereikbaarheid bevestigen', 'apply:firewall', FIREWALL),
        leaf('firewall_discard', 'Werkkopie verwerpen', 'discard:firewall', FIREWALL)))
    fwreach = Menu('firewall_reach', 'Firewall bereikbaarheid', tuple(leaf('firewall_reach_' + key, title, 'last:firewall' if key == 'last' else 'diag:fw_' + key) for key, title in (
        ('listeners', 'Luisterende poorten'), ('ssh', 'SSH / beheertoegang'), ('dhcp', 'DHCP / relaypad'), ('dns', 'DNS UDP en TCP'), ('log', 'Firewalllog'), ('last', 'Laatste resultaat'))))
    dnsadvanced = Menu('dns_advanced', 'DNS-zones beheren - geavanceerd', (
        leaf('dns_local_view', 'Zonedefinities bekijken', 'view:' + LOCAL, LOCAL),
        leaf('dns_local_edit', 'Zonedefinities bewerken', 'edit:' + LOCAL, LOCAL),
        leaf('dns_zones', 'Zone kiezen: bekijken / bewerken / controleren', 'zonepick', '/etc/bind/zones/'),
        leaf('dns_new', 'Nieuw forward- of reverse-zonebestand', 'newzone', '/etc/bind/zones/'),
        leaf('dns_all_validate', 'Alle DNS-configuratie controleren', 'validate:dns')))
    dnstests = Menu('dns_tests', 'Naamomzetting testen', tuple(leaf('dns_' + key, title, 'last:dns' if key == 'last' else 'dnstest:' + key) for key, title in (
        ('a', 'Naam naar IP (A)'), ('ptr', 'IP naar naam (PTR)'), ('cname', 'Alias (CNAME)'), ('tcp', 'UDP en TCP vergelijken'), ('access', 'Toegang en geweigerde bron'), ('last', 'Laatste testresultaat'))))
    dhcpdiag = Menu('problem_dhcp', 'DHCP probleemonderzoek', (
        leaf('problem_dhcp_service', 'Dienststatus', 'diag:dhcp_service'),
        leaf('problem_dhcp_validate', 'Configuratie controleren', 'validate:dhcp'),
        leaf('problem_dhcp_leases', 'Leases opnieuw uitlezen', 'leases:refresh', LEASES),
        leaf('problem_dhcp_logs', 'DHCP-log', 'diag:dhcp_logs'),
        leaf('problem_dhcp_client', 'Client / relay / VLAN onderzoeken', 'diag:dhcp_client')))
    logs = Menu('problem_logs', 'Logboeken', tuple(leaf('logs' if key == 'change' else 'logs_' + key, title, 'diag:' + key + '_logs') for key, title in (
        ('dhcp', 'DHCP'), ('dns', 'DNS'), ('fw', 'Firewall'), ('change', 'Laatste beheerwijziging'))))
    return Menu('main', 'ZABBIX / LINUX BEHEER', (
        Menu('dhcp', 'DHCP - IP-adressen automatisch uitdelen', (
            leaf('dhcp_view', 'Configuratie bekijken', 'view:' + KEA, KEA),
            leaf('dhcp_edit', 'Configuratie bewerken', 'edit:' + KEA, KEA), leases, change_menu('dhcp', 'Controleren en toepassen'))),
        Menu('dns', 'DNS - namen aan IP-adressen koppelen', (
            leaf('dns_forward', 'Namen en IP-adressen bewerken', 'edit:' + FORWARD, FORWARD),
            leaf('dns_reverse', 'IP-adressen naar namen bewerken', 'edit:' + REVERSE, REVERSE),
            leaf('dns_options', 'Toegestane DNS-netwerken bewerken', 'edit:' + OPTIONS, OPTIONS), dnsadvanced, change_menu('dns', 'Configuratie controleren en toepassen'), dnstests)),
        Menu('firewall', 'Firewall - verbindingen toestaan of blokkeren', (fwactive, leaf('firewall_edit', 'Beheerconfiguratie bewerken', 'edit:' + FIREWALL, FIREWALL), fwdiff, fwcheck, fwreach)),
        Menu('problem', 'Werking controleren / probleem onderzoeken', (
            leaf('health', 'Dienststatus / algemene gezondheid', 'diag:health'), dhcpdiag,
            leaf('problem_dns', 'DNS-onderzoek', 'diag:dns'), leaf('problem_fw', 'Firewall-onderzoek', 'diag:firewall'),
            leaf('network', 'Netwerk / adressen / routes', 'diag:network'), logs)),
        Menu('backups', 'Back-up maken of terugzetten', tuple(leaf('backup_' + key, title, 'backup:' + key, '/var/lib/labbeheer/backups') for key, title in (
            ('list', 'Backups tonen'), ('create', 'Backup maken'), ('compare', 'Backup vergelijken met actief'), ('restore', 'Backup herstellen'), ('last', 'Laatste resultaat')))),
        Menu('guide', 'Handleiding en serverinformatie', tuple(leaf('help' if key == 'paths' else 'help_' + key, title, 'help:' + key) for key, title in (
            ('paths', 'Server en bestandspaden'), ('dhcp', 'DHCP / pools / leases'), ('dns', 'DNS / records / zones'), ('firewall', 'Firewall / eigen INI'), ('newnet', 'Een nieuw netwerk voorbereiden'), ('workflow', 'Bewerken / controleren / toepassen / herstel'))))))


def menu_inventory():
    result = []
    def visit(node, route):
        result.append({'id': node.key, 'title': node.title, 'route': route, 'path': node.path, 'action': node.action, 'children': [c.key for c in node.children]})
        for n, child in enumerate(node.children, 1):
            visit(child, route + [n])
    visit(menu_tree(), [])
    return result


class Navigation:
    def __init__(self, tree):
        self.stack = [[tree, 0]]
        self.number = ''
        self.exited = False

    @property
    def current(self):
        return self.stack[-1][0]

    @property
    def selected(self):
        return self.stack[-1][1]

    def choose(self, n):
        self.number = ''
        if not 1 <= n <= len(self.current.children):
            return None
        child = self.current.children[n - 1]
        self.stack[-1][1] = n - 1
        if child.children:
            self.stack.append([child, 0])
        return child

    def feed(self, key):
        if key == '0' and not self.number:
            self.exited = True
        elif key in ('B', 'b', 'ESC'):
            self.number = ''
            if len(self.stack) > 1:
                self.stack.pop()
        elif key in ('UP', 'DOWN', 'HOME', 'END'):
            self.number = ''
            n = len(self.current.children)
            if key == 'HOME': self.stack[-1][1] = 0
            elif key == 'END': self.stack[-1][1] = n - 1
            else: self.stack[-1][1] = (self.selected + (1 if key == 'DOWN' else -1)) % n
        elif key == 'BACKSPACE':
            self.number = self.number[:-1]
        elif key == 'ENTER':
            return self.choose(int(self.number) if self.number else self.selected + 1)
        elif isinstance(key, str) and len(key) == 1 and key.isascii() and key.isdigit():
            self.number += key
            options = [str(n) for n in range(1, len(self.current.children) + 1) if str(n).startswith(self.number)]
            if len(options) == 1 and options[0] == self.number:
                return self.choose(int(self.number))
            if not options:
                self.number = ''
        return None


class TextInput:
    def __init__(self, value=''):
        self.value, self.cursor = value, len(value)
        self.cancelled = self.done = False

    def feed(self, key):
        if key == 'ESC': self.cancelled = True
        elif key == 'ENTER': self.done = True
        elif key == 'LEFT': self.cursor = max(0, self.cursor - 1)
        elif key == 'RIGHT': self.cursor = min(len(self.value), self.cursor + 1)
        elif key == 'HOME': self.cursor = 0
        elif key == 'END': self.cursor = len(self.value)
        elif key == 'BACKSPACE' and self.cursor:
            self.value = self.value[:self.cursor - 1] + self.value[self.cursor:]
            self.cursor -= 1
        elif key == 'DELETE': self.value = self.value[:self.cursor] + self.value[self.cursor + 1:]
        elif isinstance(key, str) and len(key) == 1 and key.isprintable() and len(self.value) < 512:
            self.value = self.value[:self.cursor] + key + self.value[self.cursor:]
            self.cursor += 1


def timestamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def diagnostic(argv, timeout=15):
    result = {'captured_at': timestamp(), 'source': ' '.join(argv), 'returncode': None, 'output': ''}
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False, env={**os.environ, 'LC_ALL': 'C', 'SYSTEMD_PAGER': 'cat', 'PAGER': 'cat'})
        result.update(returncode=proc.returncode, output=(proc.stdout + proc.stderr).strip())
    except (OSError, subprocess.TimeoutExpired) as exc:
        result['output'] = 'Niet bevestigd: ' + str(exc)
    return result


def format_diagnostic(result):
    rc = 'niet bevestigd' if result['returncode'] is None else str(result['returncode'])
    return f"Tijd (UTC): {result['captured_at']}\nBron: {result['source']}\nRetourcode: {rc}\n\n{result['output']}"


def service_states(health):
    """Only positive live evidence receives the active/success label."""
    states = []
    for index, label in enumerate(('DHCP', 'DNS', 'Firewall')):
        result = health.get('checks', [])[index] if index < len(health.get('checks', [])) else {}
        output = result.get('output', '').strip()
        rc = result.get('returncode')
        active = output == 'active' if index < 2 else bool(re.search(r'^Status: active\s*$', output, re.M))
        if rc == 0 and active:
            state, kind = 'actief', 'success'
        elif rc is None or output in ('', 'unknown', 'not-found'):
            state, kind = 'niet bevestigd', 'attention'
        else:
            state = output.splitlines()[0] if index < 2 and output in ('inactive', 'failed', 'activating', 'deactivating') else 'inactief / fout'
            kind = 'attention' if state in ('activating', 'deactivating') else 'error'
        states.append({'label': label, 'state': state, 'kind': kind, 'source': result.get('source', '')})
    return states


class Diagnostics:
    def __init__(self, root='/'):
        self.root = Path(root).resolve()

    def command(self, argv):
        if self.root != Path('/').resolve():
            return {'captured_at': timestamp(), 'source': ' '.join(argv), 'returncode': None, 'output': 'niet bevestigd: geisoleerde root; hostopdrachten uitgeschakeld'}
        return diagnostic(argv)

    def file(self, path):
        candidate = self.root / path.lstrip('/')
        if candidate.is_symlink() or not candidate.resolve().is_relative_to(self.root):
            raise ValueError('Pad buiten toegestane root of symbolische link')
        return candidate.read_text(encoding='utf-8', errors='replace')

    def health(self):
        return {'captured_at': timestamp(), 'hostname': socket.gethostname(), 'scope': 'lokale server; clientpad niet bevestigd', 'checks': [self.command(['systemctl', 'is-active', service]) for service in ('kea-dhcp4-server', 'named')] + [self.command(['ufw', 'status'])], 'network': self.command(['ip', '-brief', 'address', 'show', 'dev', 'ens3'])}


def parse_leases(text, now=None):
    now = time.time() if now is None else now
    latest = {}
    for row in csv.DictReader(io.StringIO(text)):
        if not row.get('address') or row.get('address') == 'address': continue
        try:
            ipaddress.ip_address(row['address'])
            expires, state = int(row.get('expire', '0')), int(row.get('state', '0'))
        except (ValueError, TypeError): continue
        row['status'] = 'active' if state == 0 and expires > now else ('expired' if state == 0 else 'other')
        row['expires_utc'] = dt.datetime.fromtimestamp(expires, dt.timezone.utc).isoformat(timespec='seconds')
        latest[row['address']] = row
    return sorted(latest.values(), key=lambda row: ipaddress.ip_address(row['address']))


def lease_groups(rows):
    groups = {}
    for row in rows:
        group = groups.setdefault(row.get('subnet_id', '?'), {'active': 0, 'expired': 0, 'other': 0})
        group[row['status']] += 1
    return groups


def filter_leases(rows, query):
    return [row for row in rows if query.casefold() in ' '.join(str(v) for v in row.values()).casefold()]


def strip_json_comments(text):
    return re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*[\s\S]*?\*/', lambda m: m.group(1) or '', text)


def pool_summary(text):
    doc = json.loads(strip_json_comments(text))
    result = []
    for subnet in doc.get('Dhcp4', {}).get('subnet4', []):
        ranges, capacity = [], 0
        for item in subnet.get('pools', []):
            pool = item['pool'].strip()
            if '-' in pool:
                first, last = [ipaddress.ip_address(s.strip()) for s in pool.split('-', 1)]
                capacity += max(0, int(last) - int(first) + 1)
            else:
                capacity += ipaddress.ip_network(pool, strict=False).num_addresses
            ranges.append(pool)
        result.append({'id': str(subnet.get('id', '?')), 'subnet': subnet.get('subnet', '?'), 'capacity': capacity, 'pools': ranges})
    return result


def group_firewall(text):
    groups = {k: [] for k in ('Beheer / SSH', 'DHCP', 'DNS', 'Overig / onveranderd')}
    for line in text.splitlines():
        if not re.search(r'\b(?:ALLOW|DENY|REJECT|LIMIT)\b', line): continue
        destination = re.split(r'\b(?:ALLOW|DENY|REJECT|LIMIT)\b', re.sub(r'^\s*\[\s*\d+\]\s*', '', line))[0].strip()
        key = 'Beheer / SSH' if re.match(r'22(?:/|\s|$)', destination) else 'DHCP' if re.match(r'6[78](?:/|\s|$)', destination) else 'DNS' if re.match(r'53(?:/|\s|$)', destination) else 'Overig / onveranderd'
        groups[key].append(line)
    return groups


HELP = {
    'paths': '''SERVER EN PADEN
Ubuntu 24.04 - DHCP-DNS-UBUNTU
Interface ens3; server 10.4.5.65/26; gateway 10.4.5.126.
DHCP: /etc/kea/kea-dhcp4.conf (kea-dhcp4-server)
Leases: /var/lib/kea/kea-leases4.csv
DNS opties: /etc/bind/named.conf.options (named)
Zonedefinities: /etc/bind/named.conf.local
Forward: /etc/bind/zones/db.allsafe.test
Reverse: /etc/bind/zones/db.10.4.5
Firewall: /etc/labbeheer/firewall.ini
Werkkopieen en backups: /var/lib/labbeheer
Een pad in het menu is het actieve doelpad. Nano bewerkt uitsluitend de werkkopie.
0 sluit dit programma. De oorspronkelijke gewone CLI blijft over.''',
    'dhcp': '''DHCP
Kea gebruikt JSON met opmerkingen. Bewaar komma's, accolades en unieke subnet-id's.
subnet4 bevat netwerken; pools bevat uitdeelbare bereiken; option-data bevat o.a.
routers, domain-name-servers en domain-name. Gebruik drie uitgecommentarieerde
voorbeelden in het bestand; activeer alleen de benodigde regels.
Zet vaste server-, gateway- en gereserveerde adressen buiten dynamische pools.
Leases zijn de laatst bekende CSV-regels per IP. Verlopen of vrijgegeven leases
zijn geen actieve clients. Gebruik is actieve leases / ingestelde poolcapaciteit.
Een leasebestand of actieve dienst bewijst geen nieuwe clientaanvraag.
Een echte proef vereist een toegestane client, relay/helper, VLAN en volledige
Discover/Offer/Request/ACK plus clientconfiguratie. Het menu start geen clients.''',
    'dns': '''DNS
A: naam naar IPv4. PTR: laatste adresdeel naar volledige naam met afsluitende punt.
CNAME: alias naar canonieke naam; geen andere records op dezelfde eigenaar.
Verhoog bij een inhoudelijke zonewijziging de SOA-serial (bijv. YYYYMMDDnn).
Forward en reverse zijn aparte records en worden niet automatisch gesynchroniseerd.
Wijzig eerst de werkkopie; named-checkconf en named-checkzone controleren syntax.
Een nieuwe zone maakt een conceptbestand en voegt automatisch een concept-
zonedefinitie toe in named.conf.local. Controleer beide; pas daarna DNS toe.
Een lokale dig test bewijst geen toegang via de client-VLANs.
Toegangstest controleert een toegestane bron en REFUSED vanaf 127.0.0.2;
loopback is een ACL-proef, geen onafhankelijke externe client.''',
    'firewall': '''FIREWALL
Beheerbestand /etc/labbeheer/firewall.ini is een beperkt INI-formaat.
Gebruik de uitleg en drie inactieve templates in het bestand; dit is geen shell.
[server] bevat interface/bestemming; [beleid] bevat inkomend/uitgaand; [regel_...]
bevat actief, actie, richting, protocollen, poorten, bronnen en omschrijving volgens de
huidige bestandstoelichting. Typ geen willekeurige UFW-commando's in dit bestand.
Bekijk toevoegingen, wijzigingen, verwijderingen en externe regels afzonderlijk.
Bestaande regels mogen in dezelfde sectie worden aangepast; het verschil toont
nieuwe en oude opdrachten. Volledige verwijdering vereist actief=nee en
verwijderen=ja in de behouden sectie. Een nieuwe deny/reject mag geen bestaande
toegang overschaduwen; conflicterende of onbekende volgorde wordt geweigerd.
Bestaande onbeheerde regels blijven behouden. Onbekende verwijderingen blokkeren.
SSH-beheer blijft beschermd. Controleer impact en bereikbaarheid voor toepassing.
Na toepassing loopt automatisch herstel totdat bereikbaarheid expliciet is
bevestigd met de token. Verbind daarvoor opnieuw via SSH en bevestig tijdig.
Lokale listeners of UFW-status bewijzen geen bereikbaarheid vanaf een client.''',
    'newnet': '''NIEUW NETWERK
1. Bepaal subnet, masker, gateway, VLAN, relay, DNS en dynamische pool.
2. Controleer overlap en reserveer vaste adressen buiten de pool.
3. Maak backup; voeg een uitgecommentarieerd Kea-voorbeeld als concept toe.
4. Voeg indien nodig DNS-records, reverse-zone en expliciete firewallbronnen toe.
5. Controleer alle concepten en verschillen; pas per onderdeel bewust toe.
6. Test met een expliciet toegestane client en leg IP, gateway, DNS en DORA vast.
Dit menu configureert geen Cisco/VLAN/routing en start geen andere machines.
Een nieuw subnet alleen in Kea toevoegen maakt het netwerkpad niet werkzaam.''',
    'workflow': '''WERKWIJZE
Bekijken leest actief. Bewerken maakt een werkkopie en opent nano.
Bekijken en bewerken gebruiken hetzelfde rustige Nano-profiel met regelnummers.
Lichtgrijs: uitleg; cyaan: instellingen/recordtypes; groen: waarden; geel: getallen.
Gele TEMPLATE-koppen en invulvelden blijven herkenbaar als nog niet actief.
Ctrl+O, Enter bewaart; Ctrl+X sluit.
F3 bewaart en F2 sluit eveneens. Opslaan activeert niets.
Controleren toetst syntax; Verschillen toont actief tegenover de werkkopie.
Toepassen vereist het woord TOEPASSEN, validatie en automatische herstelbackup.
Externe wijzigingen sinds het maken van de werkkopie blokkeren toepassing.
Bij fouten wordt de vorige configuratie hersteld en opnieuw gecontroleerd.
Verwerpen verwijdert alleen het concept; actieve configuratie blijft behouden.
Backups: kies DHCP, DNS, firewall of alles; bekijk eerst verschillen en herstel
uitsluitend met expliciete bevestiging. Herstel maakt eerst een nieuwe backup.
Bron/tijd staan bij waarnemingen. Syntax, dienststatus en clientwerking zijn
verschillende controles. Ongetest heet niet bevestigd.
Navigatie: cijfers, pijlen en Enter; B/Esc terug; 0 gewone CLI in je home-map.
Vanuit /home/admin opent ./beheer.sh het menu opnieuw; beheer werkt ook.
Sluit ook alleen-lezen Nano met Ctrl+X of F2; kies daarna 0 voor de CLI.
Bekijken is alleen-lezen; bewerken opent een werkkopie. Kleuren zijn geen controle.
Viewer: pijlen/PgUp/PgDn/Home/End, / zoeken, n volgende, B/Esc terug.
Invoervelden: pijlen/Home/End, Backspace/Delete, Enter bevestigt, Esc annuleert.'''}

BANNER = (
    r' ____  _   _  ____ ____   / ____  _   _ ____',
    r'|  _ \| | | |/ ___|  _ \ / |  _ \| \ | / ___|',
    r'| | | | |_| | |   | |_) /  | | | |  \| \___ \ ',
    r'| |_| |  _  | |___|  __/   | |_| | |\  |___) |',
    r'|____/|_| |_|\____|_| /    |____/|_| \_|____/',
    r'             B E H E E R')


def make_manager(root):
    from core import Manager
    return Manager(root=root)


class TerminalUI:
    def __init__(self, screen, manager, root='/'):
        self.screen, self.manager = screen, manager
        self.root = Path(root)
        self.diag = Diagnostics(root)
        self.nav = Navigation(menu_tree())
        self.last = {}
        self.status = 'Opslaan maakt een concept. Actieve toestand pas na controle bevestigd.'
        self.status_kind = 'attention'
        self.health_line = 'Dienststatus: nog niet uitgelezen (niet bevestigd)'
        self.colors = False
        try:
            curses.curs_set(0)
            if curses.has_colors():
                curses.start_color()
                curses.use_default_colors()
                curses.init_pair(1, curses.COLOR_CYAN, -1)
                curses.init_pair(2, curses.COLOR_BLACK, curses.COLOR_CYAN)
                curses.init_pair(3, curses.COLOR_GREEN, -1)
                curses.init_pair(4, curses.COLOR_YELLOW, -1)
                curses.init_pair(5, curses.COLOR_RED, -1)
                tones = (45, 51, 80) if curses.COLORS >= 256 else (curses.COLOR_CYAN, curses.COLOR_GREEN, curses.COLOR_CYAN)
                for pair, tone in enumerate(tones, 6):
                    curses.init_pair(pair, tone, -1)
                self.colors = True
        except curses.error:
            pass
        self.screen.keypad(True)
        self.screen.timeout(-1)
        self.refresh_health()

    def refresh_health(self):
        self.health = self.diag.health()
        self.health_states = service_states(self.health)
        self.health_line = ' | '.join(s['label'] + ': ' + s['state'] for s in self.health_states)
        self.health_time = self.health.get('captured_at', 'niet bevestigd')
        address = re.search(r'\b(?:\d{1,3}\.){3}\d{1,3}/\d+\b', self.health.get('network', {}).get('output', ''))
        actual_ip = address.group() if address else 'IP niet bevestigd'
        self.identity = self.health.get('hostname', socket.gethostname()) + '  |  ' + actual_ip + '  |  ens3'
        self.last['health'] = json.dumps(self.health, ensure_ascii=False, indent=2)

    def attr(self, kind):
        if kind == 'title': return curses.color_pair(1) | curses.A_BOLD if self.colors else curses.A_BOLD
        if kind == 'selected': return curses.color_pair(2) if self.colors else curses.A_REVERSE
        if kind == 'muted': return curses.A_DIM
        pair = {'success': 3, 'attention': 4, 'error': 5, 'banner0': 6, 'banner1': 7, 'banner2': 8}.get(kind)
        if pair is not None: return curses.color_pair(pair) | curses.A_BOLD if self.colors else curses.A_BOLD
        return 0

    def put(self, row, col, text, kind=''):
        height, width = self.screen.getmaxyx()
        if row < 0 or row >= height or col < 0 or col >= width - 1: return
        text = ''.join(ch if ch.isprintable() else ' ' for ch in str(text))
        try: self.screen.addnstr(row, col, text, width - col - 1, self.attr(kind))
        except (curses.error, UnicodeError): pass

    def key(self):
        try: key = self.screen.get_wch()
        except curses.error: return 'RESIZE'
        mapping = {curses.KEY_UP: 'UP', curses.KEY_DOWN: 'DOWN', curses.KEY_LEFT: 'LEFT', curses.KEY_RIGHT: 'RIGHT', curses.KEY_HOME: 'HOME', curses.KEY_END: 'END', curses.KEY_PPAGE: 'PAGEUP', curses.KEY_NPAGE: 'PAGEDOWN', curses.KEY_BACKSPACE: 'BACKSPACE', curses.KEY_DC: 'DELETE', curses.KEY_RESIZE: 'RESIZE', curses.KEY_ENTER: 'ENTER'}
        if isinstance(key, int): return mapping.get(key, '')
        if key in ('\n', '\r'): return 'ENTER'
        if key == '\x1b': return 'ESC'
        if key in ('\x08', '\x7f'): return 'BACKSPACE'
        return key

    def draw_menu(self, node=None, selected=None, number=''):
        node = node or self.nav.current
        selected = self.nav.selected if selected is None else selected
        height, width = self.screen.getmaxyx()
        self.screen.erase()
        if height < 8 or width < 24:
            self.put(0, 0, 'Vergroot terminal (24x8).')
            self.put(1, 0, 'B terug | 0 CLI')
            self.screen.refresh()

            return
        row = 1
        if node.key == 'main' and height >= 23 and width >= 58:
            for index, line in enumerate(BANNER):
                self.put(row, 2, line, 'banner' + str(index % 3)); row += 1
        else:
            self.put(row, 2, 'ZABBIX / LINUX BEHEER', 'title'); row += 1
        self.put(row, 2, self.identity, 'muted'); row += 1
        col = 2
        for state in self.health_states:
            text = state['label'] + ': ' + state['state']
            self.put(row, col, text, state['kind'])
            col += len(text) + 3
            if state != self.health_states[-1]: self.put(row, col - 3, ' | ', 'muted')
        self.put(row + 1, 2, 'Meting UTC: ' + self.health_time + ' - momentopname, clientpad niet bevestigd', 'muted'); row += 2
        self.put(row, 2, node.title, 'title'); row += 2
        room = max(1, height - row - 5)
        offset = max(0, min(selected - room + 1, max(0, len(node.children) - room)))
        pathcol = max(40, min(56, width // 2))
        for index, child in enumerate(node.children[offset:offset + room], offset):
            title = f'{index + 1:>2}  {child.title}'
            if width >= 92 and child.path:
                self.put(row, 2, title[:pathcol - 4], 'selected' if index == selected else '')
                self.put(row, pathcol, '| ' + child.path, 'muted')
            else:
                self.put(row, 2, title, 'selected' if index == selected else '')
            row += 1
        selected_path = node.children[selected].path if node.children else ''
        self.put(height - 5, 2, selected_path, 'muted')
        self.put(height - 4, 2, self.status, self.status_kind)
        footer = (('Keuze: ' + number + '    ') if number else '') + ('B  Terug    ' if node.key != 'main' else '') + '0  Naar de CLI'
        self.put(height - 3, 2, footer, 'muted')
        self.put(height - 2, 2, f'{offset + 1}-{min(offset + room, len(node.children))}/{len(node.children)}  P: volledig pad | H: hulp', 'muted')
        self.screen.refresh()

    def viewer(self, title, text, kind='title'):
        raw = str(text).expandtabs(4).splitlines() or ['(geen uitvoer)']
        top, search = 0, ''
        while True:
            height, width = self.screen.getmaxyx()
            self.screen.erase()
            self.put(0, 1, title, kind)
            lines = []
            for line in raw:
                lines.extend(textwrap.wrap(line, max(1, width - 3), replace_whitespace=False, drop_whitespace=False) or [''])
            room = max(1, height - 4)
            top = min(max(0, top), max(0, len(lines) - room))
            for n, line in enumerate(lines[top:top + room], 2): self.put(n, 1, line)
            self.put(height - 2, 1, f'{top + 1}-{min(top + room, len(lines))}/{len(lines)}  / zoeken | n volgende | B terug | 0 CLI', 'muted')
            self.screen.refresh()
            key = self.key()
            if key in ('ESC', 'b', 'B'): return
            if key == '0': self.nav.exited = True; return
            if key == 'UP': top -= 1
            elif key == 'DOWN': top += 1
            elif key == 'PAGEUP': top -= room
            elif key in ('PAGEDOWN', ' '): top += room
            elif key == 'HOME': top = 0
            elif key == 'END': top = len(lines)
            elif key in ('/', 'n', 'N'):
                if key == '/': search = self.prompt('Zoektekst (Esc annuleert)', search) or ''
                if search:
                    found = next((i for i in list(range(top + 1, len(lines))) + list(range(0, top + 1)) if search.casefold() in lines[i].casefold()), None)
                    if found is not None: top = found

    def prompt(self, title, default=''):
        model = TextInput(default)
        try: curses.curs_set(1)
        except curses.error: pass
        try:
            while not model.done and not model.cancelled:
                height, width = self.screen.getmaxyx()
                self.screen.erase()
                self.put(1, 1, title, 'title')
                visible = max(1, width - 4)
                start = max(0, model.cursor - visible + 1)
                self.put(3, 1, model.value[start:start + visible])
                self.put(max(0, height - 2), 1, 'Enter bevestigt | Esc annuleert', 'muted')
                try: self.screen.move(min(3, height - 1), min(max(0, width - 2), 1 + model.cursor - start))
                except curses.error: pass
                self.screen.refresh()
                model.feed(self.key())
            return None if model.cancelled else model.value
        finally:
            try: curses.curs_set(0)
            except curses.error: pass

    def pick(self, title, options):
        if not options: raise ValueError('Geen opties gevonden; huidige toestand niet bevestigd.')
        node = Menu('picker', title, tuple(leaf(str(n), label, 'noop', path) for n, (label, path) in enumerate(options)))
        nav = Navigation(node)
        while not nav.exited:
            self.draw_menu(node, nav.selected, nav.number)
            key = self.key()
            if key in ('ESC', 'b', 'B'): return None
            result = nav.feed(key)
            if result is not None: return int(result.key)
        self.nav.exited = True
        return None

    def confirm(self, purpose, word='TOEPASSEN'):
        return self.prompt(purpose + f' - typ {word}') == word

    def remember(self, group, title, text):
        self.last[group] = f'Tijd (UTC): {timestamp()}\n\n{text}'
        if hasattr(self.manager, 'record_result'):
            self.manager.record_result(group, title, str(text))
        self.viewer(title, self.last[group])

    def last_text(self, group):
        if hasattr(self.manager, 'last_result'):
            saved = self.manager.last_result(group)
            if saved:
                return (f'Opgeslagen waarneming; geen nieuwe test.\nTijd (UTC): {saved.get("time", "niet bevestigd")}\n'
                        f'{saved.get("title", "Laatste resultaat")}\n\n{saved.get("text", "")}')
        return self.last.get(group, 'Niet bevestigd: nog geen opgeslagen resultaat gevonden.')

    def command_text(self, argv):
        return format_diagnostic(self.diag.command(argv))

    def _nano(self, path, filename, readonly=False):
        nano = shutil.which('nano')
        if not nano: raise ValueError('Nano niet gevonden; niets toegepast.')
        # Hetzelfde leesbare profiel bij bekijken en bewerken.
        syntax = ('lab-kea' if path == KEA else 'lab-firewall' if path == FIREWALL
                  else 'lab-bind' if path in (OPTIONS, LOCAL) else 'lab-zone')
        argv = [nano, '--rcfile=/usr/local/lib/labbeheer/editor.nanorc',
                '--syntax=' + syntax, '--linenumbers', '--constantshow',
                '--softwrap', '--atblanks', '--tabsize=2', '--tabstospaces']
        if readonly: argv.append('--view')
        argv.extend(['--', str(filename)])
        curses.def_prog_mode()
        curses.endwin()
        try:
            return subprocess.run(argv, check=False).returncode
        finally:
            curses.reset_prog_mode()
            curses.curs_set(0)
            self.screen.keypad(True)
            self.screen.clear()
            self.screen.refresh()

    def view_config(self, path):
        if self.nav.exited: return
        self.manager.read(path)  # Bestaande allowlist en leesbaarheidscontrole.
        filename = Path(self.root) / path.lstrip('/')
        self._nano(path, filename, readonly=True)
        self.status = 'Bekijken gesloten; actieve configuratie niet bewerkt.'

    def edit(self, path):
        if self.nav.exited: return
        guard = self.manager.editing() if hasattr(self.manager, 'editing') else nullcontext()
        with guard:
            staged = self.manager.stage(path)
            result = self._nano(path, staged)
            self.status = f'Editor gesloten ({result}); werkkopie bewaard, niet toegepast.'

    def lease_view(self, kind):
        rows = parse_leases(self.diag.file(LEASES))
        header = f'Bron: {LEASES}\nTijd (UTC): {timestamp()}\nLaatst opgeslagen serverbindingen; nieuwe clientwerking niet bevestigd.\n'
        if kind == 'search':
            query = self.prompt('Zoek IP, MAC of hostnaam')
            if query is None: return
            rows = filter_leases(rows, query)
        if kind == 'active': rows = [r for r in rows if r['status'] == 'active']
        if kind == 'groups':
            content = '\n'.join(f'Subnet {subnet}: actief {g["active"]}, verlopen {g["expired"]}, overig {g["other"]}' for subnet, g in lease_groups(rows).items())
        elif kind == 'usage':
            groups, details = lease_groups(rows), []
            for pool in pool_summary(self.manager.read(KEA)):
                active = groups.get(pool['id'], {}).get('active', 0)
                capacity = pool['capacity']
                percent = f'{100 * active / capacity:.1f}%' if capacity else 'n.v.t.'
                details.append(f'{pool["subnet"]} (id {pool["id"]})\nPools: {", ".join(pool["pools"])}\nActief {active} / capaciteit {capacity}; vrij indicatief {max(0, capacity - active)}; {percent}\n')
            content = '\n'.join(details) + '\nReserveringen/statistische conflicten kunnen werkelijk vrije adressen beperken.'
        else:
            content = '\n'.join(f'{r["address"]:15}  {r.get("hwaddr", ""):18}  subnet={r.get("subnet_id", "?")}  {r["status"]}\n  {r.get("hostname", "")}  verloopt UTC {r["expires_utc"]}' for r in rows)
        self.remember('dhcp', 'DHCP leases', header + '\n' + (content or 'Geen passende leases gevonden.'))

    def dns_test(self, kind):
        note = 'Lokale serverproef; DNS-toegang vanaf clients/VLANs is hiermee niet bevestigd.\n'
        if kind == 'ptr':
            address = self.prompt('IP voor PTR', '10.4.5.66')
            if address is None: return
            ipaddress.ip_address(address)
            commands = [['dig', '@10.4.5.65', '-x', address, '+time=2', '+tries=1']]
        elif kind == 'access':
            commands = [['dig', '@10.4.5.65', 'dns.allsafe.test', 'A', '+time=2', '+tries=1'], ['dig', '-b', '127.0.0.2', '@10.4.5.65', 'dns.allsafe.test', 'A', '+time=2', '+tries=1']]
            note += 'Tweede proef verwacht status REFUSED; controleer antwoordstatus, niet alleen retourcode.\n'
        else:
            name = self.prompt('Volledige DNS-naam', 'dns.allsafe.test')
            if name is None: return
            if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,252}\.?', name): raise ValueError('Ongeldige DNS-naam')
            record = 'CNAME' if kind == 'cname' else 'A'
            commands = [['dig', '@10.4.5.65', name, record, '+time=2', '+tries=1']]
            if kind == 'tcp': commands.append(commands[0] + ['+tcp'])
        self.remember('dns', 'DNS testresultaat', note + '\n\n'.join(self.command_text(cmd) for cmd in commands))

    def firewall_view(self, kind):
        argv = ['ufw', 'status', 'verbose'] if kind == 'status' else ['ufw', 'show', 'raw'] if kind == 'raw' else ['ufw', 'status', 'numbered']
        result = self.diag.command(argv)
        text = format_diagnostic(result)
        if kind in ('ssh', 'dhcp', 'dns', 'rules'):
            groups = group_firewall(result['output'])
            chosen = {'ssh': 'Beheer / SSH', 'dhcp': 'DHCP', 'dns': 'DNS'}.get(kind)
            text = f'Tijd (UTC): {result["captured_at"]}\nBron: {result["source"]}\nRetourcode: {result["returncode"]}\n\n' + '\n\n'.join(key + '\n' + ('\n'.join(value) or '(geen regels gevonden)') for key, value in groups.items() if not chosen or key == chosen)
        self.remember('firewall', 'Actieve firewall', text)

    def firewall_difference(self, category):
        if category != 'full' and hasattr(self.manager, 'firewall_details'):
            details = self.manager.firewall_details()
            rows = details.get(category, [])
            text = ('Bron: huidige beheer-INI, werkkopie en actuele UFW-regels\n'
                    + f'Tijd (UTC): {timestamp()}\nCategorie: {category}\n\n'
                    + ('\n'.join(str(row) for row in rows) if rows else 'Geen regels in deze categorie.'))
            if category == 'modify':
                text += '\n\nWijzig een bestaande regelsectie rechtstreeks; bekijk ook de exacte Toevoegingen en Verwijderingen.\nEen volledige regel verwijderen vereist actief=nee en verwijderen=ja in de behouden sectie.'
            self.remember('firewall', 'Firewallverschillen', text)
            return
        text = self.manager.firewall_diff()
        if category == 'external':
            text = ('Actieve regels ter vergelijking met de beheer-INI.\n'
                    'Automatische classificatie als extern is niet bevestigd; bestaande regels worden behouden.\n'
                    'Vergelijk het regelnummer, bron, poort en protocol met de beheerconfiguratie.\n\n'
                    + self.command_text(['ufw', 'status', 'numbered'])
                    + '\n\nActieve beheerconfiguratie:\n' + self.manager.read(FIREWALL))
            self.remember('firewall', 'Externe / onbeheerde regels', text)
            return
        if category != 'full':
            patterns = {'add': r'toevoeg|add|^\+', 'modify': r'wijzig|modif|change', 'remove': r'verwijder|remov|delet|^-', 'external': r'extern|onbeheerd|unmanaged|unknown|onbekend'}
            lines = [line for line in str(text).splitlines() if re.search(patterns[category], line, re.I)]
            text = f'Categorie {category}; gefilterde samenvatting. Bekijk Volledig verschil voor context.\n\n' + ('\n'.join(lines) or 'Geen regels in deze categorie gevonden.')
        self.remember('firewall', 'Firewallverschillen', str(text))

    def post_firewall(self):
        pending = self.manager.pending_firewall()
        if not pending: return
        self.viewer('Bereikbaarheid opnieuw controleren', 'Automatisch herstel staat klaar.\nOpen een tweede SSH-verbinding naar 10.4.5.65 met admin.\nControleer daarna de werkelijke toegang en bevestig de getoonde token.\nB/Esc gaat naar bevestiging; 0 verlaat zonder bevestiging.\n\n' + json.dumps(pending, indent=2, ensure_ascii=False))
        if self.nav.exited: return
        token = self.prompt('Token na geslaagde nieuwe SSH-verbinding (Esc: automatisch herstel behouden)')
        if token: self.viewer('Firewallbevestiging', str(self.manager.confirm_firewall(token)))

    def zone_picker(self):
        zones = self.manager.zones()
        index = self.pick('Zone kiezen', [(str(name), path) for name, path in zones])
        if index is None: return
        name, path = zones[index]
        action = self.pick(str(name), [('Bekijken', path), ('Bewerken', path), ('Controleren (alle DNS)', path)])
        if action == 0: self.viewer(path, self.manager.read(path))
        elif action == 1: self.edit(path)
        elif action == 2: self.viewer('DNS-validatie', str(self.manager.validate('dns')))

    def new_zone(self):
        kind = self.pick('Nieuw zonebestand', [('Forward-zone (A / CNAME templates)', '/etc/bind/zones/'), ('Reverse-zone (PTR templates)', '/etc/bind/zones/')])
        if kind is None: return
        zone = self.prompt('Zonenaam', 'nieuw.allsafe.test' if kind == 0 else '5.4.10.in-addr.arpa')
        if zone is None: return
        filename = self.prompt('Bestandsnaam onder /etc/bind/zones/', 'db.' + zone)
        if filename is None: return
        text = self.manager.new_zone('forward' if kind == 0 else 'reverse', zone, filename)
        self.viewer('Nieuwe zone - concept', str(text) + '\n\nDe zonedefinitie is automatisch toegevoegd aan de werkkopie van named.conf.local.\nControleer beide concepten via DNS > Geavanceerd; vul werkelijke NS/A/PTR-records in.\nControleer SOA/adressen en serial; valideer alle DNS en bekijk het verschil.')

    def backup_action(self, action):
        if action == 'last':
            self.viewer('Laatste backupresultaat', self.last_text('backup')); return
        selected = self.pick('Backupbereik', [('DHCP', KEA), ('DNS', '/etc/bind/'), ('Firewall', FIREWALL), ('Alles', '/var/lib/labbeheer/backups')])
        if selected is None: return
        scope = ('dhcp', 'dns', 'firewall', 'all')[selected]
        if action == 'create':
            self.remember('backup', 'Backup maken', str(self.manager.backup(scope))); return
        backups = self.manager.backups(scope)
        if action == 'list':
            self.remember('backup', 'Backups', json.dumps(backups, indent=2, ensure_ascii=False)); return
        index = self.pick('Backup kiezen', [(f'{b["id"]}  {b.get("scope", "?")}  {b.get("created_at", "?")}', str(b.get('directory', ''))) for b in backups])
        if index is None: return
        backup = backups[index]
        if action == 'compare':
            self.remember('backup', 'Backup tegenover actief', str(self.manager.compare_backup(backup['id'])))
        elif self.confirm('Backup ' + backup['id'] + ' herstellen (huidige toestand krijgt backup)', 'HERSTELLEN'):
            self.remember('backup', 'Backup herstellen', str(self.manager.restore(backup['id'])))
            if not self.nav.exited: self.post_firewall()

    def investigate(self, kind):
        if kind == 'change_logs' and hasattr(self.manager, 'history'):
            self.viewer('Laatste beheerwijzigingen', 'Bron: lokaal labbeheer-auditlog\nTijd (UTC): ' + timestamp() + '\n\n' + str(self.manager.history()))
            return
        commands = {
            'health': [['systemctl', 'status', '--no-pager', '--lines=8', 'kea-dhcp4-server', 'named', 'ufw']],
            'dhcp_service': [['systemctl', 'status', '--no-pager', '--lines=20', 'kea-dhcp4-server']],
            'dhcp_logs': [['journalctl', '-u', 'kea-dhcp4-server', '-n', '100', '--no-pager', '-o', 'short-iso']],
            'dns_logs': [['journalctl', '-u', 'named', '-n', '100', '--no-pager', '-o', 'short-iso']],
            'fw_logs': [['journalctl', '-k', '--grep=UFW', '-n', '100', '--no-pager', '-o', 'short-iso']],
            'change_logs': [['journalctl', '-t', 'labbeheer', '-n', '100', '--no-pager', '-o', 'short-iso']],
            'network': [['ip', '-brief', 'address', 'show'], ['ip', 'route', 'show'], ['ip', 'neigh', 'show', 'dev', 'ens3'], ['resolvectl', 'status']],
            'dns': [['systemctl', 'status', '--no-pager', '--lines=12', 'named'], ['ss', '-lntup'], ['dig', '@10.4.5.65', 'dns.allsafe.test', 'A', '+time=2', '+tries=1']],
            'firewall': [['ufw', 'status', 'verbose'], ['ufw', 'status', 'numbered'], ['ss', '-lntup']],
            'fw_listeners': [['ss', '-lntup']],
            'fw_ssh': [['ss', '-lntp'], ['ufw', 'status', 'numbered']],
            'fw_dhcp': [['ss', '-lnup'], ['ufw', 'status', 'numbered']],
            'fw_dns': [['ss', '-lntup'], ['dig', '@10.4.5.65', 'dns.allsafe.test', 'A', '+time=2', '+tries=1'], ['dig', '@10.4.5.65', 'dns.allsafe.test', 'A', '+tcp', '+time=2', '+tries=1']],
            'fw_log': [['journalctl', '-k', '--grep=UFW', '-n', '100', '--no-pager', '-o', 'short-iso']],
            'dhcp_client': [['ip', '-brief', 'address', 'show', 'dev', 'ens3'], ['ss', '-lnup'], ['ip', 'route', 'show']]}
        if kind not in commands: raise ValueError('Onbekende diagnose')
        text = '\n\n'.join(self.command_text(argv) for argv in commands[kind])
        if kind == 'dhcp_client':
            text += '\n\nCLIENT/RELAY: niet bevestigd. Dit menu start geen andere machines.\nControleer toegestane client, VLAN, relay/helper 10.4.5.65, DORA en lease.\nEen serverbinding of luisterende poort is geen nieuwe DHCP-proef.'
        if kind.startswith('fw_'):
            text += '\n\nExtern pad: niet bevestigd. Controleer vanaf een toegestane bron; lokale listeners bewijzen geen firewalltoegang.'
        if kind == 'health':
            self.refresh_health()
            text = 'Nieuwe cached statusmeting:\n' + self.last['health'] + '\n\n' + text
        group = 'firewall' if kind.startswith('fw_') or kind == 'firewall' else 'dhcp' if kind.startswith('dhcp') else 'dns' if kind.startswith('dns') else 'health'
        self.remember(group, 'Probleemonderzoek', text)

    def dispatch(self, item):
        action, _, arg = item.action.partition(':')
        if action == 'view': self.view_config(arg)
        elif action == 'edit': self.edit(arg)
        elif action == 'leases': self.lease_view(arg)
        elif action == 'validate': self.remember(arg, 'Configuratiecontrole', str(self.manager.validate(arg)) + '\n\nDit is een configuratiecontrole; clientwerking is niet bevestigd.')
        elif action == 'diff': self.viewer('Werkkopie tegenover actief', str(self.manager.diff(arg)))
        elif action == 'apply':
            self.viewer('Verschil voor toepassen', str(self.manager.firewall_diff() if arg == 'firewall' else self.manager.diff(arg)))
            if not self.nav.exited and self.confirm(arg.upper() + ' toepassen'):
                self.viewer('Toepassen', str(self.manager.apply(arg)), 'success')
                if arg == 'firewall' and not self.nav.exited: self.post_firewall()
        elif action == 'discard':
            if self.confirm('Concept ' + arg + ' verwerpen', 'VERWERPEN'): self.viewer('Verwerpen', str(self.manager.discard(arg)))
        elif action == 'zonepick': self.zone_picker()
        elif action == 'newzone': self.new_zone()
        elif action == 'dnstest': self.dns_test(arg)
        elif action == 'last': self.viewer('Laatste resultaat', self.last_text(arg))
        elif action == 'fw': self.firewall_view(arg)
        elif action == 'fw_diff': self.firewall_difference(arg)
        elif action == 'diag': self.investigate(arg)
        elif action == 'backup': self.backup_action(arg)
        elif action == 'help': self.viewer('Handleiding', HELP[arg])
        elif action != 'noop': raise ValueError('Niet ondersteunde menuactie: ' + action)

    def run(self):
        while not self.nav.exited:
            self.draw_menu(number=self.nav.number)
            key = self.key()
            if key in ('h', 'H'):
                self.viewer('Handleiding', HELP['workflow']); continue
            if key in ('p', 'P'):
                item = self.nav.current.children[self.nav.selected]
                self.viewer('Volledig pad', item.path or '(geen bestandspad)'); continue
            item = self.nav.feed(key)
            if item and item.action:
                try: self.dispatch(item)
                except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
                    self.viewer('Actie gestopt', f'Tijd (UTC): {timestamp()}\n\n{exc}\n\nGeen werkingsclaim. Controleer de fout en actieve toestand.', 'error')


def main(argv=None):
    parser = argparse.ArgumentParser(description='Interactief Zabbix Linux beheer; 0 keert terug naar de gewone CLI.')
    parser.add_argument('--menu-json', action='store_true', help='Read-only inventaris van alle genummerde menupaden')
    parser.add_argument('--check', action='store_true', help='Read-only dienst- en netwerkcontrole als JSON')
    parser.add_argument('--root', default='/', help='Geisoleerde bestandsroot; blokkeert hostdiagnostiek buiten /')
    parser.add_argument('--no-autostart', action='store_true', help='Expliciete start; geen loginwijziging')
    args = parser.parse_args(argv)
    if args.menu_json:
        print(json.dumps(menu_inventory(), ensure_ascii=False, indent=2)); return 0
    if args.check:
        print(json.dumps(Diagnostics(args.root).health(), ensure_ascii=False, indent=2)); return 0
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print('Interactieve terminal vereist; gebruik --menu-json of --check voor read-only uitvoer.', file=sys.stderr); return 2
    if curses is None:
        print('Python curses ontbreekt; start op de Ubuntu-beheerserver.', file=sys.stderr); return 2
    if args.root == '/' and hasattr(os, 'geteuid') and os.geteuid() != 0:
        print('Start via sudo beheer; het menu voert zelf geen privilegeverhoging of shell uit.', file=sys.stderr); return 2
    try:
        manager = make_manager(args.root)
        curses.wrapper(lambda screen: TerminalUI(screen, manager, args.root).run())
    except KeyboardInterrupt:
        return 130
    except (ValueError, OSError, RuntimeError) as exc:
        print('Beheer gestopt: ' + str(exc), file=sys.stderr); return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
