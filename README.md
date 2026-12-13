# GNS3 Schoollab

**Add-ons, stencils en configuraties voor je eigen GNS3-server.** Gebruik wat je nodig hebt in je bestaande project. De topologie van 24Fa is een optioneel voorbeeld.

| Wat wil je doen? | Kies je download |
| --- | --- |
| Een functie toevoegen | [9 losse pakketten](addons/) · [Bekijk de GIF’s](#add-ons) |
| Een topologie tekenen | [18 stencils in Draw.io en PNG](stencils/) |
| Een toestel configureren | [Cisco Layer 2](configs/#cisco-layer-2) · [Cisco Layer 3](configs/#cisco-layer-3) · [Palo Alto XML](configs/#palo-alto-firewalls) |
| De browserconsole gebruiken | [Windows, Linux en Cisco openen](docs/eerste-sessie.md#windows-server-openen) |
| Alles offline bekijken | [Download de projectpagina en alle bestanden](https://github.com/r1089002/gns3-schoollab/releases/latest/download/GNS3-Schoollab.zip) |

**Nieuw op GitHub?** Klik op een download en kies **Alles uitpakken**. Open bij een add-on **START.html** en bij de volledige bundel **Schoollab/index.html**. [Hulp bij je eerste download](docs/eerste-sessie.md)

## Voorbeeldproject 24Fa · Rack 4

[![Project 2026 met het fysieke Rack 4 en de virtuele netwerken in Chicago, New York en Brussel](docs/media/rack4-topologie.png)](docs/media/rack4-topologie.png?raw=1)

De projectkaart toont Rack 4, de drie sites, de serverdiensten en de aansluitingen voor LabBridge. Het importproject telt **25 apparaten en 31 verbindingen**. [Bekabelingstabel](labs/project-2026/kabels.csv) · [Toestelprofielen](docs/03-images.md)

## Servers bedienen vanuit je browser

De virtuele machines draaien op de GNS3-server. Met Web VNC open je hun scherm op je laptop. Deze twee voorbeelden gebruiken de ingebouwde browserconsole van GNS3 3.1.

| Windows Server in een nieuw tabblad | Zabbix naast je netwerkkaart |
| --- | --- |
| <img src="docs/media/demos/windows-vnc.gif" alt="Web console in new tab opent het Windows-aanmeldscherm van TFTPD64-BRU" width="420"> | <img src="docs/media/demos/zabbix-inline.gif" alt="Web console (Inline) toont het Linux-beheermenu van ZABBIX-BRU op de netwerkkaart" width="420"> |
| [![Open de VNC-handleiding](docs/media/knoppen/vnc.png)](docs/eerste-sessie.md#windows-server-openen) | [![Bekijk het beheermenu](docs/media/knoppen/linux.png)](docs/eerste-sessie.md#zabbix-naast-je-kaart) |

## Configuraties

| Groep | Apparaten | Bestanden |
| --- | --- | --- |
| Cisco Layer 2 | SW-BRU-ACC1, SW-BRU-ACC2, S-CHI, S-NY | [Per apparaat](configs/#cisco-layer-2) · [ZIP](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Cisco-Layer-2.zip) |
| Cisco Layer 3 | SW-BRU-CORE1, SW-BRU-CORE2, R-CHI1, R-NY, R-Provider | [Per apparaat](configs/#cisco-layer-3) · [ZIP](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Cisco-Layer-3.zip) |
| Palo Alto | FW-BRU en FW-NY | [XML per firewall](configs/#palo-alto-firewalls) · [ZIP](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Palo-Alto-XML.zip) |
| Diensten en clients | DHCP/DNS, Zabbix, TFTPD64, IP Terminals | [Configbestanden en handleidingen](configs/#diensten-en-clients) |

Per toestel staat de virtuele appliance, de bestandsnaam die GNS3 verwacht en de link naar de configuratie. De XML-bestanden bereiden beide PAN-OS-firewalls voor op een import met je eigen accounts en IKE-sleutel.

## Stencils

| Cisco C8200L | Catalyst 2960 | Catalyst 3750-X | Palo Alto PA-440 |
| --- | --- | --- | --- |
| <img src="stencils/modellen/cisco-c8200l.png" alt="Cisco C8200L-stencil" width="205"> | <img src="stencils/modellen/cisco-catalyst-2960.png" alt="Cisco Catalyst 2960-stencil" width="205"> | <img src="stencils/modellen/cisco-catalyst-3750x.png" alt="Cisco Catalyst 3750-X-stencil" width="205"> | <img src="stencils/modellen/palo-alto-pa440.png" alt="Palo Alto PA-440-stencil" width="205"> |

De galerij bevat **7 modelstencils** en **11 toestelstencils**, elk als bewerkbare `.drawio` en als PNG. [Galerij met alle downloads](stencils/) · [Alles in één Draw.io-bestand](stencils/schoollab-stencils.drawio?raw=1) · [Overzicht als PNG](stencils/schoollab-stencils.png?raw=1)

## Add-ons

De groene knoppen downloaden de ZIP. Open na het uitpakken **START.html**. De kaartuitbreidingen vereisen de originele GNS3 Web UI 3.1.0a6. [Bekijk de installatieplekken](addons/)

### Inzoomen en terug naar het overzicht

[![Inzoomen op de Brusselse switches en met één klik terugkeren naar de volledige 24Fa-kaart](docs/media/demos/zoom-overzicht.gif)](docs/media/demos/zoom-overzicht.gif)

[![Installeer Zoom](docs/media/knoppen/zoom.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Zoom.zip)

Sleep in **Pan workspace** het deel dat je wilt bekijken naar het midden. Rol het muiswiel omhoog om in te zoomen. Klik links op **Hele project in beeld** om Rack 4 en alle drie de locaties weer te zien. [Installatie op GNS3 3.1.0a6](docs/zoom.md)

### Muis volgen en consolegebruik

[![Volg de paarse cursor van Noor naar SW-BRU-ACC2. Het infovenster toont dat Noor de webconsole gebruikt en Sam de switch heeft geselecteerd.](docs/media/demos/muis-volgen.gif)](docs/media/demos/muis-volgen.gif)

[![Installeer Muis volgen](docs/media/knoppen/volgen.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Muis-volgen.zip)

Klik op een avatar en kies **Volg persoon**. De ZIP bevat Zoom en de samenwerkingsdienst. De losse Console-aanwezigheid toont de sessies in een eigen paneel. Het symbool in deze demo hoort bij Rack 4. [Muis volgen installeren](docs/zoom.md#muis-volgen-toevoegen) · [Console-aanwezigheid installeren](addons/console-presence/)

### Bediening en verkeer

| Toestel selecteren | Webconsole openen |
| --- | --- |
| <img src="docs/media/demos/toestel-selecteren.gif" alt="SW-BRU-ACC2 licht blauw op in het rack en op de projectkaart" width="420"> | <img src="docs/media/demos/webconsole.gif" alt="Dubbelklik op SW-BRU-ACC2 en voer show interfaces status uit in de voorbeeldconsole" width="420"> |
| [![Bekijk de rackbediening](docs/media/knoppen/rack.png)](docs/eerste-sessie.md#rackbediening) | [![Open de consolehandleiding](docs/media/knoppen/console.png)](docs/eerste-sessie.md#de-console-van-een-switch) |

| Traffic Markers | Configuraties exporteren |
| --- | --- |
| <img src="docs/media/demos/traffic-markers.gif" alt="Voorbeeldverkeer volgt de gemarkeerde kabels in Brussel" width="420"> | <img src="docs/media/demos/configcache.gif" alt="Download alle configs in Configcache start een ZIP-export" width="420"> |
| [![Download de verkeersfilters](docs/media/knoppen/markers.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Traffic-Markers.zip) | [![Bekijk de Configcache-code](docs/media/knoppen/cache.png)](addons/configcache/) |

### Losse uitbreidingen voor je eigen lab

| Console-aanwezigheid | Configcache |
| --- | --- |
| <img src="docs/media/demos/consoles.gif" alt="Bekijk wie een webconsole open heeft" width="420"> | <img src="docs/media/demos/cache-lokaal.gif" alt="Bewaar configuraties per project en download één ZIP" width="420"> |
| [![Installeer Console-aanwezigheid](docs/media/knoppen/consoles.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Console-aanwezigheid.zip) | [![Installeer Configcache](docs/media/knoppen/cache-lokaal.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Configcache.zip) |
| [Stappenplan](addons/console-presence/) · GNS3 Web UI 3.1.0a6 · Linux · nginx en HTTPS | [Stappenplan](addons/configcache/) · Linux-compute · eigen exports of ondersteunde gestopte QEMU-VM’s |

| Web Serial | Labbeheer |
| --- | --- |
| <img src="docs/media/demos/web-serial.gif" alt="Open een lokaal configuratiebestand voor je USB-console" width="420"> | <img src="docs/media/demos/labbeheer.gif" alt="Beheer DHCP, DNS of Zabbix vanuit de console" width="420"> |
| [![Installeer Web Serial](docs/media/knoppen/web-serial.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Web-Serial.zip) | [![Installeer Labbeheer](docs/media/knoppen/labbeheer.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Labbeheer.zip) |
| [Stappenplan](addons/web-serial/) · Linux-server · Chrome of Edge op je laptop | [Stappenplan](addons/labbeheer/) · Ubuntu-gast met de gekozen diensten |

### LabBridge

<img src="docs/media/demos/labbridge.gif" alt="Verbind je GNS3 Cloud met een fysieke labpoort" width="420">

[![Installeer LabBridge](docs/media/knoppen/labbridge.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/LabBridge.zip)

[Stappenplan](addons/labbridge/) · Linux-compute en bridge-VM · twee netwerkkaarten in de VM

[Alle add-ons en installatie](addons/) · [Uitleg bij de dertien demo’s](docs/demos.md)

## Optioneel het voorbeeldproject nabouwen

1. Vergelijk je eigen installatie met de [referentieserver](docs/01-server.md). De losse downloads werken onafhankelijk van het voorbeeldproject.
2. Importeer [het minilab](downloads/gns3-schoollab-eerste-ping.gns3project?raw=1) en controleer de eerste ping.
3. Importeer [Project 2026 – 24Fa](downloads/gns3-schoollab-24fa.gns3project?raw=1) met de passende [apparaatprofielen](docs/03-images.md). Volg de [projecthandleiding](docs/02-project.md), [serverdiensten](docs/04-diensten.md) en [acceptatiechecklist](docs/06-controle.md).

Open na het uitpakken van `GNS3-Schoollab.zip` de pagina `Schoollab/index.html`. Daar staan de projectkaart, configuraties, stencils en uitbreidingen ook in een lokale browserweergave. [Releases](https://github.com/r1089002/gns3-schoollab/releases) · [Herkomst en gebruik](THIRD-PARTY.md)
