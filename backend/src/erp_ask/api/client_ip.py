"""The rate-limit key for a visitor.

`request.client` is the real visitor only when uvicorn trusts the reverse proxy: set
FORWARDED_ALLOW_IPS to the proxy's address or network (never `*`: visitors could then fake it).
"""

from ipaddress import IPv6Address, ip_address, ip_network

from fastapi import Request


def client_key(request: Request) -> str:
    host = request.client.host if request.client else "unknown"
    try:
        address = ip_address(host)
    except ValueError:
        return host
    if isinstance(address, IPv6Address):
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        # One home or server gets a whole /64, so count that as one visitor.
        return str(ip_network(f"{address}/64", strict=False))
    return str(address)
