# Zoom installeren op je GNS3-server

De knop **Hele project in beeld** past de kaart aan je venster aan. Je kunt deze uitbreiding gebruiken in je eigen project. De ZIP bevat de code om een aparte kopie van de Web UI te bouwen.

## Wat heb je nodig?

- Een eigen Linux-testserver met de originele GNS3 Web UI **3.1.0a6**, Python 3.10 of hoger en systemd. De bouwtool controleert de exacte versie van het JavaScript-bestand.
- Toegang tot de terminal van de server. De wijziging geldt voor alle projecten op die server.
- De uitgepakte map van **Zoom** of **Muis-volgen** op de server. Muis volgen bevat Zoom al. Gebruik één pakket per installatie.

## 1. Controleer je installatie

Open een terminal in de map met `build_overlay.py`. Voer de blokken in dezelfde Bash-sessie uit. Zoek je dienst met `systemctl list-units --type=service | grep -i gns3` en lees de Python-locatie met `systemctl cat NAAM`. De voorbeelden gebruiken de Schoollab-installatiemap en servicenaam. Pas die twee waarden aan als jouw server andere namen gebruikt.

```bash
GNS3_PYTHON=/opt/gns3-schoollab/bin/python
GNS3_SERVICE=gns3-schoollab
systemctl status "$GNS3_SERVICE" --no-pager
BASE_UI=$("$GNS3_PYTHON" -c 'from pathlib import Path; import gns3server; print(Path(gns3server.__file__).parent / "static/web-ui")')
python3 build_overlay.py --source "$BASE_UI"
```

Je verwacht een actieve dienst en een bestandsnaam die met `main-schoollab-` begint. Bij een afwijkende versie stopt de controle. Gebruik dan de originele Web UI van de ondersteunde versie. Controleer met `systemctl cat "$GNS3_SERVICE"` of de dienst dezelfde Python-installatie gebruikt en of er al een aangepaste Web UI gekoppeld is.

## 2. Bouw de uitbreiding

De volgende opdracht kiest de functies van de uitgepakte map. De bouwtool verwacht een nieuwe doelmap. Kies bij een tweede installatie een nieuwe naam, zodat je de vorige versie kunt terugzetten.

```bash
OVERLAY=/srv/gns3/schoollab-web-ui
EXTRA=()
if test -f run_presence.py; then
    EXTRA=(--collaboration)
fi
sudo python3 build_overlay.py --source "$BASE_UI" --output "$OVERLAY" "${EXTRA[@]}"
ls "$OVERLAY/schoollab"
```

Controleer of je `camera-control.mjs` ziet. Bij Muis volgen zie je ook `presence-client.mjs`, `collaboration-ui.mjs` en `awareness.mjs`. Ga bij een fout eerst terug naar stap 1.

## 3. Koppel de Web UI

Bekijk met dit commando de twee regels voor je eigen server.

```bash
printf '[Service]\nBindReadOnlyPaths=%s:%s\n' "$OVERLAY" "$BASE_UI"
```

Open de aanvullende configuratie via `sudo systemctl edit "$GNS3_SERVICE"`. Plaats de twee getoonde regels boven de scheidingslijn in de editor. Bewaar bestaande instellingen. Als je een eerdere Schoollab-versie vervangt, wijzig dan de bestaande koppeling voor hetzelfde doelpad.

Sluit je labwerk af en stop de labnodes vóór de herstart. Voer daarna uit.

```bash
sudo systemctl restart "$GNS3_SERVICE"
systemctl is-active "$GNS3_SERVICE"
```

## 4. Test en herstel

Je verwacht `active`. Vernieuw de Web UI met **Ctrl+F5**. Open een project en klik op **Hele project in beeld**. Sleep het gewenste onderdeel naar het midden, rol het muiswiel omhoog en klik opnieuw op de knop. Alle toestellen horen weer in beeld te staan.

Om terug te keren, open je opnieuw `sudo systemctl edit "$GNS3_SERVICE"`. Haal alleen de toegevoegde koppeling weg of herstel de vorige waarde. Verwijder ook de zelf toegevoegde sectiekop als die leeg blijft. Bewaar en herstart de dienst tijdens een rustig labmoment.

## Muis volgen toevoegen

Deze stap hoort bij **Muis-volgen.zip**. Gebruik twee GNS3-accounts met toegang tot hetzelfde project. Je hebt een werkende GNS3-website met HTTPS en nginx nodig. De voorbeelden gaan uit van de gebruiker `gns3`, een lokale GNS3-API op poort 3080 en een vrije lokale poort 3081.

### Start de samenwerkingsdienst

Vervang `https://lab.example.test` door het adres uit de browser, inclusief een eventuele afwijkende poort. Laat het pad en de afsluitende schuine streep weg.

```bash
sudo python3 -m venv /opt/schoollab-presence
sudo /opt/schoollab-presence/bin/pip install -r requirements.txt
sudo install -m 644 run_presence.py presence_server.py /opt/schoollab-presence/
sudo -u gns3 /opt/schoollab-presence/bin/python /opt/schoollab-presence/run_presence.py --origin https://lab.example.test
```

Laat de terminal voor de test open. Je verwacht een luisterende dienst op `127.0.0.1:3081`. Bij een andere lokale GNS3-poort voeg je bijvoorbeeld `--gns3-port 3082` toe.

### Verbind nginx en test met twee accounts

1. Open in een tweede terminal het nginx-configuratiebestand voor de GNS3-website. Bewaar een kopie. Plak de inhoud van `nginx-presence.conf` binnen het HTTPS-`server`-blok, naast de bestaande `location /`.
2. Controleer met `sudo nginx -t`. Voer bij succes `sudo systemctl reload nginx` uit.
3. Open hetzelfde project in twee browserprofielen met verschillende accounts. Schakel de cursors in. Klik op de avatar van de andere gebruiker en kies **Volg persoon**.
4. Laat de andere gebruiker over de kaart bewegen en inzoomen. Controleer de gekleurde cursor en de melding **Je volgt**. Klik op **Stoppen**.

Sluit de testdienst af met **Ctrl+C**. Voor een permanente installatie gebruik je de geteste Python-opdracht in een eigen systemd-service onder `User=gns3`. Voor terugrol verwijder je de toegevoegde nginx-locatie, test en herlaad je nginx en herstel je de Web UI volgens stap 4.

Het extra consolesymbool bij de toestellen hoort bij de projectspecifieke rackintegratie. Deze installatie geeft je Zoom, gedeelde cursors en het volgen van de kaart.
