"""Apply a personal profile to the original menu in memory, without editing guest files."""
import argparse
import ast
import ipaddress
from pathlib import Path
import re
import sys
import types

ROOT=Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role",choices=["dhcp-dns","zabbix"])
    parser.add_argument("--interface",required=True)
    parser.add_argument("--ip",type=ipaddress.IPv4Interface,required=True)
    parser.add_argument("--gateway",type=ipaddress.IPv4Address,required=True)
    parser.add_argument("--domain",required=True)
    args,other=parser.parse_known_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,14}",args.interface):
        parser.error("Controleer de interfacenaam.")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,120}",args.domain):
        parser.error("Controleer de lokale DNS-zone.")
    if args.gateway not in args.ip.network:
        parser.error("Kies een gateway binnen het subnet.")
    directory=ROOT/args.role
    sys.path.insert(0,str(directory))
    address=str(args.ip.ip)
    replacements={
        "/usr/local/lib/zabbixbeheer/editor.nanorc":str(directory/"editor.nanorc"),
        "/usr/local/lib/labbeheer/editor.nanorc":str(directory/"editor.nanorc"),
        "ens3":args.interface, "allsafe.test":args.domain,
        "10.4.5.126":str(args.gateway),
        "10.4.5.66/26":str(args.ip), "10.4.5.65/26":str(args.ip),
        "10.4.5.66":address,"10.4.5.65":address,
        "ZABBIX-BRU":"Zabbix", "DHCP-DNS-UBUNTU":"DHCP en DNS",
        "Menu: /usr/local/sbin/beheer | opnieuw openen: ./beheer.sh in je home.":"Start via beheer.py met je eigen profiel.",
    }
    pattern=re.compile("|".join(map(re.escape,replacements)))
    def load(name):
        path=directory/(name+".py")
        source=ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(source):
            if isinstance(node,ast.Constant) and isinstance(node.value,str):
                node.value=pattern.sub(lambda match:replacements[match.group()],node.value)
        module=types.ModuleType(name)
        module.__file__=str(path)
        sys.modules[name]=module
        exec(compile(source,str(path),"exec"),module.__dict__)
        return module
    if args.role=="zabbix":
        load("terminal")
    return load("ui").main(other)


if __name__=="__main__":
    raise SystemExit(main())
