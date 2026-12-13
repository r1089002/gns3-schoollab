# Project importeren en opbouwen

[Home](../README.md) · [Server opbouwen](01-server.md) · [Apparaatprofielen](03-images.md)

## Eerste ping

1. Download [Schoollab – eerste ping](../downloads/gns3-schoollab-eerste-ping.gns3project).
2. Kies **Import Project** in de projectlijst van de GNS3 Web UI en selecteer het bestand. Kies een eigen projectnaam indien deze naam al bestaat. [GNS3 Project Management](https://docs.gns3.com/docs-3.1-en/web-ui/project-management)
3. Open het project en start `PC-1` en `PC-2`. Het middenapparaat is de ingebouwde Ethernet-switch.
4. Open beide consoles. Controleer met `show ip` dat PC-1 `192.0.2.11/24` en PC-2 `192.0.2.12/24` hebben. Voer bij een blanco console `ip 192.0.2.11/24` respectievelijk `ip 192.0.2.12/24` in.
5. Voer op PC-1 `ping 192.0.2.12` uit. Herhaal op PC-2 voor `192.0.2.11`. Een bereikbaar resultaat in beide richtingen bevestigt import, console en forwarding.

## Project 2026 – Schoollab 24Fa

1. Maak eerst de [zeven QEMU-basisdisks en twee Docker-images](03-images.md#klaarzetten-op-de-compute) beschikbaar. Laat de drie diensten-VM's uit tijdens het maken van de basisdisks.
2. Importeer [gns3-schoollab-24fa.gns3project](../downloads/gns3-schoollab-24fa.gns3project) op de lokale compute van je nieuwe server. De kaart opent met 25 apparaten en 31 kabels. `VMNET-LAPTOP-FYSIEK` staat geparkeerd voor de optionele fysieke koppeling. Laat `VMNET-LAPTOP` voor een virtuele oefening aan ACC1 verbonden.
3. Controleer hardware-instellingen in **Configure**. Routers gebruiken vier e1000-adapters. De vier 24Fa-switches gebruiken ieder 24 e1000-adapters en de twee core-switches 48. De firewalls gebruiken negen virtio-net-adapters. Behoud de adapterindexen op alle kabels. Kijk bij een ontbrekende image eerst in [het manifest](toestelprofielen/manifest.json).
4. Start de Cisco-nodes één voor één. Richt lokaal een eigen consoleaanmelding en SSH in. Controleer `show version` en `show interfaces status` of `show ip interface brief` op de model- en poortnamen.
5. Laad de Cisco-voorbeeldconfig voor die node via de console. Gebruik alleen de beoogde spreiding van VLAN's, routes, ACL's en poortconfiguratie. Controleer de site en interface-namen vóór opslag. De volledige bestanden bevatten ook interface-instellingen zoals `shutdown` die pas bij de juiste bekabeling passen.
6. Werk vanaf de oorspronkelijke PAN-OS-config van iedere nieuwe firewall met [de firewallstappen](#palo-alto-vm-series). Start vervolgens de lokaal opgebouwde serverrollen en clients volgens [de dienstenhandleiding](04-diensten.md).
7. Doorloop de [acceptatiechecklist](06-controle.md) per laag en protocol. Sla Cisco startup-configs en de PAN-OS-commit pas op na de bijbehorende controle.

### Cisco IOSv en IOSvL2

De [Cisco-bestanden](../configs/#cisco-layer-2) komen uit gemaskeerde historische 24Fa-configuraties. `R-CHI.cfg` hoort bij kaartnode `R-CHI1`. De bestanden bewaren de functionele netwerkinstellingen. Maak op elk apparaat zelf een nieuw beheeraccount, domain-name, SSH-sleutel en console-/VTY-beleid. Stel SNMPv3 later in met eigen auth- en privacywaarden. Volg het lesontwerp voor de NTP-, syslog- en monitoringdoelen.

Controleer na elk blok de opdrachten voor jouw rol.

| Rol | Voorbeeldcontroles |
| --- | --- |
| Router | `show ip interface brief`, `show ip ospf neighbor`, `show ip route` |
| Core-switch | `show vlan brief`, `show interfaces trunk`, `show etherchannel summary`, `show standby brief` |
| Access-switch | `show interfaces status`, `show spanning-tree`, `show port-security interface fastEthernet 0/1` |
| Na opslag | Open een nieuw consolevenster en controleer `show startup-config`. Controleer na een herstart ook de werkelijk geactiveerde features en voer verkeer in beide richtingen uit. |

Voor port security gebruiken de vier Docker-clients op hun labinterface dezelfde logische MAC-adressen als in het voorbeeldprofiel. Controleer op het doelsysteem met `ip link show` en `show port-security`. Bij GNS3-TAP-verkeer dat een poort op `err-disabled` zet, bepaal je de bijkomende bron-MAC in een korte capture. Pas op die ene cliëntlink het GNS3-pakketfilter `ether src <tap-mac>` in drop-modus toe en herstel de poort via console. Een lokaal TAP-adres kan per installatie verschillen. [GNS3 Packet Filter](https://docs.gns3.com/docs-3.1-en/web-ui/use-packet-filter)

### Palo Alto VM-Series

Start eerst één firewall en wacht tot de console werkelijk aanmeldt. PAN-OS kan tijdens een koude start meerdere minuten nodig hebben. Kies de RAM- en licentie-eisen van het gebruikte VM-Series-model. De 7 GiB per firewall in de topologie is de gemeten schoollabinstelling voor dit profiel. [VM-Series systeemeisen](https://docs.paloaltonetworks.com/vm-series/activation-and-onboarding/vm-series-models/vm-series-system-requirements)

1. Stel een nieuw lokaal firewallaccount in. Bevestig het eigen managementpad en gebruik de managementinterface, adapter 0, voor toegang tot de web-GUI. Vergelijk `ethernet1/1` en volgende met de kabelnamen van de GNS3-topologie.
2. Exporteer een named configuration snapshot van die schone doel-VM. Maak er lokaal een kopie van en houd het bestand afgeschermd op je eigen systeem. Dit bestand bevat gebruikersgegevens van de nieuwe VM.
3. Render de bijbehorende [PAN-OS-XML](../configs/#palo-alto-firewalls) met de lokale beheeraccounts uit de doel-VM en een nieuw IKE-geheim. Gebruik dezelfde nieuwe IKE-sleutel op beide uiteinden.

```bash
python3 docs/toestelprofielen/render_panos.py configs/palo-alto/FW-BRU.xml \
  /pad/naar/schone-fw-bru.xml --output fw-bru.local.xml
```

4. Importeer het gerenderde bestand als named configuration snapshot en laad het als kandidaat. Bekijk de kandidaat, route- en managementinstellingen, beveiligingsregels, zones en IKE-configuratie. Voer de PAN-OS-validatie uit en commit als de managementtoegang is bevestigd. Herhaal voor `FW-NY`.
5. Bouw verkeer van site naar site op en controleer de IKE- en IPsec-SA's, beleidsmatch en pakket tellers op beide firewalls. Bevestig versleutelde datasessie met bijvoorbeeld een ping vanaf een siteclient, aangevuld met tunnel- en routedetails. [PAN-OS beheer van configuratieback-ups](https://docs.paloaltonetworks.com/pan-os/11-2/pan-os-admin/firewall-administration/manage-configuration-backups)

## Kaart en poorten

De [bekabelingstabel](../labs/project-2026/kabels.csv) geeft beide kabeluiteinden, de GNS3-adapterindexen en de kaartlabels. Gebruik de index om een template te koppelen en de IOS- of PAN-OS-interface om de gastconfig te controleren. De AP-nodes stellen bekabelde aansluitpunten voor. Geef port security, HSRP, LACP en failover elk hun eigen proef.

De export gebruikt nieuwe project- en apparaat-ID's, ingebouwde GNS3-symbolen voor de firewalls en de vier clients, en een gecontroleerde selectie van de opgeslagen kaarttekeningen.
