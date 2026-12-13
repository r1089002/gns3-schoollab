# Console-aanwezigheid

Bekijk wie een webconsole open heeft.

**Installatieplek** · GNS3 Web UI 3.1.0a6 · Linux · nginx en HTTPS.

![Demo van Console-aanwezigheid](../../docs/media/demos/consoles.gif)

Je krijgt het uitklapbare paneel **Webconsoles** op je eigen projectkaart. Het gebruikt je bestaande GNS3-accounts. De ZIP bevat alles van Zoom, de samenwerkingsdienst en optioneel Muis volgen. Eén gezamenlijke Web UI vervangt een eerdere Schoollab-overlay. Je hebt Linux met systemd, een originele Web UI 3.1.0a6, een lokale GNS3-API en nginx met HTTPS op hetzelfde adres nodig. Maak eerst een back-up van je configuratie.

## 1. Installeer het pakket

[Download Console-aanwezigheid.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Console-aanwezigheid.zip). Kopieer de ZIP met SFTP of `scp` naar je eigen Linux-omgeving. Open daar de terminal in de map met de ZIP. Gebruik Python 3.10 of hoger en `unzip`.

```bash
unzip Console-aanwezigheid.zip
cd Console-aanwezigheid
sudo python3 -IB install.py
```

Je verwacht **Geïnstalleerd in** met als doel `/opt/schoollab/Console-aanwezigheid`. Bewaar de uitgepakte map voor het verwijderen. Bestaat de doelmap al, controleer dan eerst je vorige installatie.

## 2. Bouw de webinterface naast je huidige installatie

Zoek met `systemctl list-units --type=service | grep -i gns3` je servicenaam. Lees met `systemctl cat NAAM` welke Python-omgeving die gebruikt. Vul de waarden hieronder in. Gebruik dezelfde Bash-sessie voor alle stappen.

```bash
cd /opt/schoollab/Console-aanwezigheid
SERVICE=gns3
PYTHON=/opt/gns3/bin/python
ORIGIN=https://lab.example.test
BASE=$("$PYTHON" -c 'from pathlib import Path; import gns3server; print(Path(gns3server.__file__).parent / "static/web-ui")')
UI=/opt/schoollab/Console-aanwezigheid-ui
systemctl status "$SERVICE" --no-pager
python3 -B build_overlay.py --source "$BASE" --consoles
sudo python3 -B build_overlay.py --source "$BASE" --consoles --output "$UI"
```

Beide opdrachten horen dezelfde naam met `main-schoollab-` te geven. Bij een afwijkende versie stopt de bouwtool. Je originele Web UI blijft intact. Voor gedeelde cursors voeg je aan beide bouwopdrachten `--collaboration` toe. Als een eerdere installatie de doelmap gebruikt, kies je een nieuwe doelmap.

## 3. Start de bijgeleverde dienst

Gebruik het exacte HTTPS-adres van de Web UI bij `ORIGIN`, inclusief eventuele poort en zonder schuine streep achteraan. Controleer of 3081 vrij is. Gebruik bij een vorige Muis volgen-installatie één bijgewerkte dienst en één nginx-locatie. Bewaar de vorige instellingen voor herstel.

```bash
sudo apt install python3-venv
sudo python3 -m venv /opt/schoollab/console-venv
sudo /opt/schoollab/console-venv/bin/pip install -r requirements.txt
sudo -u nobody /opt/schoollab/console-venv/bin/python -B run_presence.py --origin "$ORIGIN" --gns3-port 3080
```

Pas 3080 aan als je lokale GNS3-API een andere HTTP-poort gebruikt. Laat de testdienst open. Kopieer in een tweede terminal de inhoud van `/opt/schoollab/Console-aanwezigheid/nginx-presence.conf` binnen het bestaande HTTPS-`server`-blok van je GNS3-site. Controleer met `sudo nginx -t` en voer bij succes `sudo systemctl reload nginx` uit.

## 4. Activeer en test

Stop de testdienst met **Ctrl+C** in de eerste terminal. Toon de twee regels voor je GNS3-service.

```bash
printf '[Service]\nBindReadOnlyPaths=%s:%s\n' "$UI" "$BASE"
sudo systemctl edit "$SERVICE"
```

Voeg de getoonde regels boven de scheidingslijn toe. Vervang een bestaande koppeling naar hetzelfde doelpad. Bewaar alle andere instellingen. Sluit je projecten en stop de nodes voor je GNS3 herstart. Maak dan met `sudo systemctl edit --force --full schoollab-consoles.service` een nieuwe dienst met de volgende inhoud. Vervang het voorbeeldadres en de poort zoals in stap 3.

```ini
[Unit]
Description=Schoollab console-aanwezigheid
After=network.target

[Service]
DynamicUser=yes
ExecStart=/opt/schoollab/console-venv/bin/python -B /opt/schoollab/Console-aanwezigheid/run_presence.py --origin https://lab.example.test --gns3-port 3080
Restart=on-failure
NoNewPrivileges=yes

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now schoollab-consoles
sudo systemctl restart "$SERVICE"
systemctl is-active "$SERVICE" schoollab-consoles
```

Je verwacht twee keer `active`. Vernieuw met **Ctrl+F5**. Open je project in twee browserprofielen met verschillende gebruikers die allebei toegang hebben. Open met één gebruiker een webconsole van een draaiende node. Klap bij de andere gebruiker **Webconsoles** open. Je ziet de naam en het toestel. Sluit de console en controleer of de regel verdwijnt.

Bij **offline** controleer je de HTTPS-herkomst, de nginx-locatie en `journalctl -u schoollab-consoles -n 20`. De dienst gebruikt GNS3 voor identiteit en projecttoegang. Alleen gekoppelde browserterminals en Web VNC op dezelfde host melden hun verbinding. De indicator is gebaseerd op browserberichten en geeft geen exclusief slot of auditbewijs. De dienst leest de console-inhoud niet.

## Verwijderen

Herstel de vorige systemd-koppeling en nginx-configuratie. Test en herlaad nginx, stop de nodes en herstart GNS3. Voer `sudo systemctl disable --now schoollab-consoles` uit. Verwijder daarna alleen de zelf aangemaakte servicefile, virtuele Python-omgeving en gegenereerde UI-map als je ze niet meer gebruikt. Herstel een eventuele vorige service en voer `sudo systemctl daemon-reload` uit. Ga in de terminal terug naar de uitgepakte map en voer uit.

```bash
sudo python3 -IB install.py --remove
```
