# IP Terminal in je eigen lab

Met deze Docker-client controleer je vanaf een eindapparaat het IP-adres, de standaardroute en de verbinding met de gateway. Je hebt een GNS3-compute met Docker voor Linux op amd64 nodig.

## Bouw de client

Pak de ZIP uit op de compute en open de map met `Dockerfile`. Voer daar uit met een account dat Docker mag gebruiken.

```bash
docker build --platform linux/amd64 -t schoollab/ip-terminal:1.0 .
docker image inspect schoollab/ip-terminal:1.0 --format '{{.Id}}'
```

De tweede opdracht geeft het ID van het gebouwde image. Controleer bij problemen of Docker actief is en de compute de Debian-pakketten kan ophalen.

## Start een eerste proef

1. Maak in GNS3 een Docker-template met het lokale image `schoollab/ip-terminal:1.0`, één netwerkadapter en een Telnet-console. Gebruik de standaardstartopdracht van het image.
2. Voeg de client aan je testproject toe. Kies bij de omgevingsvariabelen `SCHOOLLAB_NODE=PC-BRU1` voor DHCP. Sluit de client aan op een VLAN met een DHCP-server en start de node.
3. Open de webconsole. Kies **1** voor het adres en de routes en **2** om de gateway te testen. Je verwacht een adres uit jouw DHCP-bereik en antwoorden van de gateway.

Bij een afwijkende interfacenaam stel je bijvoorbeeld `SCHOOLLAB_INTERFACE=end0` in. Controleer de echte naam via **4** en `ip -br link`.

De profielen PC-NY en PC-CHI gebruiken vaste adressen uit Schoollab. Optie 3 vraagt standaard `dns.allsafe.test` op bij `10.4.5.65`. Pas die waarden in `start-schoollab-client` aan en bouw opnieuw als je een eigen adresplan gebruikt.
