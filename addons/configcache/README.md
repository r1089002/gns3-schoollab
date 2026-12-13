# Configcache

Bewaar configuraties per project en download één ZIP.

**Installatieplek** · Linux-compute · eigen exports of ondersteunde gestopte QEMU-VM’s.

![Demo van Configcache](../../docs/media/demos/cache-lokaal.gif)

Je kunt dit zonder 24Fa gebruiken. Begin met twee oefenbestanden. Iedere opname krijgt een nieuwe privémap met een tijdstempel. Je configuraties kunnen wachtwoorden en sleutels bevatten. Houd deze map buiten je repository.

## 1. Installeer het pakket

[Download Configcache.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Configcache.zip). Kopieer de ZIP met SFTP of `scp` naar je eigen Linux-omgeving. Open daar de terminal in de map met de ZIP. Gebruik Python 3.10 of hoger en `unzip`.

```bash
unzip Configcache.zip
cd Configcache
python3 -IB install.py
```

Je verwacht **Geïnstalleerd in** met als doel `~/.local/share/schoollab/Configcache`. Bewaar de uitgepakte map voor het verwijderen. Bestaat de doelmap al, controleer dan eerst je vorige installatie.

## 2. Maak je eerste opname

```bash
CACHE=~/.local/share/schoollab/Configcache/cache.py
python3 -B "$CACHE" MijnLab --demo
```

De opdracht toont één mapnaam. Kopieer die hele map via SFTP naar je laptop en open **index.html**. Klik op **Download alle configs**. In `configs.zip` vind je `SW-01.cfg`, `PC-01.vpc` en `controle.json` met de bron, opnametijd en SHA-256 per bestand.

## 3. Gebruik je eigen configuraties

Exporteer de bestanden uit je eigen lab en zet ze op je compute. Kies een unieke projectnaam. Pas de twee paden aan. Herhaal `--file` voor ieder toestel.

```bash
python3 -B "$CACHE" MijnLab --file ~/exports/SW1.cfg --file ~/exports/FW1.xml
```

De bestandsmodus bundelt bewuste exports. Het tijdstip hoort bij deze opname. De inhoud kan ouder zijn. Gebruik korte namen zonder spaties en één van de extensies `.cfg`, `.xml` (PAN-OS), `.vpc`, `.conf`, `.set` of `.txt`. De limiet is 8 MiB per bestand en 100 bestanden per opname.

## 4. Optioneel rechtstreeks uit een gestopte VM lezen

Dit werkt alleen bij de ondersteunde Cisco FAT/NVRAM- of PAN-OS pancfg-indeling op lokale qcow2-schijven. Gebruik je eigen testkopie en een account met leestoegang. Houd de VM de hele opname uit. Controleer in GNS3 het project, het node-ID en de gebruikte schijf. Kies de actieve projectschijf van de node. De basisimage bevat je wijzigingen doorgaans niet.

```bash
sudo apt install qemu-utils qemu-system-common mtools fuse3 e2fsprogs
command -v qemu-storage-daemon
python3 -B "$CACHE" MijnLab --stopped --images /opt/gns3/images/QEMU \
  --disk cisco SW1 /pad/naar/SW1/hda_disk.qcow2 \
  --disk pan FW1 /pad/naar/FW1/hda_disk.qcow2
```

Pas het imagepad aan je installatie aan. Laat een regel weg als je één toestel gebruikt. De VM-schijf wordt alleen gelezen. PAN-OS kan tijdelijk extra ruimte voor een kopie van het journaal nodig hebben. Bij een afwijkende schijfindeling, een lock of ontbrekende FUSE-ondersteuning gebruik je stap 3. Vergelijk na je eerste opname de hostnaam en een bekende opgeslagen wijziging met je eigen export. Een opname geeft geen uitsluitsel over de huidige running-config.

De losse variant start op aanvraag. Het continue uitlezen en het rackpaneel uit het voorbeeldproject maken geen deel uit van de installatie.

## Verwijderen

Bewaar je opnames uit `~/.local/state/schoollab/configcache` afzonderlijk. De verwijderopdracht laat ze staan. Ga in de terminal terug naar de uitgepakte map en voer uit.

```bash
python3 -IB install.py --remove
```
