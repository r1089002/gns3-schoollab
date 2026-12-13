# Optioneel de oorspronkelijke 24Fa-integraties herbouwen

Gebruik voor een eigen project de [zelfstandige pakketten](../addons/). Dit hoofdstuk beschrijft de extra koppelingen van het oorspronkelijke rack.

[Home](../README.md) · [Add-ons](05-addons.md)

## Configcache en rack

De oorspronkelijke 24Fa-integratie gebruikt een uitleesworker, project- en noderechten in GNS3 en een browserpaneel voor downloads. Configcache bewaart voor Cisco de startup-config en voor PAN-OS de gecommitte XML. Bewaar snapshots per project, node, opname- en verificatietijd. Houd consolelease en bereik van elk serviceaccount beperkt. Richt de downloads in als zichtbaar voor wie in GNS3 toegang tot die projectconsole heeft.

In de originele werkstroom toont Configcache negen Cisco- en twee PAN-OS-bestanden. Het ZIP-archief bundelt de beschikbare configuraties. De offline-uitbreiding verifieert de signatuur van een **opgeslagen** configuratie wanneer een node gestopt is. Toon de opnametijd van het cachebestand. Voer voor een actuele Cisco running-config een afzonderlijke export uit met `show running-config`. Gebruik lokaal toegewezen GNS3-project-ID's, een nieuw serviceaccount en een gescheiden cachepad.

De [Web Serial-uploader](../addons/web-serial/) ontvangt brongegevens van de rackomgeving. Koppel de knoppen aan de juiste nodes, projectrechten en uitleesdienst. Controleer een download ook terwijl het bedoelde apparaat gestopt is en noteer de bijbehorende snapshotdatum.

De [module voor schijfverificatie](../addons/configcache/) is beschikbaar om in een gecontroleerde lokale worker te integreren.

## LabBridge naar een fysiek rack

De virtuele situatie gebruikt `VMNET-LAPTOP` met drie vaste serverkabels. Het fysieke ontwerp verplaatst één uplink naar `VMNET-LAPTOP-FYSIEK`. De Cloud-node is daarvoor vrijgehouden. Bouw op de nieuwe server een eigen TAP-interface en beheer een versleuteld WireGuard-traject naar de Linux-bridgegast. Binnen dat traject transporteert GRETAP de Ethernetframes. Voor een VMware-laptop biedt een NIC met NAT toegang tot WireGuard. De tweede NIC gaat via het gekozen VMnet naar de fysieke labpoort. Het transitpad heeft eigen tunneladressen. Laat `lab0` op de bridgegast zonder lab-IP werken en configureer het IPv4-adres op het echte eindapparaat.

1. Maak voor beide tunneluiteinden eigen sleutels en WireGuard-adressen. Beperk het tunnelbereik tot de twee eindpunten.
2. Koppel op beide hosts de eigen GRETAP-interface en lab-TAP of Ethernetinterface aan precies één bridge. Controleer de laag-2-koppeling met `bridge link` en `ip -d link show`.
3. Configureer `VMNET-LAPTOP-FYSIEK` om alleen de bedoelde lab-TAP te tonen en noteer de adapterindex. Laat de servers op hun bestaande virtuele switchpoorten.
4. Verplaats in het **testproject** de ene uplink van ACC1 naar de fysieke Cloud. Controleer per kabelrichting ARP en verkeer tussen een labclient en de drie serverrollen. Gebruik de bekabelingstabel om de virtuele uitwijkroute vast te houden.
5. Test tunnelverlies. Laat bij weggevallen heartbeat de virtuele uplink terugkomen voordat een volgende fysieke poging start. Controleer dat beide uplinks afzonderlijk worden gebruikt om een kring te voorkomen.

De oorspronkelijke implementatie bewaakt project, kabelmapping en heartbeat. De draagbare kaart levert de aansluitpunten voor een nieuwe site. Automatisch omschakelen vereist integratie met de lokaal gekozen project-, poort- en tunnelidentiteiten.

De [losse versie van LabBridge](../addons/labbridge/) koppelt één labpoort aan je compute. Je kiest in je project zelf de kabel. Houd de sleutels en GNS3-toegang op je eigen systemen.

## Hostmonitoring en NTP

Laat de Zabbix-VM voor monitoring een eigen beperkte gegevensbron aanspreken. Meet `MemAvailable`, CPU en vrije ruimte van het volume met de projectdisks. Zabbix-agentgegevens van de gast en de Proxmox-hostmeting tonen verschillende lagen. Meet ook enkele zware nodes tijdens gelijktijdige boot.

Gebruik een eigen gesynchroniseerde lokale NTP-bron en sta UDP 123 alleen toe vanaf relevante labnetwerken. Controleer op IOS `show ntp associations` én `show clock detail`. Vergelijk of de node werkelijk synchroniseert na een afgesproken wachttijd en na een herstart.
