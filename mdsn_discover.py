from zeroconf import Zeroconf, ServiceBrowser
import time
import socket

PRINTER_TYPES = [
    "_ipp._tcp.local.",
    "_ipps._tcp.local.",
    "_printer._tcp.local.",
    "_pdl-datastream._tcp.local.",  # often port 9100
]

class Listener:
    def __init__(self):
        self.found = {}  # name -> (ip, port, type)

    def _record(self, zc, service_type, name):
        info = zc.get_service_info(service_type, name)
        if not info or not info.addresses:
            return

        # Prefer IPv4 if present; fallback to first address
        ip = None
        for addr in info.addresses:
            if len(addr) == 4:  # IPv4
                ip = socket.inet_ntoa(addr)
                break
        if ip is None:
            # If you ever see IPv6 addresses, you'd need inet_ntop(AF_INET6, addr)
            ip = socket.inet_ntoa(info.addresses[0])

        self.found[name] = (ip, info.port, service_type)

    def add_service(self, zc, service_type, name):
        self._record(zc, service_type, name)

    def update_service(self, zc, service_type, name):
        # Newer zeroconf calls this on updates; safe to treat like add_service
        self._record(zc, service_type, name)

    def remove_service(self, zc, service_type, name):
        # Optional but recommended; prevents stale entries
        self.found.pop(name, None)

def discover_printers_mdns(seconds=3.0):
    zc = Zeroconf()
    listener = Listener()
    browsers = [ServiceBrowser(zc, t, listener) for t in PRINTER_TYPES]
    try:
        time.sleep(seconds)
    finally:
        zc.close()
    return listener.found

if __name__ == "__main__":
    found = discover_printers_mdns(4.0)
    if not found:
        print("No mDNS printers found.")
    else:
        for name, (ip, port, stype) in sorted(found.items(), key=lambda x: x[1][0]):
            print(f"{ip}:{port}  {stype}  {name}")
