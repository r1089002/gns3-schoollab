# Controleer je eigen 24Fa-opstelling

[Home](../README.md) · [Import](02-project.md) · [Uitbreidingen](05-addons.md)

Noteer bij elke stap de GNS3-versie, de gebouwde imagehashes, het project en de gecontroleerde eindpunten. Begin op een nieuw testproject met de nodes gestopt.

| Proef | Verwacht bewijs |
| --- | --- |
| Schone import | De GNS3-projectlijst toont de nieuwe naam. Het minilab telt 3 nodes/2 links en de 24Fa-kaart 25 nodes/31 links. |
| Netwerkadapter | Kaartpoort en gastinterface komen overeen. Core1 en Core2 tonen de verwachte 48 poorten, de vier 24Fa-switches Fa0/1 t/m Fa0/24. |
| Eerste ping | Console PC-1 en PC-2 tonen vaste test-IP's. ICMP slaagt in beide richtingen. |
| OSPF en HSRP | De beoogde routerburen zijn volledig. HSRP toont per relevant VLAN de actieve en standby-gateway. Test ook verkeer tussen sites. |
| Trunk en LACP | Het juiste native VLAN, toegestane VLAN's en actieve leden zijn zichtbaar. Test continu verkeer terwijl één toegestaan lid uitvalt en daarna herstelt. |
| Firewall | Candidate en running zijn gecontroleerd. De bedoelde site-to-site policy en de IKE/IPsec-tunnel verwerken daadwerkelijk verkeer. |
| DHCP en DNS | De proefclient krijgt juiste pool, gateway en DNS. De server toont de lease en de client krijgt een passend A- en PTR-antwoord. |
| TFTP en Syslog | Het testbestand is van een cliënt opgehaald met gelijke hash. De unieke proefmelding staat in de syslog van Windows. |
| Zabbix | Een SNMPv3-interfacecounter heeft actuele meetwaarden, ook na herstart van het betrokken apparaat. |
| Zoom, cursors en volgen | Twee verschillende accounts zien de juiste cursors in hetzelfde project. Volgen stopt met eigen navigatie of bij vertrek van de presentator. Een tweede project ontvangt geen cursor van het eerste. |
| Opslag | Werkende Cisco-config na herstart, gecontroleerde PAN-OS runningconfig en herstelbare export van de eigen opstelling. |

## Controleer je downloads

Open de hoofdmap van de uitgepakte bundel. Controleer op Linux beide projectbestanden met de meegeleverde SHA-256-lijst. Controleer voor het volledige voorbeeld ook de images met Python 3.11 of hoger. Pas het laatste pad aan je eigen compute aan.

```bash
(cd downloads && sha256sum -c SHA256SUMS.txt)
python3 docs/toestelprofielen/check_images.py /srv/gns3/images/QEMU
```

Je verwacht bij beide projecten een geslaagde controle. De lokale imagecontrole toont ontbrekende of afwijkende bestanden. De losse add-ons hebben elk een eigen test in START.html.

## Eerdere importproef

Op 12 december 2026 zijn beide downloadbestanden geïmporteerd via de API van een aparte GNS3 3.1.0a6-testcontroller met een eigen database en projectmap. De import leverde respectievelijk 25 nodes en 31 links en 3 nodes en 2 links op. De vendor-VM's waren bij die importproef uit.

Met uBridge 1.3.0 kreeg PC-1 (`192.0.2.11`) een ICMP-antwoord van PC-2 (`192.0.2.12`) in het minilab. De afzonderlijke consolecontrole op PC-2 liep af op een time-out. Herhaal de proef vanaf beide consoles in je eigen installatie.
