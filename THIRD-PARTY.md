# Herkomst en gebruiksrechten

De topologie, configuratievoorbeelden en eigen uitbreidingen komen uit het Schoollab-project. Deze repository verleent geen nieuwe rechten op firmware, vendor-images, schoolmateriaal of upstreamcode. Voor verdere distributie van projectmateriaal stem je af met de rechthebbenden.

De [hardwarestencils](stencils/) komen uit de projectbibliotheek en de as-built tekeningen van Rack 4. Merknamen en herkenbare apparaatbeelden identificeren de gebruikte hardware.

- **GNS3.** Server, Web UI, ingebouwde symbolen, VPCS en uBridge komen via de upstreamleveranciers. De weboverlay gebruikt een bestaande installatie en voegt lokale JavaScript-modules toe. [GNS3 Server](https://github.com/GNS3/gns3-server) · [GNS3 Web UI](https://github.com/GNS3/gns3-web-ui)
- **Cisco.** IOSv en beide schoolvarianten van IOSvL2 vereisen passende gebruiksrechten. Het register geeft de referentiebestandsnamen en hashes. [Cisco CML-voorwaarden](https://www.cisco.com/c/dam/en_us/about/doing_business/legal/seula/Cisco-Modeling-Labs-SEULA.pdf)
- **Palo Alto Networks.** Verkrijg een passende VM-Series KVM-image en de eigen licentie via de leverancier. [Customer Support Portal](https://support.paloaltonetworks.com/)
- **Microsoft, Ubuntu en Docker.** Download de installatiemedia of basisimages van de leverancier. Elke lokaal gebouwde VM krijgt nieuwe accounts, hostkeys en configuraties. [Windows Server 2022](https://www.microsoft.com/en-us/evalcenter/evaluate-windows-server-2022) · [Ubuntu Noble](https://releases.ubuntu.com/noble/) · [Debian op Docker Hub](https://hub.docker.com/_/debian)
- **Tftpd64, Kea, BIND, Zabbix en Grafana.** De handleiding gebruikt upstreamsoftware of distributiepakketten. Raadpleeg de bijbehorende licentie bij installatie of verdere distributie. [Tftpd64](https://github.com/PJO2/tftpd64) · [ISC](https://www.isc.org/) · [Zabbix](https://www.zabbix.com/) · [Grafana](https://grafana.com/)
