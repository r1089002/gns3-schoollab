# Configuraties per apparaat

[Projectoverzicht](../README.md) · [Importeren en toepassen](../docs/02-project.md) · [Apparaatprofielen](../docs/03-images.md)

Dit zijn de voorbereide configuraties voor de gereconstrueerde 24Fa-opstelling. Kies de regel van het apparaat op de topologie. Richt eigen toegangsgegevens in voordat je een bestand toepast. De bronbestanden staan ook in [Cisco Layer 2](cisco-layer-2/), [Cisco Layer 3](cisco-layer-3/) en [Palo Alto](palo-alto/).

## Cisco Layer 2

| Apparaat | Rol | Virtuele appliance | Configuratie |
| --- | --- | --- | --- |
| **SW-BRU-ACC1** | Brusselse access-switch 1 | Cisco IOSvL2 · 24Fa v9 | [Download SW-BRU-ACC1.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/SW-BRU-ACC1.cfg) |
| **SW-BRU-ACC2** | Brusselse access-switch 2 | Cisco IOSvL2 · 24Fa v9 | [Download SW-BRU-ACC2.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/SW-BRU-ACC2.cfg) |
| **S-CHI** | Access-switch Chicago | Cisco IOSvL2 · 24Fa v9 | [Download S-CHI.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/S-CHI.cfg) |
| **S-NY** | Access-switch New York | Cisco IOSvL2 · 24Fa v9 | [Download S-NY.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/S-NY.cfg) |

GNS3-bestandsnaam `Project2026_24Fa_HPET_compact_r2_1485feaa.qcow2`. De releasenaam voor dezelfde schijf is `Project2026_24Fa_v9_1485feaa.qcow2`. [Download alle Layer 2-configs als ZIP](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Cisco-Layer-2.zip)

## Cisco Layer 3

| Apparaat | Rol | Virtuele appliance | Configuratie |
| --- | --- | --- | --- |
| **SW-BRU-CORE1** | Brusselse core-switch 1 | Cisco IOSvL2 · 48Gi r5 LACP FAST | [Download SW-BRU-CORE1.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/SW-BRU-CORE1.cfg) |
| **SW-BRU-CORE2** | Brusselse core-switch 2 | Cisco IOSvL2 · 48Gi r5 LACP FAST | [Download SW-BRU-CORE2.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/SW-BRU-CORE2.cfg) |
| **R-CHI1** | Router Chicago | Cisco IOSv · IOS 15.9(3)M12 | [Download R-CHI.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/R-CHI.cfg) |
| **R-NY** | Router New York | Cisco IOSv · IOS 15.9(3)M12 | [Download R-NY.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/R-NY.cfg) |
| **R-Provider** | WAN-providerrouter | Cisco IOSv · IOS 15.9(3)M12 | [Download R-Provider.cfg](https://github.com/r1089002/gns3-schoollab/releases/latest/download/R-Provider.cfg) |

De cores gebruiken `Project2026_48Gi_0-0_v9_r5_LACP_FAST_6caeac8d.qcow2`. De routers gebruiken `vios-adventerprisek9-m.spa.159-3.m12.qcow2`. [Download alle Layer 3-configs als ZIP](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Cisco-Layer-3.zip)

## Palo Alto-firewalls

| Apparaat | Rol | Virtuele appliance | Configuratie |
| --- | --- | --- | --- |
| **FW-BRU** | Firewall Brussel | Palo Alto VM-Series · PAN-OS 11.2.5 · QEMU/KVM | [Download FW-BRU.xml](https://github.com/r1089002/gns3-schoollab/releases/latest/download/FW-BRU.xml) |
| **FW-NY** | Firewall New York | Palo Alto VM-Series · PAN-OS 11.2.5 · QEMU/KVM | [Download FW-NY.xml](https://github.com/r1089002/gns3-schoollab/releases/latest/download/FW-NY.xml) |

Beide firewalls gebruiken `PA-VM-11.2.5.qcow2`. De XML's bevatten de netwerkconfiguratie en een invulpunt voor je eigen IKE-sleutel. Gebruik `render_panos.py` met een export van je schone doel-VM om een kandidaat voor import te maken. [Palo Alto-importstappen](../docs/02-project.md#palo-alto-vm-series) · [Download beide XML's als ZIP](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Palo-Alto-XML.zip)

## Diensten en clients

| Onderdeel | Configuratie of instellingen |
| --- | --- |
| DHCP-DNS-UBUNTU | [Kea](../services/dhcp-dns/kea-dhcp4.conf?raw=1) · [Netplan](../services/dhcp-dns/90-lab.yaml?raw=1) · [BIND en DNS-zonebestanden](../services/dhcp-dns/) |
| ZABBIX-BRU | [Netwerkscript](../services/zabbix/02-labnetwerk.sh?raw=1) · [Grafana-poortdashboard](../services/zabbix/port-dashboard.json?raw=1) · [Installatie](../docs/04-diensten.md#zabbix-en-grafana) |
| TFTPD64-BRU | [tftpd32.ini](../services/tftpd64/tftpd32.ini?raw=1) · [TFTP- en Syslog-scripts](../services/tftpd64/) |
| PC-BRU1 | [IP Terminal via DHCP](../docs/04-diensten.md#pc-admin-en-de-ip-terminals) · [VPCS-startconfig](vpcs/PC-BRU1.vpc?raw=1) |
| PC-BRU2 | [IP Terminal via DHCP](../docs/04-diensten.md#pc-admin-en-de-ip-terminals) · [VPCS-startconfig](vpcs/PC-BRU2.vpc?raw=1) |
| PC-CHI | [IP Terminal met vast adres](../docs/04-diensten.md#pc-admin-en-de-ip-terminals) · [VPCS-startconfig](vpcs/PC-CHI.vpc?raw=1) |
| PC-NY | [IP Terminal met vast adres](../docs/04-diensten.md#pc-admin-en-de-ip-terminals) · [VPCS-startconfig](vpcs/PC-NY.vpc?raw=1) |
| PC-ADMIN | [Webterm, adres en gateway](../docs/04-diensten.md#pc-admin-en-de-ip-terminals) |
| AP-aansluitpunten en VMNET-LAPTOP | [Ingebouwde GNS3-poortinstellingen in de projecttopologie](../labs/project-2026/project.gns3) |
| VMNET-LAPTOP-FYSIEK | [Cloud en fysieke LabBridge-aansluiting](../docs/07-integraties.md#labbridge-naar-een-fysiek-rack) |

De projectimport gebruikt de Docker-variant van [IP Terminal](../services/ip-terminal/). De VPCS-bestanden zijn de startconfiguraties voor dezelfde clients als je VPCS gebruikt.
