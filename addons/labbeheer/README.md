# Labbeheer

Beheer DHCP, DNS of Zabbix vanuit de console.

**Installatieplek** · Ubuntu-gast met de gekozen diensten.

![Demo van Labbeheer](../../docs/media/demos/labbeheer.gif)

Installeer dit pakket **in je eigen Ubuntu-VM**. Kies de gast waar Kea DHCPv4 en BIND9 of Zabbix Server met klassieke agent, Apache en MySQL al draaien. Het menu gebruikt de gangbare Ubuntu-paden. Maak eerst een snapshot van die gast.

## 1. Installeer het pakket

[Download Labbeheer.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Labbeheer.zip). Kopieer de ZIP met SFTP of `scp` naar je eigen Linux-omgeving. Open daar de terminal in de map met de ZIP. Gebruik Python 3.10 of hoger en `unzip`.

```bash
unzip Labbeheer.zip
cd Labbeheer
sudo python3 -IB install.py
```

Je verwacht **Geïnstalleerd in** met als doel `/opt/schoollab/Labbeheer`. Bewaar de uitgepakte map voor het verwijderen. Bestaat de doelmap al, controleer dan eerst je vorige installatie.

## 2. Kies je eigen profiel

Bekijk in de gast het adres en de standaardroute. Noteer de interfacenaam, het adres met prefix, de gateway en je eigen DNS-zone.

```bash
ip -br address
ip route
```

Vervang de voorbeeldwaarden. Gebruik `dhcp-dns` in plaats van `zabbix` voor de andere gast. Houd dezelfde Bash-sessie open.

```bash
MENU=/opt/schoollab/Labbeheer/beheer.py
PROFIEL=(zabbix --interface enp1s0 --ip 192.0.2.5/24 --gateway 192.0.2.1 --domain lab.test)
python3 -IB "$MENU" "`{PROFIEL[@]}" --menu-json | less
```

Je ziet de beschikbare menupaden. Druk op **q**. Voor een editor en netwerktests kun je `sudo apt install nano dnsutils iproute2 iputils-ping` gebruiken.

## 3. Controleer de diensten en open het menu

```bash
sudo python3 -IB "$MENU" "`{PROFIEL[@]}" --check
sudo python3 -IB "$MENU" "`{PROFIEL[@]}"
```

Open een echte terminal in de VM of gebruik SSH. Kies bij Zabbix **1 → 1** voor de lokale dienststatus. Vergelijk de resultaten met `systemctl is-active zabbix-server zabbix-agent`. Voor DHCP/DNS controleer je `systemctl is-active kea-dhcp4-server named`. Druk op **0** om af te sluiten. Test een DNS-antwoord of een recente meting ook vanaf een client.

## 4. Aanpassingen testen

Bekijk eerst een configuratie en vergelijk het pad met je VM. Bewerk alleen een werkkopie, controleer de verschillen, valideer en houd een tweede console open voor herstel. Sommige helpteksten en geavanceerde functies gaan uit van de oorspronkelijke labindeling. De installatie levert geen firewallbeleid, DNS-zones of database. Sla de firewallopties over als je geen eigen compatibel beheerprofiel hebt ingericht. De GIF toont het menuschema met voorbeeldstatussen.

## Verwijderen

Sluit het menu en rond eventueel herstel af. Back-ups en werkkopieën in `/var/lib/labbeheer` of `/var/lib/zabbixbeheer` blijven staan. Gebruik zo nodig je VM-snapshot voor herstel. Ga in de terminal terug naar de uitgepakte map en voer uit.

```bash
sudo python3 -IB install.py --remove
```
