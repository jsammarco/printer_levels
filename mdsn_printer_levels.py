from zeroconf import Zeroconf, ServiceBrowser
import time
import socket
import binascii

from pysnmp.hlapi import (
    SnmpEngine, CommunityData, UdpTransportTarget, ContextData,
    ObjectType, ObjectIdentity, nextCmd
)

PRINTER_TYPES = [
    "_ipp._tcp.local.",
    "_ipps._tcp.local.",
    "_printer._tcp.local.",
    "_pdl-datastream._tcp.local.",
]

# Printer-MIB OIDs:
# prtMarkerSuppliesDescription 1.3.6.1.2.1.43.11.1.1.6.1
# prtMarkerSuppliesLevel       1.3.6.1.2.1.43.11.1.1.9.1
# prtMarkerSuppliesMaxCapacity 1.3.6.1.2.1.43.11.1.1.8.1
OID_DESC = "1.3.6.1.2.1.43.11.1.1.6.1"
OID_LEVEL = "1.3.6.1.2.1.43.11.1.1.9.1"
OID_MAX = "1.3.6.1.2.1.43.11.1.1.8.1"

def normalize_snmp_text(v) -> str:
    """
    Convert pysnmp values into a readable string.
    Some printers return descriptions as an OCTET STRING that pysnmp prints as hex (0x...).
    """
    s = v.prettyPrint()

    # pysnmp prints some OCTET STRINGs as hex, e.g. 0x426c61636b...
    if s.startswith("0x"):
        try:
            raw = binascii.unhexlify(s[2:])
            raw = raw.rstrip(b"\x00")  # many printers null-terminate
            # Try UTF-8 first; fall back to latin-1 if needed
            return raw.decode("utf-8", errors="strict")
        except Exception:
            try:
                return raw.decode("latin-1", errors="replace")
            except Exception:
                return s  # last resort: keep hex

    return s

class Listener:
    def __init__(self):
        self.found = {}  # name -> (ip, port, type)

    def _record(self, zc, service_type, name):
        info = zc.get_service_info(service_type, name)
        if not info or not info.addresses:
            return

        ip = None
        for addr in info.addresses:
            if len(addr) == 4:
                ip = socket.inet_ntoa(addr)
                break
        if ip is None:
            return  # ignoring IPv6 for now

        self.found[name] = (ip, info.port, service_type)

    def add_service(self, zc, service_type, name):
        self._record(zc, service_type, name)

    def update_service(self, zc, service_type, name):
        self._record(zc, service_type, name)

    def remove_service(self, zc, service_type, name):
        self.found.pop(name, None)


def discover_printers_mdns(seconds=4.0):
    zc = Zeroconf()
    listener = Listener()
    _browsers = [ServiceBrowser(zc, t, listener) for t in PRINTER_TYPES]
    try:
        time.sleep(seconds)
    finally:
        zc.close()
    return listener.found


def unique_printer_ips(found):
    """
    Collapse multiple service records down to unique IPs.
    Keep a "best name" per IP (prefer ipp/ipps names when available).
    """
    pref = {"_ipps._tcp.local.": 0, "_ipp._tcp.local.": 1, "_printer._tcp.local.": 2, "_pdl-datastream._tcp.local.": 3}
    by_ip = {}  # ip -> (rank, name)
    for name, (ip, port, stype) in found.items():
        rank = pref.get(stype, 99)
        if ip not in by_ip or rank < by_ip[ip][0]:
            by_ip[ip] = (rank, name)
    return {ip: name for ip, (_, name) in by_ip.items()}


def snmp_walk(ip, oid, community="public", timeout=1.5, retries=1):
    """
    Returns list of (oid_str, value) for all rows under oid.
    """
    results = []
    for (errInd, errStat, errIdx, varBinds) in nextCmd(
        SnmpEngine(),
        CommunityData(community, mpModel=1),  # v2c
        UdpTransportTarget((ip, 161), timeout=timeout, retries=retries),
        ContextData(),
        ObjectType(ObjectIdentity(oid)),
        lexicographicMode=False,
    ):
        if errInd:
            raise RuntimeError(str(errInd))
        if errStat:
            raise RuntimeError(f"{errStat.prettyPrint()} at {errIdx}")
        for vb in varBinds:
            results.append((str(vb[0]), vb[1]))
    return results


def get_printer_supplies(ip, community="public"):
    """
    Returns a list of supplies dicts:
    [{index, description, level, max}]
    """
    desc_rows = snmp_walk(ip, OID_DESC, community=community)
    level_rows = snmp_walk(ip, OID_LEVEL, community=community)
    max_rows = snmp_walk(ip, OID_MAX, community=community)

    def idx_from_oid(oid_str):
        # last sub-identifier is the table index
        return int(oid_str.split(".")[-1])

    desc = {idx_from_oid(o): normalize_snmp_text(v) for o, v in desc_rows}
    level = {idx_from_oid(o): int(v) for o, v in level_rows}
    maxcap = {idx_from_oid(o): int(v) for o, v in max_rows}

    supplies = []
    for i in sorted(set(desc) | set(level) | set(maxcap)):
        supplies.append({
            "index": i,
            "description": desc.get(i, f"Supply {i}"),
            "level": level.get(i, None),
            "max": maxcap.get(i, None),
        })
    return supplies


def format_supply(s):
    lvl = s["level"]
    mx = s["max"]

    # Special SNMP conventions: -2 often means "unknown"; -3 can mean "some other status" (varies by device)
    if lvl is None:
        return f"- {s['description']}: (no level)"
    if lvl < 0:
        return f"- {s['description']}: (level={lvl} meaning unknown/unsupported)"
    if mx is None or mx <= 0:
        return f"- {s['description']}: {lvl}"
    pct = (lvl / mx) * 100.0
    return f"- {s['description']}: {lvl}/{mx} ({pct:.0f}%)"


if __name__ == "__main__":
    found = discover_printers_mdns(4.0)
    ip_to_name = unique_printer_ips(found)

    if not ip_to_name:
        print("No mDNS printers found.")
        raise SystemExit(0)

    # Change this if your environment uses a different community string
    COMMUNITY = "public"

    for ip in sorted(ip_to_name.keys(), key=lambda s: tuple(int(x) for x in s.split("."))):
        print(f"\n=== {ip} ===")
        print(f"mDNS name: {ip_to_name[ip]}")
        try:
            supplies = get_printer_supplies(ip, community=COMMUNITY)
            if not supplies:
                print("No supplies reported via SNMP.")
            else:
                for s in supplies:
                    print(format_supply(s))
        except Exception as e:
            print(f"SNMP failed: {e}")
            print("Common causes: SNMP disabled on printer, blocked by firewall, or different community string.")
