# safety.py - Browsbot security fix: only allow real public web addresses
#
# Blocks:
#   - anything that is not http:// or https://   (file://, ftp://, chrome://, data: ...)
#   - addresses on this computer                 (localhost, 127.0.0.1, ::1)
#   - addresses inside private networks          (192.168.x.x, 10.x.x.x, 172.16-31.x.x)
#   - cloud "metadata" and other special ranges  (169.254.x.x, 0.0.0.0, multicast ...)
# Every feature (scrape, browser, actions, map, crawl, search, batch) checks URLs here.

import ipaddress
import socket
from functools import lru_cache
from urllib.parse import urlparse

ALLOWED_SCHEMES = ("http", "https")
MAX_DOWNLOAD_BYTES = 10 * 1024 * 1024   # 10 MB per page
MAX_REDIRECTS = 5


class UnsafeURLError(ValueError):
    """Raised when a URL points somewhere Browsbot must not go."""


def _ip_is_public(ip_text):
    ip = ipaddress.ip_address(ip_text)
    if ip.version == 6 and ip.ipv4_mapped:   # ::ffff:127.0.0.1 style addresses
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


@lru_cache(maxsize=1024)
def _host_is_public(host):
    # Look up every address the name points to; ALL of them must be public
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        raise UnsafeURLError(f"Cannot find the website '{host}'")
    addresses = {info[4][0].split("%")[0] for info in infos}
    return bool(addresses) and all(_ip_is_public(a) for a in addresses)


def check_url(url):
    """Raise UnsafeURLError unless url is a public http(s) address."""
    try:
        parsed = urlparse(url)
    except ValueError:
        raise UnsafeURLError("This is not a valid web address")

    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeURLError(f"Only http:// and https:// addresses are allowed (got '{parsed.scheme or 'none'}')")

    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise UnsafeURLError("The address has no website name")

    if not _host_is_public(host):
        raise UnsafeURLError(f"'{host}' is a local or private network address, which Browsbot does not visit")


def is_safe_url(url):
    try:
        check_url(url)
        return True
    except UnsafeURLError:
        return False


def guard_page(page):
    """Make a Playwright page refuse every request (page, images, scripts, redirects)
    that goes to a non-public address."""
    def handle(route):
        url = route.request.url
        if url.startswith(("data:", "blob:")) or is_safe_url(url):
            route.continue_()
        else:
            route.abort()

    page.route("**/*", handle)
