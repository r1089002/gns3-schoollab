#!/usr/bin/env bash
# Alleen IN een NIEUWE Ubuntu Server 24.04 LTS-VM. Eerst een enkele NAT-adapter
# gebruiken voor pakketdownloads; daarna diezelfde adapter naar de labbridge.
# Uitvoeren: sudo bash 01-zabbix-installeren.sh
set +x
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Gebruik sudo.' >&2; exit 1; }
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || { echo 'Ubuntu Server 24.04 LTS nodig.' >&2; exit 1; }
[[ $(dpkg --print-architecture) == amd64 ]] || { echo 'Dit pakket is voor amd64.' >&2; exit 1; }
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ -f "$script_dir/03-zabbix-inrichten.py" ]] || { echo 'Kopieer de hele ubuntu-map.' >&2; exit 1; }
[[ ! -e /etc/zabbix/web/zabbix.conf.php ]] || { echo 'Er bestaat al een frontendconfig. Niet overschreven.' >&2; exit 1; }

apt-get update
apt-get install -y ca-certificates curl python3 mysql-server snmp
temp_dir=$(mktemp -d)
trust_before=''
cleanup() {
    if [[ -n $trust_before ]]; then
        mysql -e "SET GLOBAL log_bin_trust_function_creators = $trust_before;" >/dev/null 2>&1 || true
    fi
    rm -f -- "$temp_dir/zabbix-release.deb"
    rmdir -- "$temp_dir" 2>/dev/null || true
    unset db_password
}
trap cleanup EXIT
curl --fail --location --proto '=https' --tlsv1.2 \
  'https://repo.zabbix.com/zabbix/7.0/ubuntu/pool/main/z/zabbix-release/zabbix-release_latest_7.0+ubuntu24.04_all.deb' \
  --output "$temp_dir/zabbix-release.deb"
# Dit bootstrap-pakket komt via TLS van de leverancier; vervolgpakketten via apt-signaturen.
dpkg -i "$temp_dir/zabbix-release.deb"
apt-get update
apt-get install -y zabbix-server-mysql zabbix-frontend-php zabbix-apache-conf zabbix-sql-scripts zabbix-agent
systemctl enable --now mysql
systemctl stop zabbix-server || true
if [[ $(mysql -Nse "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='zabbix';") != 0 ]]; then
    echo 'Database zabbix bestaat al. Geen database vervangen; eerst onderzoeken.' >&2
    exit 1
fi
if [[ $(mysql -Nse "SELECT COUNT(*) FROM mysql.user WHERE User='zabbix';") != 0 ]]; then
    echo 'Databasegebruiker zabbix bestaat al. Niet vervangen.' >&2
    exit 1
fi
umask 077
db_password=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
mysql <<SQL
CREATE DATABASE zabbix CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE USER 'zabbix'@'localhost' IDENTIFIED BY '$db_password';
GRANT ALL PRIVILEGES ON zabbix.* TO 'zabbix'@'localhost';
SQL
trust_before=$(mysql -Nse 'SELECT @@GLOBAL.log_bin_trust_function_creators;')
mysql -e 'SET GLOBAL log_bin_trust_function_creators = 1;'
zcat /usr/share/zabbix-sql-scripts/mysql/server.sql.gz | mysql --default-character-set=utf8mb4 zabbix
mysql -e "SET GLOBAL log_bin_trust_function_creators = $trust_before;"
trust_before=''

# Het willekeurige DB-wachtwoord blijft in de VM, uitsluitend in de benodigde
# runtimeconfiguraties met beperkte bestandsrechten; niet in dit bronpakket.
printf '\nDBPassword=%s\n' "$db_password" >> /etc/zabbix/zabbix_server.conf
chown root:zabbix /etc/zabbix/zabbix_server.conf
chmod 640 /etc/zabbix/zabbix_server.conf
install -d -m 750 -o root -g www-data /etc/zabbix/web
cat > /etc/zabbix/web/zabbix.conf.php <<PHP
<?php
\$DB['TYPE'] = 'MYSQL';
\$DB['SERVER'] = 'localhost';
\$DB['PORT'] = '0';
\$DB['DATABASE'] = 'zabbix';
\$DB['USER'] = 'zabbix';
\$DB['PASSWORD'] = '$db_password';
\$DB['SCHEMA'] = '';
\$ZBX_SERVER = 'localhost';
\$ZBX_SERVER_PORT = '10051';
\$ZBX_SERVER_NAME = 'AllSafe BRU';
\$IMAGE_FORMAT_DEFAULT = IMAGE_FORMAT_PNG;
PHP
chown root:www-data /etc/zabbix/web/zabbix.conf.php
chmod 640 /etc/zabbix/web/zabbix.conf.php
unset db_password
timedatectl set-timezone Europe/Brussels
for confdir in /etc/php/*/apache2/conf.d; do
    [[ -d $confdir ]] && printf 'date.timezone = Europe/Brussels\n' > "$confdir/99-allsafe.ini"
done
apache2ctl configtest
systemctl enable --now zabbix-server zabbix-agent apache2
systemctl restart zabbix-server zabbix-agent apache2
for attempt in {1..30}; do
    if curl --fail --silent -H 'Content-Type: application/json-rpc' \
      --data '{"jsonrpc":"2.0","method":"apiinfo.version","params":{},"id":1}' \
      http://127.0.0.1/zabbix/api_jsonrpc.php | python3 -c 'import json,sys; assert str(json.load(sys.stdin).get("result", "")).startswith("7.0.")'; then
        break
    fi
    sleep 2
done
# De standaard leverancierlogin wordt direct vervangen door jouw eigen wachtwoord.
# Dit gebeurt via de lokale Zabbix API. Geen browserwizard of opgeslagen bronwachtwoord.
python3 "$script_dir/03-zabbix-inrichten.py" --eerste-start
systemctl is-active mysql zabbix-server zabbix-agent apache2
echo 'Installatie en lokaal API-beheer afgerond. Netwerk en echte SNMP-metingen volgen nog.'
