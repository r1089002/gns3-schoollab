# Gebruik je eigen GNS3-project

GNS3 staat al op je pc of server. Je kiest zelf welke onderdelen je toevoegt. Je hebt geen toegang tot de voorbeeldserver nodig. Voor deze privérepo moet je met je eigen GitHub-account zijn aangemeld en toegang hebben.

## Kies je startpunt

| Doel | Wat doe je? |
| --- | --- |
| [Eén add-on installeren](../addons/) | Controleer de installatieplek en versie. Klik op de groene knop, pak de ZIP uit en open `START.html`. |
| [Een netwerk tekenen](../stencils/) | Download een `.drawio`, open diagrams.net en kies **File → Open From → Device**. Kopieer het toestel naar je eigen tekening. Gebruik de PNG voor een verslag. |
| [Een configuratie overnemen](../configs/) | Kies je toestel, download de CFG of XML en maak een back-up. Vergelijk interfaces, VLAN’s en adressen met je eigen plan. Test eerst in een kopie. |
| [Een netwerk testen](../docs/02-project.md#eerste-ping) | Importeer [Eerste ping](../downloads/gns3-schoollab-eerste-ping.gns3project?raw=1). De ingebouwde clients en switch volstaan. |

**Nieuw op GitHub?** Als een klik de bestandsinhoud toont, gebruik je rechtsboven **Download raw file**. Voor een afzonderlijke download heb je geen Git, terminal of volledige kopie van deze repository nodig. Voor installatie op Linux heb je wel een terminal nodig.

## Windows Server openen

1. Open je eigen project in de GNS3 Web UI 3.1. Kies een QEMU-VM die je zelf hebt ingericht met Windows Server. In de GIF heet die `TFTPD64-BRU`.
2. Controleer bij de instellingen van de uitgeschakelde VM of **Console type** op **VNC** staat. Start de VM.
3. Klik met rechts op de node en kies **Web console in new tab**. Sta indien nodig pop-ups voor je eigen GNS3-adres toe.
4. Meld je met je eigen Windows-account aan. Controleer met `ipconfig` het adres van de gast en vergelijk het met je netwerkplan.

De VM draait op je GNS3-compute. [Web VNC](https://docs.gns3.com/docs-3.1-en/web-ui/use-web-vnc) toont het scherm in je browser, ook vóór de gast een IP-adres heeft. [Remote Desktop](https://learn.microsoft.com/en-us/windows-server/remote/remote-desktop-services/remotepc/remote-desktop-allow-access) gebruikt RDP en vereist een bereikbare Windows-gast met die functie ingeschakeld.

## Zabbix naast je kaart

Klik met rechts op een Linux-VM met VNC en kies **Web console (Inline)**. Versleep het venster om de kabels zichtbaar te houden. De GIF gebruikt een Zabbix-VM. Wil je hetzelfde menu? [Installeer Labbeheer in je VM](../addons/labbeheer/).

## De console van een switch

Klik met rechts op een draaiende Cisco-switch en kies **Web console (Inline)**. Voer `show interfaces status` uit. Vergelijk een poort en het VLAN met je eigen bekabeling. [GNS3 Web Console](https://docs.gns3.com/docs-3.1-en/web-ui/use-web-console)

## Rackbediening

Het fysieke rack in het voorbeeld toont een extra bediening van 24Fa. In je eigen GNS3-project open je de console via het contextmenu op de kaart. [Console-aanwezigheid](../addons/console-presence/) voegt een lijst met verbonden webconsoles toe, ook zonder rack.

## Optioneel het hele voorbeeld nabouwen

[24Fa importeren](02-project.md) · [Benodigde images](03-images.md) · [Diensten](04-diensten.md) · [Testplan](06-controle.md)
