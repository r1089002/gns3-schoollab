# LabBridge

Verbind je GNS3 Cloud met een fysieke labpoort.

**Installatieplek** · Linux-compute en bridge-VM · twee netwerkkaarten in de VM.

![Demo van LabBridge](../../docs/media/demos/labbridge.gif)

Maak één versleutelde Ethernetverbinding via WireGuard en GRETAP. Gebruik twee Linux-systemen met rootrechten en kernelondersteuning voor WireGuard, GRETAP, bridges en netwerknaamruimten. Op de GNS3-compute komt de Cloud-interface **sl-cloud**. De bridge-VM heeft één beheerkaart en één vrije Ethernetkaart **lab0** voor een geïsoleerd oefennet. De GIF toont het principe.

## 1. Installeer het pakket

[Download LabBridge.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/LabBridge.zip). Kopieer de ZIP met SFTP of `scp` naar je eigen Linux-omgeving. Open daar de terminal in de map met de ZIP. Gebruik Python 3.10 of hoger en `unzip`.

```bash
unzip LabBridge.zip
cd LabBridge
sudo python3 -IB install.py
```

Je verwacht **Geïnstalleerd in** met als doel `/opt/schoollab/LabBridge`. Bewaar de uitgepakte map voor het verwijderen. Bestaat de doelmap al, controleer dan eerst je vorige installatie.

## 2. Bereid beide kanten voor

Herhaal stap 1 op beide systemen. Voer daarna op beide uit.

```bash
sudo apt install iproute2 wireguard-tools iputils-ping
BR=/opt/schoollab/LabBridge/bridge.py
ip -br address
ip route
sudo python3 -IB "$BR" key
```

De sleutelopdracht toont uitsluitend je publieke sleutel. Bewaar de twee publieke sleutels met de juiste rol. Deel de privésleutel in `/etc/schoollab-bridge` nooit. Laat uitsluitend vanaf je eigen bridge-VM UDP 51871 naar de compute toe. Gebruik een bereikbaar IPv4-adres van de compute. Je kunt beide VM’s eerst op hetzelfde testnetwerk zetten.

Controleer op de bridge-VM aan de hand van het MAC-adres welke tweede kaart naar je afzonderlijke labswitch gaat. Die kaart moet vrij, uitgeschakeld, onbeheerd en zonder IP, route of bridge zijn. Als die kaart bijvoorbeeld `ens38` heet, controleer je de identiteit nogmaals en hernoem je uitsluitend die vrije kaart met `sudo ip link set ens38 name lab0`. Gebruik nooit je beheerkaart of een gedeeld productie-LAN. Stel in je hypervisor de tweede kaart in voor het doorgeven van de lab-MAC-adressen.

## 3. Verbind de twee kanten

Vervang alle hoofdletters tussen aanhalingstekens door je eigen waarden. Start op de **compute**.

```bash
sudo python3 -IB "$BR" up server 'PUBLIEKE_SLEUTEL_VAN_DE_VM'
ip -br link show sl-cloud
```

Open je project en maak een Cloud op **dezelfde compute**. Kies bij de Ethernetinterfaces `sl-cloud`. Laat zo nodig speciale interfaces tonen. Koppel precies één kabel aan een geïsoleerde VPCS. Geef de VPCS met `ip 198.51.100.1/24` een testadres. Start nu op de **bridge-VM**.

```bash
sudo python3 -IB "$BR" up client 'PUBLIEKE_SLEUTEL_VAN_DE_COMPUTE' 'IPV4_VAN_DE_COMPUTE'
sudo python3 -IB "$BR" status
```

De bridge-VM verplaatst `lab0` tijdelijk naar haar eigen netwerknaamruimte. Het oorspronkelijke beheerpad blijft apart. Binnen de tunnel worden `10.253.200.1` en `10.253.200.2` gebruikt. Beide kanten werken met één peer.

## 4. Test van eindpunt tot eindpunt

Geef een afzonderlijke client aan je fysieke labpoort `198.51.100.2/24`. Ping vanaf de VPCS `198.51.100.2` en vanaf die client `198.51.100.1`. Controleer bij problemen met `sudo python3 -IB "$BR" status` de laatste handshake op beide systemen. Ontbreekt die, bekijk dan sleutels, UDP en adres. Werkt de handshake wel, controleer de Cloud-kabel, het VMnet, de labkaart, de clientfirewall en het subnet. De handshake alleen bewijst geen clientverkeer.

De verbinding is tijdelijk. Je kiest zelf de kabels. Er is geen automatische wissel naar een virtuele uplink. Vermijd een tweede pad naar hetzelfde segment.

## Verwijderen

Koppel eerst de Cloud-kabel los. Voer in de bridge-VM en vervolgens op de compute `sudo python3 -IB "$BR" down` uit. Controleer met `ip -br link` dat de labkaart terug en uitgeschakeld is en dat `sl-cloud` verdwenen is. Herstel zo nodig de oorspronkelijke interfacenaam en de eigen UDP-regel. De privésleutel blijft apart bewaard. Ga in de terminal terug naar de uitgepakte map en voer uit.

```bash
sudo python3 -IB install.py --remove
```
