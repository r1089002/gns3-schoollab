# Diensten en clientimages

[Home](../README.md) · [Images en downloads](03-images.md) · [Project importeren](02-project.md)

## Drie schone basisdisks

Installeer elke gast in een tijdelijk, afzonderlijk GNS3-project. Maak een QEMU-VM met een lege zelfstandige `qcow2` van 24–40 GiB voor Kea/BIND, ongeveer 60 GiB voor Zabbix en minimaal 40–60 GiB voor Windows Server Core. Gebruik een installatienetwerk met internet voor updates en pakketinstallatie. Stop de gast, verwijder daarna de ISO-binding en controleer de schijfketen met `qemu-img info --backing-chain`. Neem alleen de eigen, stilstaande builddisk over in `images/QEMU`. Laat GNS3 in 24Fa voor elke gast een eigen overlay aanmaken.

| Gast | Basisdisk voor import | NIC · Lab-IP · gateway |
| --- | --- | --- |
| DHCP-DNS-UBUNTU | `schoollab-dhcp-dns.qcow2` | e1000 · `10.4.5.65/26` · `10.4.5.126` |
| ZABBIX-BRU | `schoollab-zabbix.qcow2` | e1000 · `10.4.5.66/26` · `10.4.5.126` |
| TFTPD64-BRU | `schoollab-tftpd64.qcow2` | e1000 · `10.4.5.67/26` · `10.4.5.126` |
| PC-ADMIN | `gns3/webterm:latest` | `10.4.5.3/26` · `10.4.5.62` |

Gebruik op de drie diensten-VM's DNS `10.4.5.65`. Laat DHCP-DNS zelf via `127.0.0.1` resolveren. Het labnetwerk voor de drie servers hangt aan VLAN 200 achter `VMNET-LAPTOP`. PC-ADMIN staat op het beheer-VLAN 100.

## DHCP en DNS op Ubuntu

1. Installeer op Ubuntu Server 24.04 de pakketten `kea-dhcp4-server`, `bind9`, `bind9-utils` en `dnsutils`. Zorg dat je de bestanden uit [services/dhcp-dns](../services/dhcp-dns/) bij de hand hebt.
2. Controleer met `ip -br link` of de interface `ens3` heet. Pas zo nodig dezelfde interfacenaam aan in `90-lab.yaml` en `kea-dhcp4.conf`. Installeer de netplanfile als `/etc/netplan/90-lab.yaml` met modus `0600`. Voer vanaf de console `sudo netplan try` uit en bevestig alleen als je vast adres klopt.
3. Bewaar de originele Kea- en BIND-config. Installeer `kea-dhcp4.conf` in `/etc/kea/`, beide `named.conf.*`-bestanden in `/etc/bind/` en de twee zonebestanden in `/etc/bind/zones/`. Behoud het bestaande `/etc/bind/named.conf` als include-bestand.
4. Controleer en activeer de configuratie.

```bash
sudo kea-dhcp4 -t /etc/kea/kea-dhcp4.conf
sudo named-checkconf
sudo named-checkzone allsafe.test /etc/bind/zones/db.allsafe.test
sudo named-checkzone 5.4.10.in-addr.arpa /etc/bind/zones/db.10.4.5
sudo systemctl enable --now kea-dhcp4-server named
sudo systemctl restart kea-dhcp4-server named
dig @127.0.0.1 dns.allsafe.test A +short
```

De pools zijn `10.4.0.21–10.4.3.251` in VLAN 10 en `10.4.4.21–10.4.4.251` in VLAN 20, met gateways `10.4.3.254` en `10.4.4.254`. Maak desgewenst DHCP-reserveringen voor PC-BRU1/2 met hun eigen lab-MAC. Voer een leasevernieuwing uit vanaf een cliënt en vergelijk het adres met `/var/lib/kea/kea-leases4.csv`. Controleer `ip helper-address 10.4.5.65` op de bedoelde SVI's. Beperk DHCP/UDP 67 tot het relayed labverkeer en DNS TCP/UDP 53 tot het lab. Laat een DNS-record ook vanaf PC-ADMIN en de andere sites opvragen. [Kea-documentatie](https://kea.readthedocs.io/en/latest/) · [BIND 9 ARM](https://bind9.readthedocs.io/en/stable/)

## Zabbix en Grafana

1. Installeer Ubuntu 24.04 en laat het internetinstallatiepad tijdelijk bereikbaar. Voer [01-zabbix-installeren.sh](../services/zabbix/01-zabbix-installeren.sh) met beheerdersrechten uit in de eigen Zabbix-VM. Het script gebruikt Zabbix 7.0 LTS, PostgreSQL, Apache en Zabbix Agent 2. Het maakt de lokale databasegeheimen bij installatie aan.
2. Controleer de werkelijke NIC-naam en voer [02-labnetwerk.sh](../services/zabbix/02-labnetwerk.sh) uit vanaf de VM-console met die naam. Bevestig het `.66`-adres, gateway `.126` en DNS `.65` voordat je de installatienetverbinding weghaalt.
3. Open Zabbix vanaf PC-ADMIN, stel een nieuw Zabbix-wachtwoord in en maak negen Cisco- en twee PAN-OS-hosts. Gebruik de management-IP's uit de configuraties. Voeg SNMPv3 `authPriv` met eigen authenticatie- en privacywaarden toe. Controleer beschikbaarheid en werkelijke Latest data van bijvoorbeeld een interfacecounter.
4. Installeer optioneel Grafana in dezelfde VM. Configureer de Zabbix-databron via de officiële plugin en een aparte Zabbix-gebruiker met leesrechten. Start met de items voor device uptime, linkstatus, in-/uitgaande octetten en LLDP/CDP-buren. Beperk web- en SSH-beheer tot PC-ADMIN. [Zabbix 7.0 op Ubuntu](https://www.zabbix.com/download?zabbix=7.0&os_distribution=ubuntu&os_version=24.04&components=server_frontend_agent&db=pgsql&ws=apache) · [Grafana Zabbix-databron](https://grafana.com/grafana/plugins/alexanderzobnin-zabbix-app/)

De [beheermenu's](../addons/labbeheer/) vormen een optionele uitbreiding voor beide Ubuntu-gasten.

Importeer [het Grafana-poortdashboard](../services/zabbix/port-dashboard.json) via **Dashboards → Import** en wijs het toe aan de nieuwe Zabbix-databron. Controleer de hostgroep en itemnamen in de dashboardvariabelen. De poorten- en buurvelden krijgen data zodra de overeenkomende Zabbix-items op de nieuwe installatie bestaan.

## TFTP en Syslog op Windows Server Core

1. Installeer Windows Server 2022 Core, zet de virtuele harde schijf op **IDE** in de GNS3-template en kies een eigen Administrator-wachtwoord. Regel de activatie en toegang via je eigen Microsoft-licentie of de evaluatieroute.
2. Plaats een toegestane TFTPD64-service-installer uit de [Tftpd64-releases](https://github.com/PJO2/tftpd64/releases) naast de [PowerShell-bestanden](../services/tftpd64/). De bronprocedure gebruikt `Tftpd64_Service_Installer_v4.74.exe`.
3. Voer `START.ps1 -Phase Netwerk` uit op een verder schone VM. Controleer vervolgens het vaste labadres en de route. Voer `START.ps1 -Phase Diensten` uit vanaf dezelfde VM om TFTPD64 en Syslog in te richten. Bekijk vooraf de installatiescripts en stel zo nodig de bestandsnaam of doelmap af op de eigen installer.
4. Controleer UDP 69 en 514 vanuit het lab. Doe een kleine TFTP-download vanaf een labclient en vergelijk de SHA-256. Laat een switch een geplande syslogregel sturen en zoek die terug aan de serverkant.

## PC-ADMIN en de IP Terminals

Open op PC-ADMIN de VNC-console. Gebruik `ip -br link` om de interface te vinden, stel `10.4.5.3/26`, gateway `10.4.5.62` en DNS `10.4.5.65` in via de containerconsole of GNS3-netwerkconfig. Bevestig `ping 10.4.5.62`, `dig @10.4.5.65 dns.allsafe.test` en de Zabbix-webpagina.

De [meebouwbare IP Terminal](../services/ip-terminal/) heeft een eigen terminalmenu voor adres, route, gatewaytest, DNS en shell. PC-BRU1 en PC-BRU2 gebruiken DHCP. PC-NY (`10.1.0.1/22`) en PC-CHI (`10.3.0.1/22`) gebruiken een vaste labconfig. Het menu gebruikt standaard `eth0`. Als jouw compute `end0` toont, voeg in **Configure → Environment** `SCHOOLLAB_INTERFACE=end0` toe en herstart die container.
