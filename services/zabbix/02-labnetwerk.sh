#!/usr/bin/env bash
# Na installatie: VM uitzetten, enkele NIC van NAT naar de labbridge wijzigen.
# Daarna via de VM-CONSOLE, niet via SSH: sudo bash 02-labnetwerk.sh ens33
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Gebruik sudo.' >&2; exit 1; }
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]] || { echo 'Ubuntu 24.04 nodig.' >&2; exit 1; }
nic=${1:?Geef de echte interface uit ip -br link, bijvoorbeeld ens33}
[[ $nic =~ ^[a-zA-Z0-9_.-]+$ && $nic != lo && -e /sys/class/net/$nic ]] || { echo 'Ongeldige interface.' >&2; exit 1; }
mapfile -t nics < <(find /sys/class/net -mindepth 1 -maxdepth 1 -printf '%f\n' | sed '/^lo$/d')
[[ ${#nics[@]} -eq 1 ]] || { echo 'Gebruik precies een enkele VM-netwerkadapter.' >&2; exit 1; }
hostnamectl set-hostname zabbix-bru
install -d -m 755 /etc/cloud/cloud.cfg.d
# Een latere cloud-init-run mag het labadres niet terug naar DHCP zetten.
printf 'network: {config: disabled}\n' > /etc/cloud/cloud.cfg.d/99-allsafe-network.cfg
file=/etc/netplan/90-allsafe.yaml
backup=''
if [[ -e $file ]]; then
    backup="$file.before-$(date +%Y%m%d-%H%M%S)"
    cp --preserve=all -- "$file" "$backup"
fi
cat > "$file" <<YAML
network:
  version: 2
  renderer: networkd
  ethernets:
    $nic:
      dhcp4: false
      dhcp6: false
      addresses: [10.4.5.66/26]
      routes:
        - to: default
          via: 10.4.5.126
      nameservers:
        addresses: [10.4.5.65]
        search: [allsafe.test]
YAML
chmod 600 "$file"
if ! netplan generate; then
    if [[ -n $backup ]]; then cp --preserve=all -- "$backup" "$file"; else rm -- "$file"; fi
    echo 'Netplan ongeldig; eigen planbestand teruggezet.' >&2
    exit 1
fi
echo 'Controleer de wijziging in de console en bevestig binnen 60 seconden.'
echo 'Als je NIET bevestigt kan netplan de actieve configuratie terugdraaien.'
if ! netplan try --timeout 60; then
    if [[ -n $backup ]]; then cp --preserve=all -- "$backup" "$file"; else rm -- "$file"; fi
    echo 'Niet bevestigd; eigen planbestand teruggezet. Controleer de actieve configuratie met ip address.' >&2
    exit 1
fi
if ! ip -4 address show dev "$nic" | grep -q '10\.4\.5\.66/26'; then
    if [[ -n $backup ]]; then cp --preserve=all -- "$backup" "$file"; else rm -- "$file"; fi
    echo 'Labadres is niet actief; eigen planbestand teruggezet, netwerk niet gereed.' >&2
    exit 1
fi
ip -br address show dev "$nic"
ip route
echo 'Controleer bij bestaande netplanbestanden ook netplan get: oude statische adressen/routes kunnen samengevoegd worden.'
echo 'Dit script maakt geen NAT, forwarding of extra fysieke aansluiting.'
