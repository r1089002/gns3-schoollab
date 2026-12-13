# Uitbreidingen kiezen en installeren

[Home](../README.md) · [Server opbouwen](01-server.md) · [Controleplan](06-controle.md)

| Uitbreiding | Wat er beschikbaar is |
| --- | --- |
| Zoom, pan en Hele project in beeld | Installeerbare browseroverlay voor de standaard GNS3 Web UI 3.1.0a6 |
| Muis volgen en samenwerken | Dezelfde overlay met cursorweergave, aanwijzen, selectie en het volgen van de kaart van een deelnemer |
| Console-aanwezigheid | [Paneel met actieve webconsoles](../addons/console-presence/) voor je eigen projecten |
| Upload config via Web Serial | [Uploader met lokale bestandskeuze](../addons/web-serial/) voor Cisco en specifieke PAN-OS-profielen |
| Traffic Markers en Replay | Bij de topologie geleverde definities en een installatie- en testprocedure |
| Configcache en rack | [Eigen configuratieopnames](../addons/configcache/) en aparte documentatie voor de rackintegratie |
| LabBridge | [Losse tunnel tussen je compute en labpoort](../addons/labbridge/) |
| Hostmonitoring en NTP | Herbouwinstructies voor de Zabbix- en tijdsynchronisatiediensten |

## Zoom en Muis volgen

Werk je met één losse ZIP? Volg dan de [stappen voor het uitgepakte pakket](zoom.md). Onderstaande opdrachten gebruiken de mapstructuur van de volledige repository.

De cameramodule verankert zoom in het zichtbare kaartvlak en voegt een knop **Hele project in beeld** toe. De samenwerkingsoptie deelt scènecoördinaten binnen het geopende GNS3-project en gebruikt de werkelijke GNS3-identiteit. De WebSocket-service controleert de browserverwijzing, projecttoegang en periodiek de actuele rechten. Als de presentator vertrekt of de volger zelf navigeert, eindigt volgen.

### Web UI-overlay bouwen

De [overlaybuilder](../addons/web-ui/build_overlay.py) controleert de SHA-256 van het originele a6-browserbestand en schrijft naar een nieuwe map. Geef de originele `gns3server/static/web-ui` uit de pip-installatie op. Voeg `--collaboration` toe voor Muis volgen. Laat de optie weg voor uitsluitend Zoom.

```bash
BASE_UI=$(sudo /opt/gns3-schoollab/bin/python -c \
  'from pathlib import Path; import gns3server; print(Path(gns3server.__file__).parent / "static/web-ui")')
python3 addons/web-ui/build_overlay.py --source "$BASE_UI" --collaboration
sudo python3 addons/web-ui/build_overlay.py --source "$BASE_UI" \
  --output /srv/gns3/schoollab-web-ui --collaboration
```

Voer de eerste opdracht zonder `--output` uit om compatibiliteit te controleren. Maak daarna een systemd-drop-in voor de nieuwe `gns3-schoollab`-service. Vervang `PAD_NAAR_ORIGINELE_WEB_UI` door de uitgeschreven waarde van `$BASE_UI`.

```ini
[Service]
BindReadOnlyPaths=/srv/gns3/schoollab-web-ui:PAD_NAAR_ORIGINELE_WEB_UI
```

### Samenwerkingsservice starten

Voor Muis volgen heb je ook een eigen HTTPS-naam nodig. Maak op dezelfde server een Python-venv voor `addons/web-ui/requirements.txt` en laat de dienst als `gns3` draaien. Test hem eerst rechtstreeks onder een serviceaccount. Vervang de voorbeeldherkomst door je werkelijke HTTPS-herkomst, inclusief afwijkende poort wanneer die deel van de URL is.

```bash
sudo python3 -m venv /opt/schoollab-presence
sudo /opt/schoollab-presence/bin/pip install -r addons/web-ui/requirements.txt
sudo -u gns3 /opt/schoollab-presence/bin/python addons/web-ui/run_presence.py \
  --origin https://lab.example.test
```

Maak voor permanent gebruik een systemd-service met `User=gns3`, `After=gns3-schoollab.service` en dezelfde opdracht in `ExecStart` met absolute paden. Neem [nginx-presence.conf](../addons/web-ui/nginx-presence.conf) op **in** het TLS-serverblok van GNS3. Test vóór de reload met `sudo nginx -t`. Plan de herstart van GNS3 wanneer de labnodes stilstaan en open het project opnieuw in twee browsers met verschillende gebruikers. [GNS3 Web UI](https://docs.gns3.com/docs-3.1-en/web-ui/project-topology)

Open op beide plaatsen hetzelfde project. Beweeg over de kaart, controleer de andere cursor en volg daarna een deelnemer. Klik of zoom lokaal om volgen te stoppen. Herhaal met twee verschillende projecten om de scheiding te testen. Voor terugrol verwijder of deactiveer je uitsluitend de nieuwe drop-in, stop je de optionele samenwerkingsservice en herstart je GNS3 tijdens een geschikt testmoment. De originele Web UI is daarvoor aanwezig in de venv.

## Upload config via Web Serial

Begin met de [losse installatie en lokale bestandskiezer](../addons/web-serial/). Hieronder volgt de optionele rackvariant.

Start lokaal vanuit de hoofdmap een webserver met `python3 -m http.server 8765 --bind 127.0.0.1 --directory addons/web-serial`. Open `http://localhost:8765` in Chrome of Edge en kies de juiste pagina. Je kunt ook alleen de map `addons/web-serial` met HTTPS intern hosten. [Web Serial API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Serial_API)

| Pagina | Bediening |
| --- | --- |
| `upload.html` | Ontvang een Cisco-config uit GNS3 en kies het profiel voor de access-switch, core-switch of router |
| `palo-upload.html` | Ontvang de PAN-OS-bron uit Configcache en bekijk de omzetting voor het gekozen firewallprofiel |
| `pa220-upload.html` | Afzonderlijke PA-220-pagina voor de bijbehorende hardwareprocedure |

Controleer de preview, modelnaam, IOS/PAN-OS-versie en prompt. Kies dan pas de COM-poort van het bedoelde fysieke labtoestel via de gebruikersknop. Doe de eerste proef met een losgekoppelde uplink. Controleer na toepassing de running-config of PAN-OS-kandidaat. Opslag op een Cisco-toestel en een PAN-OS-commit zijn afzonderlijke bedieningsstappen.

De rackvariant gebruikt `rack-upload.html` met een bronframe, `postMessage` en versiegebonden GNS3-koppelingen. Stel bij eigen integratie `SOURCE_ORIGINS` in [upload-settings.mjs](../addons/web-serial/upload-settings.mjs) in op de exacte GNS3-HTTPS-herkomst en controleer ook `event.source`. Bij rechtstreeks openen wacht de pagina op de [koppeling met de bron](../addons/web-serial/).

## Traffic Markers en Replay

De import bewaart de globale DHCP-, DNS-, Ping- en SNMPv3-markerdefinities. HSRP en LACP hebben kabelmarkers op de coreverbindingen. De Syslog-kabelmarker staat op de link naar TFTPD64-BRU. Ze starten gepauzeerd of uit. Selecteer in de **Marker Manager** de bedoelde links en activeer één proef tegelijk. Voor Replay dient `sharkd` beschikbaar te zijn op de Linux-compute. Het bijbehorende Wireshark-containerbeeld is optioneel. [GNS3 3.1 Traffic Insight](https://docs.gns3.com/docs-3.1-en)

| Markering | Verkeer voor de test |
| --- | --- |
| Demo-DHCP | Vernieuw een lease op PC-BRU1 en controleer het leasebestand op de server |
| Demo-DNS | Vraag `dns.allsafe.test` op vanaf een client en controleer het A-antwoord |
| Demo-Ping | Ping een overliggende subnetgateway en controleer ICMP Request en Reply |
| Demo-SNMP | Laat Zabbix een bestaande SNMPv3-interfacecounter ophalen |
| Demo-HSRP, Demo-LACP | Vergelijk een geplande failover met buurstatus, bundelleden en doorlopend cliëntverkeer |
| Demo-Syslog | Genereer een bekende melding en controleer de ontvangst op Windows |

## Configcache, rack en LabBridge

Gebruik de [integratiehandleiding](07-integraties.md) voor de onderdelen die een eigen backend, fysieke LabBridge of projectspecifieke koppeling nodig hebben. Begin met de virtuele variant en de [configuraties per toestel](../configs/).
