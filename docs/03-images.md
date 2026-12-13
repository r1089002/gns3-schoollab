# Apparaatprofielen

[Projectoverzicht](../README.md) · [Download de configuraties](../configs/) · [Importeren](02-project.md)

Deze bestandsnamen horen bij de GNS3-apparaten in de 24Fa-import. Ze helpen om de configuratie bij de juiste firmware en poortindeling toe te passen.

| Groep | Virtuele appliance | Bootdisk in het project |
| --- | --- | --- |
| Cisco access-switches | IOSvL2 · 24Fa v9 · 24 e1000-adapters | `Project2026_24Fa_HPET_compact_r2_1485feaa.qcow2` |
| Brusselse core-switches | IOSvL2 · 48Gi r5 LACP FAST · 48 e1000-adapters | `Project2026_48Gi_0-0_v9_r5_LACP_FAST_6caeac8d.qcow2` |
| Cisco-routers | IOSv 15.9(3)M12 · vier e1000-adapters | `vios-adventerprisek9-m.spa.159-3.m12.qcow2` |
| Palo Alto-firewalls | VM-Series · PAN-OS 11.2.5 · QEMU/KVM · negen virtio-net-adapters | `PA-VM-11.2.5.qcow2` |

De 24Fa-releasenaam `Project2026_24Fa_v9_1485feaa.qcow2` verwijst naar dezelfde schijf als compact-r2. Gebruik de compact-r2-bestandsnaam in de tabel bij de bestaande projectimport. Voor de 48Gi-switches is de opgegeven SHA-256 die van de gedocumenteerde r5-basisrelease. [Bestandsnamen en SHA-256](toestelprofielen/manifest.json)

## Klaarzetten op de compute

Leg de vereiste basisdisks van je eigen installatie klaar in `images/QEMU`. Bouw de drie gast-VM's en de IP Terminal volgens de [dienstenhandleiding](04-diensten.md). Controleer de bestanden voordat je [de topologie importeert](02-project.md).

```bash
python3 docs/toestelprofielen/check_images.py /srv/gns3/images/QEMU
docker pull --platform linux/amd64 gns3/webterm:latest
docker build --platform linux/amd64 -t schoollab/ip-terminal:1.0 services/ip-terminal
```

De [SHA-256-controle voor de projectdownloads](../downloads/SHA256SUMS.txt) zit bij de twee GNS3-importbestanden.
