# De 24Fa-demo’s

[Projectoverzicht](../README.md) · [Add-ons](../addons/)

De dertien GIF’s zijn rondleidingen op basis van de 24Fa-projectkaart en schermafdrukken uit het lab. De VNC-demo’s combineren een vereenvoudigd menu met eerdere schermbeelden van de Windows- en Zabbix-gast. De zoomdemo gebruikt de [cameramodule](../addons/web-ui/frontend/camera-control.mjs). Noor en Sam zijn fictieve deelnemers. De switchconsole toont voorbeeldoutput en het ICMP-pad is geanimeerd. De Configcache-melding komt uit een eerdere export in het lab.

| Demo | Handeling in 24Fa | Bestanden |
| --- | --- | --- |
| Console-aanwezigheid | Bekijk wie een webconsole open heeft. [Stappenplan](../addons/console-presence/) | [GIF](media/demos/consoles.gif) · [Stilstaand beeld](media/demos/consoles.png) |
| Configcache | Bewaar configuraties per project en download één ZIP. [Stappenplan](../addons/configcache/) | [GIF](media/demos/cache-lokaal.gif) · [Stilstaand beeld](media/demos/cache-lokaal.png) |
| Web Serial | Open een lokaal configuratiebestand voor je USB-console. [Stappenplan](../addons/web-serial/) | [GIF](media/demos/web-serial.gif) · [Stilstaand beeld](media/demos/web-serial.png) |
| Labbeheer | Beheer DHCP, DNS of Zabbix vanuit de console. [Stappenplan](../addons/labbeheer/) | [GIF](media/demos/labbeheer.gif) · [Stilstaand beeld](media/demos/labbeheer.png) |
| LabBridge | Verbind je GNS3 Cloud met een fysieke labpoort. [Stappenplan](../addons/labbridge/) | [GIF](media/demos/labbridge.gif) · [Stilstaand beeld](media/demos/labbridge.png) |
| Windows Server openen | Kies bij TFTPD64-BRU **Web console in new tab**. [Stappen](eerste-sessie.md#windows-server-openen) | [GIF](media/demos/windows-vnc.gif) · [Stilstaand beeld](media/demos/windows-vnc.png) |
| Zabbix naast de kaart | Kies bij ZABBIX-BRU **Web console (Inline)**. [Stappen](eerste-sessie.md#zabbix-naast-je-kaart) | [GIF](media/demos/zabbix-inline.gif) · [Stilstaand beeld](media/demos/zabbix-inline.png) |
| Inzoomen en terug naar het overzicht | Sleep Brussel naar het midden in **Pan workspace**. Rol het muiswiel omhoog en klik vervolgens één keer op **Hele project in beeld** in de linkerwerkbalk. | [GIF](media/demos/zoom-overzicht.gif) · [Stilstaand beeld](media/demos/zoom-overzicht.png) |
| Muis volgen en consolegebruik | Klik op de avatar van Noor en kies **Volg persoon**. Volg haar paarse cursor. Beweeg je muis over SW-BRU-ACC2 zodra het paarse `>_` verschijnt. Bij Noor staat **webconsole verbonden** en bij Sam **geselecteerd**. | [GIF](media/demos/muis-volgen.gif) · [Stilstaand beeld](media/demos/muis-volgen.png) |
| Toestel selecteren | Klik op SW-BRU-ACC2 in Rack 4. De switch krijgt dezelfde blauwe markering in het rack en op de logische topologie. | [GIF](media/demos/toestel-selecteren.gif) · [Stilstaand beeld](media/demos/toestel-selecteren.png) |
| Webconsole openen | Dubbelklik op SW-BRU-ACC2. Voer `show interfaces status` uit om de poortstatus en het VLAN te bekijken. | [GIF](media/demos/webconsole.gif) · [Stilstaand beeld](media/demos/webconsole.png) |
| Traffic Markers | Kies de betrokken verbindingen in Marker Manager en activeer Demo-Ping. De GIF schetst request en reply over de links tussen PC-BRU2, SW-BRU-ACC2 en SW-BRU-CORE2. | [GIF](media/demos/traffic-markers.gif) · [Stilstaand beeld](media/demos/traffic-markers.png) |
| Configuraties exporteren | Open Configcache in de werkbalk. Klik op **Download alle configs** om de beschikbare configuratiekopieën in één ZIP te bundelen. | [GIF](media/demos/configcache.gif) · [Stilstaand beeld](media/demos/configcache.png) |

De losse Console-aanwezigheid toont het echte paneel met een gesimuleerde tweede gebruiker. Configcache en Web Serial gebruiken oefenbestanden. Labbeheer toont de menupaden met voorbeeldstatussen. De LabBridge-animatie schetst de tunnel en de pingtest.

Voor een eigen demonstratie volg je de [Traffic Markers-handleiding](05-addons.md#traffic-markers-en-replay) en de [integratie voor het rack en Configcache](07-integraties.md#configcache-en-rack). De voorbereide [configuraties per apparaat](../configs/) zijn ook zonder Configcache te downloaden.
