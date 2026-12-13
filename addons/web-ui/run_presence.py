"""Run the Schoollab WebSocket sidecar on the GNS3 host's loopback interface."""

import argparse
from urllib.parse import urlsplit

from aiohttp import web

from presence_server import install


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, help="Exact HTTPS origin of the GNS3 Web UI")
    parser.add_argument("--gns3-port", type=int, default=3080)
    parser.add_argument("--port", type=int, default=3081)
    args = parser.parse_args()
    url = urlsplit(args.origin)
    if url.scheme != "https" or not url.hostname or url.username or url.path or url.query or url.fragment:
        parser.error("--origin must be an HTTPS origin without a trailing slash")
    if not 1024 <= args.port <= 65535 or not 1 <= args.gns3_port <= 65535:
        parser.error("Invalid port")
    app = web.Application(client_max_size=4096)
    install(app, origin=args.origin, api=f"http://127.0.0.1:{args.gns3_port}/v3")
    web.run_app(app, host="127.0.0.1", port=args.port, access_log=None)


if __name__ == "__main__":
    main()
