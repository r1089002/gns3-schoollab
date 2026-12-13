# Losse add-ons voor je eigen GNS3

[Overzicht](../README.md) · [Configuraties](../configs/) · [Stencils](../stencils/) · [Alle demo’s](../docs/demos.md)

Je kunt ieder pakket afzonderlijk gebruiken op je bestaande installatie. Kies de ZIP, klik op **Alles uitpakken** en open **START.html** op je laptop. Daar staat waar je de bestanden installeert, welke commando’s je gebruikt en hoe je de functie test.

**Begin klein.** Probeer Traffic Markers in je eigen project of maak een oefenopname met Configcache. Voor de webuitbreidingen heb je de originele GNS3 Web UI 3.1.0a6 nodig. Gebruik één overlay. Muis volgen bevat Zoom. Console-aanwezigheid bevat beide modules en laat je zelf kiezen of je de cursors inschakelt.

## Kaart, netwerkverkeer en clients

| Wat wil je doen? | Wat heb je nodig? | Download | Uitleg |
| --- | --- | --- | --- |
| Eén klik voor het hele overzicht | GNS3 Web UI 3.1.0a6 op Linux en serverbeheer | [Zoom.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Zoom.zip) | [Installeren en testen](../docs/zoom.md) |
| De kaart en muis van een teamgenoot volgen | Dezelfde server, HTTPS, nginx en twee accounts. Zoom zit erbij. | [Muis-volgen.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Muis-volgen.zip) | [Samenwerkingsdienst](../docs/zoom.md#muis-volgen-toevoegen) |
| Een client met een IP-menu bouwen | Docker op de GNS3-compute | [IP-Terminal.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/IP-Terminal.zip) | [Client bouwen](../docs/ip-terminal.md) |
| Pakketten laten oplichten op een kabel | Marker Manager in GNS3 3.1 | [Traffic-Markers.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Traffic-Markers.zip) | [Test met een ping](../docs/markers.md) |

## Consoles, configuraties en Linux

| Ik wil… | Installatieplek | Download | Uitleg |
| --- | --- | --- | --- |
| Bekijk wie een webconsole open heeft | GNS3 Web UI 3.1.0a6 · Linux · nginx en HTTPS | [Console-aanwezigheid.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Console-aanwezigheid.zip) | [Stappenplan](console-presence/) |
| Bewaar configuraties per project en download één ZIP | Linux-compute · eigen exports of ondersteunde gestopte QEMU-VM’s | [Configcache.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Configcache.zip) | [Stappenplan](configcache/) |
| Open een lokaal configuratiebestand voor je USB-console | Linux-server · Chrome of Edge op je laptop | [Web-Serial.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Web-Serial.zip) | [Stappenplan](web-serial/) |
| Beheer DHCP, DNS of Zabbix vanuit de console | Ubuntu-gast met de gekozen diensten | [Labbeheer.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Labbeheer.zip) | [Stappenplan](labbeheer/) |
| Verbind je GNS3 Cloud met een fysieke labpoort | Linux-compute en bridge-VM · twee netwerkkaarten in de VM | [LabBridge.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/LabBridge.zip) | [Stappenplan](labbridge/) |

[Windows of Linux openen in je browser](../docs/eerste-sessie.md#windows-server-openen) kan met de ingebouwde Web VNC-functie.

## Kaart en samenwerking

[![Inzoomen op Brussel en met één klik het hele project in beeld brengen](../docs/media/demos/zoom-overzicht.gif)](../docs/media/demos/zoom-overzicht.gif)

[![Installeer Zoom](../docs/media/knoppen/zoom.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Zoom.zip)

[![De paarse cursor van Noor volgen en de actieve webconsole van SW-BRU-ACC2 herkennen](../docs/media/demos/muis-volgen.gif)](../docs/media/demos/muis-volgen.gif)

[![Installeer Muis volgen](../docs/media/knoppen/volgen.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Muis-volgen.zip)

## Vijf installaties in beeld

### Console-aanwezigheid

Bekijk wie een webconsole open heeft. **GNS3 Web UI 3.1.0a6 · Linux · nginx en HTTPS.**

[![Bekijk wie een webconsole open heeft](../docs/media/demos/consoles.gif)](../docs/media/demos/consoles.gif)

[![Installeer Console-aanwezigheid](../docs/media/knoppen/consoles.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Console-aanwezigheid.zip) · [Stappenplan en test](console-presence/)

### Configcache

Bewaar configuraties per project en download één ZIP. **Linux-compute · eigen exports of ondersteunde gestopte QEMU-VM’s.**

[![Bewaar configuraties per project en download één ZIP](../docs/media/demos/cache-lokaal.gif)](../docs/media/demos/cache-lokaal.gif)

[![Installeer Configcache](../docs/media/knoppen/cache-lokaal.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Configcache.zip) · [Stappenplan en test](configcache/)

### Web Serial

Open een lokaal configuratiebestand voor je USB-console. **Linux-server · Chrome of Edge op je laptop.**

[![Open een lokaal configuratiebestand voor je USB-console](../docs/media/demos/web-serial.gif)](../docs/media/demos/web-serial.gif)

[![Installeer Web Serial](../docs/media/knoppen/web-serial.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Web-Serial.zip) · [Stappenplan en test](web-serial/)

### Labbeheer

Beheer DHCP, DNS of Zabbix vanuit de console. **Ubuntu-gast met de gekozen diensten.**

[![Beheer DHCP, DNS of Zabbix vanuit de console](../docs/media/demos/labbeheer.gif)](../docs/media/demos/labbeheer.gif)

[![Installeer Labbeheer](../docs/media/knoppen/labbeheer.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Labbeheer.zip) · [Stappenplan en test](labbeheer/)

### LabBridge

Verbind je GNS3 Cloud met een fysieke labpoort. **Linux-compute en bridge-VM · twee netwerkkaarten in de VM.**

[![Verbind je GNS3 Cloud met een fysieke labpoort](../docs/media/demos/labbridge.gif)](../docs/media/demos/labbridge.gif)

[![Installeer LabBridge](../docs/media/knoppen/labbridge.png)](https://github.com/r1089002/gns3-schoollab/releases/latest/download/LabBridge.zip) · [Stappenplan en test](labbridge/)
