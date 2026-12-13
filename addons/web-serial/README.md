# Web Serial

Open een lokaal configuratiebestand voor je USB-console.

**Installatieplek** · Linux-server · Chrome of Edge op je laptop.

![Demo van Web-Serial](../../docs/media/demos/web-serial.gif)

De webpagina draait op je eigen server. Je laptop leest het bestand en bedient de USB-poort. De demo stopt vóór het openen van de poort. Een test met een bestand kan zonder kabel.

## 1. Installeer het pakket

[Download Web-Serial.zip](https://github.com/r1089002/gns3-schoollab/releases/latest/download/Web-Serial.zip). Kopieer de ZIP met SFTP of `scp` naar je eigen Linux-omgeving. Open daar de terminal in de map met de ZIP. Gebruik Python 3.10 of hoger en `unzip`.

```bash
unzip Web-Serial.zip
cd Web-Serial
python3 -IB install.py
```

Je verwacht **Geïnstalleerd in** met als doel `~/.local/share/schoollab/Web-Serial`. Bewaar de uitgepakte map voor het verwijderen. Bestaat de doelmap al, controleer dan eerst je vorige installatie.

## 2. Open de pagina via SSH

Start op de server de lokale webserver en laat de terminal open.

```bash
python3 -B ~/.local/share/schoollab/Web-Serial/serve.py
```

Open op je laptop een tweede terminal. Vervang `gebruiker@server` door je SSH-adres.

```bash
ssh -N -L 127.0.0.1:8765:127.0.0.1:8765 gebruiker@server
```

Ga in Chrome of Edge naar [de lokale uploader](http://127.0.0.1:8765). Bij een lokale Linux-installatie op dezelfde laptop kun je de SSH-stap overslaan.

## 3. Test zonder toestel

Sla de volgende tekst op als `SW-01.cfg`. Kies **Cisco IOS** en **Bestand kiezen**. Je verwacht de naam **SW-01**, een gecontroleerde bron en een verbroken console. Dit is het einde van de oefening.

```text
version 15.2
hostname SW-01
interface Loopback0
 description Oefening
end
```

Gebruik voor Cisco een volledige IOS-tekstconfiguratie met `version`, `hostname` en `end`. De Palo Alto-profielen zijn beperkt tot de 24Fa-indeling van FW-BRU of FW-NY en een geschikte PAN-OS 11.2 set-export. De XML uit de configuratiegalerij is voor import in PAN-OS. Beoordeel een conversiewaarschuwing vóór gebruik.

## 4. Optioneel met een fysiek labtoestel

Maak een back-up. Controleer de doelnaam, het model, de firmware, poorten en alle commando’s. Sluit andere terminalprogramma’s. Kies **Verbinden**, selecteer je eigen COM-poort en controleer de prompt. Stop bij twijfel. Alleen als alle controles kloppen en je de wijziging wilt uitvoeren, kies je de uploadfunctie. Controleer de configuratie daarna op het toestel. Een voltooide overdracht bewijst geen blijvende opslag.

Ontbreekt de pagina, controleer dan beide terminals en poort 8765. Bij een geweigerde bron controleer je formaat en volledigheid.

## Verwijderen

Sluit de USB-sessie, de browserpagina en beide opdrachten met **Ctrl+C**. De installatie kan wijzigingen aan een extern toestel niet terugdraaien. Ga in de terminal terug naar de uitgepakte map en voer uit.

```bash
python3 -IB install.py --remove
```
