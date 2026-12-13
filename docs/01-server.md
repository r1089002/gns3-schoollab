# GNS3-server opbouwen

[Home](../README.md) · [Project importeren](02-project.md) · [Images en downloads](03-images.md)

## Capaciteit kiezen

De referentie gebruikt een Ubuntu Server 24.04 LTS-VM op Proxmox VE met CPU-type `host`. De opgeslagen 24Fa-topologie vraagt **33,5 GiB toegekend QEMU-geheugen** plus de Docker-containers, GNS3 en Ubuntu. Plan voor een volledige voorbeeldopstelling bij voorkeur **48 GiB vast VM-geheugen**, voldoende reserve op de Proxmox-host, 12–16 vCPU en minimaal 200 GiB bruikbare labopslag. Dit is een capaciteitsvoorstel. Start op kleinere systemen per onderdeel. Twee firewalls, de Windows-server en monitoring zijn de zwaarste componenten.

Voor het minilab volstaat een kleine host met VPCS en uBridge. Voor het grote lab zijn `amd64`, KVM en Docker nodig. De twee core-switches en twee Brusselse access-switches behouden hun gemeten TCG-profiel. [Proxmox over nested virtualization](https://pve.proxmox.com/wiki/Nested_Virtualization)

| Onderdeel | Instelling voor de herbouw |
| --- | --- |
| Proxmox-VM | Ubuntu Server 24.04 LTS amd64, CPU-type `host`, één virtuele NIC op het eigen beheer-VLAN |
| Data | Een apart passend volume voor `/srv/gns3`, of voldoende vrije ruimte op de gastschijf |
| Bestanden | `/srv/gns3/images`, `/srv/gns3/projects`, SQLite en instellingen in de home van gebruiker `gns3` |
| Browser | HTTPS via een reverse proxy op hetzelfde hostsysteem of gebruik de eerste proef via een SSH-portforward |

Maak in Proxmox een nieuwe VM met een eigen nummer. Installeer Ubuntu, verwijder daarna het installatie-ISO uit de virtuele drive en controleer binnen de gast of `/dev/kvm` aanwezig is. Gebruik de hostname en beheer-IP van je eigen omgeving. Verbind de virtuele schooltopologie pas met een fysieke locatie nadat de geïsoleerde proef werkt.

## Software installeren

Voer de installatie uit binnen de nieuwe Ubuntu-VM. De PPA levert hier de VPCS- en uBridge-pakketten. De GNS3-server zelf komt uit de gepinde PyPI-release. Installeer Docker Engine voor Ubuntu volgens de distributiehandleiding als je daar een gewone labhost voor gebruikt. [GNS3 Linux-installatie](https://docs.gns3.com/docs/getting-started/installation/linux) · [Docker Engine op Ubuntu](https://docs.docker.com/engine/install/ubuntu/)

```bash
sudo apt update
sudo apt install -y software-properties-common python3-venv qemu-system-x86 qemu-utils wireshark-common
sudo add-apt-repository -y ppa:gns3/ppa
sudo apt update
sudo apt install -y ubridge vpcs
sudo adduser --system --group --home /srv/gns3 gns3
sudo usermod -aG kvm,ubridge,docker gns3
sudo install -d -o gns3 -g gns3 /srv/gns3/images/QEMU /srv/gns3/projects /srv/gns3/.config/GNS3
sudo python3 -m venv /opt/gns3-schoollab
sudo /opt/gns3-schoollab/bin/pip install 'gns3-server==3.1.0a6'
```

Als uBridge bij installatie vraagt of gewone gebruikers captures mogen maken, kies de optie die past bij de geïsoleerde lab-VM. Geef uitsluitend het `gns3`-serviceaccount toegang tot de vereiste groepen. Controleer de paden en KVM vanuit dat account.

```bash
sudo -u gns3 test -r /dev/kvm && echo 'KVM is leesbaar'
sudo -u gns3 test -w /dev/kvm && echo 'KVM is beschrijfbaar'
command -v qemu-system-x86_64 qemu-img ubridge vpcs sharkd
sudo -u gns3 docker info --format '{{.ServerVersion}}'
/opt/gns3-schoollab/bin/gns3server --version
ubridge -v
```

Gebruik **uBridge 1.3.0** voor de ingebouwde Linux-switches in deze opstelling. GNS3 3.1.0a6 controleert minimaal 1.2.3 bij het starten van uBridge. Versie 1.3.0 levert ook de kernelbridgefuncties die het minilab gebruikt. Als je pakketversie ouder is, bouw de officiële 1.3.0-release en zet in de serverconfig onder `[Server]` `ubridge_path = /usr/local/bin/ubridge`. [uBridge 1.3.0](https://github.com/GNS3/ubridge/releases/tag/v1.3.0) · [Installatie vanuit broncode](https://github.com/GNS3/ubridge#installation)

```bash
sudo apt install -y git build-essential libpcap-dev libcap2-bin
git clone --branch v1.3.0 --depth 1 https://github.com/GNS3/ubridge.git
make -C ubridge
sudo make -C ubridge install
/usr/local/bin/ubridge -v
getcap /usr/local/bin/ubridge
```

## Serverconfig en service

Maak `/srv/gns3/.config/GNS3/gns3_server.conf` met eigenaar `gns3` en modus `0600`. Vul lokaal een nieuw sterk adminwachtwoord en een random JWT-sleutel in voordat de database voor het eerst start. `openssl rand -hex 32` maakt de JWT-sleutel. De originele alpha is opgenomen voor versiecompatibiliteit. Houd het beheervlak binnen je lab. [Release 3.1.0a6](https://github.com/GNS3/gns3-server/releases/tag/v3.1.0a6)

```ini
[Controller]
default_admin_username = schoollab-admin
default_admin_password = VERVANG_LOKAAL
jwt_secret_key = VERVANG_LOKAAL_MET_EEN_RANDOM_SLEUTEL

[Server]
host = 127.0.0.1
port = 3080
images_path = /srv/gns3/images
projects_path = /srv/gns3/projects
report_errors = False
enable_http_auth = True

[Qemu]
enable_hardware_acceleration = True
allow_unsafe_options = False
```

Plaats [gns3-schoollab.service](../server/gns3-schoollab.service) in `/etc/systemd/system`. Controleer dat de poort vrij is en start de eigen service.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now gns3-schoollab
systemctl is-active gns3-schoollab
curl -fsS http://127.0.0.1:3080/v3/version
```

Open op je beheercomputer een tunnel met `ssh -L 3080:127.0.0.1:3080 beheer@jouw-gns3-host`. Open `http://localhost:3080` en meld je aan met het nieuwe GNS3-account. Voor toegang door begeleiders kun je de [nginx-configuratie](../server/nginx-schoollab.conf) aanpassen naar je eigen TLS-certificaat en DNS-naam. Maak daarna losse GNS3-accounts en geef projectrechten via een Resource Pool. [GNS3 3.1-documentatie](https://docs.gns3.com/docs-3.1-en)

## Gegevens en herstel

Bewaar een eigen backup van de GNS3-configuratie, controllerdatabase, projecten en legale basisimages. Maak een export van je nieuw ingerichte project wanneer alle betrokken nodes stilstaan. Bewaar runtime-disks met labgegevens in je eigen beveiligde opslag. Het draagbare pakket in deze repository kun je gebruiken om opnieuw te beginnen. [Import en configuratie](02-project.md)
