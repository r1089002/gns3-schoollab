"""Make a local PAN-OS import file with your own users and VPN key."""

import argparse
import getpass
import os
from pathlib import Path
from xml.etree import ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("fresh_export", type=Path, help="Export from the freshly initialized target VM")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    template = ET.parse(args.template).getroot()
    baseline = ET.parse(args.fresh_export).getroot()
    management = baseline.find("mgt-config")
    if management is None or management.find("./users/entry/phash") is None:
        parser.error("The target export must contain an initialized local administrator")
    if template.find("mgt-config") is not None or not baseline.get("version", "").startswith("11.2."):
        parser.error("Expected the clean template and a PAN-OS 11.2 export")
    if args.output.exists() or not args.output.name.endswith(".local.xml"):
        parser.error("Choose a new output file ending in .local.xml")

    keys = template.findall(".//pre-shared-key/key")
    if not keys or any(key.text != "__SCHOOLLAB_IKE_PSK__" for key in keys):
        parser.error("The template does not have the expected IKE key placeholder")
    secret = getpass.getpass("Nieuwe IKE-sleutel voor beide firewalls: ")
    if not 16 <= len(secret) <= 64 or not secret.isascii() or not secret.isprintable():
        parser.error("Enter a printable ASCII key of 16 to 64 characters")
    if secret != getpass.getpass("Herhaal de IKE-sleutel: "):
        parser.error("The confirmation differs")
    for key in keys:
        key.text = secret
    template.insert(0, management)
    ET.indent(template)
    fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as stream:
        ET.ElementTree(template).write(stream, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
