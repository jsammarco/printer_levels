from zeroconf import Zeroconf, ServiceBrowser
import time

PRINTER_TYPES = [
    "_ipp._tcp.local.",
    "_ipps._tcp.local.",
    "_printer._tcp.local.",
    "_pdl-datastream._tcp.local.",  # often port 9100
]

class Listener:
    def __init__(self):
        self.found = {}  # name -> (ip, port, type)

    def add_service(self, zc, service_type, name):
        info = zc.get_service_info(service_type, name)
        if not info or not info.addresses:
            return
        ip = ".".join(str(b) for b in info.addresses[0])
        self.found[name] = (ip, info.port, service_type)

def discover_printers_mdns(seconds=3.0):
    zc = Zeroconf()
    listener = Listener()
    browsers = [ServiceBrowser(zc, t, listener) for t in PRINTER_TYPES]
    time.sleep(seconds)
    zc.close()
    return listener.found

if __name__ == "__main__":
    found = discover_printers_mdns(4.0)
    if not found:
        print("No mDNS printers found.")
    else:
        for name, (ip, port, stype) in sorted(found.items(), key=lambda x: x[1][0]):
            print(f"{ip}:{port}  {stype}  {name}")
