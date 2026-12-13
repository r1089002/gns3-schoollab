# Je eerste pakket volgen

Traffic Markers is een functie van GNS3 3.1. In de ZIP staat een tekstbestand met zeven filters uit 24Fa. Je kunt de filters kopiëren naar je eigen project.

## Probeer een ping

1. Open een project met twee verbonden clients. Gebruik je het minilab **Eerste ping**, start dan de twee VPCS en de switch.
2. Open **Markers** en daarna **Marker Manager**. Zoek **Demo-Ping** in `filters.txt`. Kopieer de regel met het filter naar **BPF expression**. Een BPF-filter bepaalt welke pakketten de markering laten oplichten.
3. Geef de marker een naam en een vrije tag. Kies een kleur en een duur van 1200 ms. Maak de marker aan en kies bij **Links** de kabels van de clients. Activeer de marker.
4. Open de console van PC-1 en voer `ping 192.0.2.12` uit. Gebruik in een eigen project het adres van je tweede client.
5. De gekozen links lichten op bij ICMP-verkeer. Controleer ook of PC-1 een antwoord ontvangt. Pauzeer de marker na de proef.

## Andere tests

Gebruik Demo-DHCP bij een leasevernieuwing en Demo-DNS bij een naamopzoeking. Demo-SNMP bevat het Schoollab-adres van Zabbix. Pas dat adres aan je eigen monitoringserver aan. Kies voor HSRP en LACP trunkverbindingen die deze protocollen gebruiken. Demo-Syslog hoort op de verbinding naar de logserver.
