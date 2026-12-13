"""Alleen commentaar toevoegen; bestaande actieve parameters nooit dupliceren."""
SERVER_EXPLANATION='''
# --- ZABBIX LINUX BEHEER UITLEG ---
# Bewerken via beheer maakt een werkkopie. Opslaan is nog niet toepassen.
# Sluit Nano met F2 of Ctrl+X; kies vervolgens controleren en verschillen.
# Verander slechts een bestaande actieve sleutel tegelijk. Dubbele sleutels fout.
# DBName/DBUser/DBPassword horen bij de installatie; niet los aanpassen.
# Voorbeelden hieronder zijn blanco en NIET ACTIEF. De # laat je staan
# totdat je een juiste waarde hebt. Bestaat de sleutel al? Wijzig die regel.
# TEMPLATE 1 NIET ACTIEF: timeout in seconden, geldige waarde 1 t/m 30.
# Timeout=<SECONDEN>
# TEMPLATE 2 NIET ACTIEF: configuratiecache. Meer cache verbruikt RAM.
# CacheSize=<GROOTTE_BIJVOORBEELD_32M>
# TEMPLATE 3 NIET ACTIEF: trage queries loggen, tijd in milliseconden.
# LogSlowQueries=<MILLISECONDEN>
'''
AGENT_EXPLANATION='''
# --- ZABBIX LINUX BEHEER UITLEG ---
# Klassieke zabbix-agent. Dit bestand gebruikt Sleutel=Waarde, geen JSON.
# Een werkkopie opslaan wijzigt de actieve agent nog niet.
# Controleer, bekijk verschillen en pas bewust toe. Sluit Nano met F2/Ctrl+X.
# Vul nooit tegelijk een bestaande EN een tweede nieuwe actieve sleutel in.
# TEMPLATE 1 NIET ACTIEF: alleen deze Zabbix-servers mogen passief opvragen.
# Server=<IP_ADRES_ZABBIX_SERVER>
# TEMPLATE 2 NIET ACTIEF: doel voor actieve checks; meestal deze server.
# ServerActive=<IP_ADRES_ZABBIX_SERVER>
# TEMPLATE 3 NIET ACTIEF: exact de hostnaam zoals in de Zabbix-webinterface.
# Hostname=<UNIEKE_HOSTNAAM>
'''
