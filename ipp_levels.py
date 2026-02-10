import argparse
import ssl
from pyipp import IPPClient

# IPP supply attributes commonly used (esp. via CUPS/driverless stacks)
REQUESTED = [
    "printer-name",
    "printer-info",
    "printer-state",
    "printer-state-message",
    "marker-names",
    "marker-levels",
    "marker-high-levels",
    "marker-low-levels",
    "marker-colors",
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True, help="Printer IP or hostname, e.g. 192.168.50.222")
    ap.add_argument("--https", action="store_true", help="Use IPPS (https) instead of IPP (http)")
    ap.add_argument("--port", type=int, default=None, help="Override port (default 631)")
    ap.add_argument("--path", default="/ipp/print", help="IPP resource path (common: /ipp/print or /ipp/printer)")
    args = ap.parse_args()

    scheme = "https" if args.https else "http"
    port = args.port or 631
    url = f"{scheme}://{args.host}:{port}{args.path}"

    # For IPPS printers with self-signed certs, you may need to disable verification:
    # (If you don't want that, delete the ssl_context lines.)
    ssl_context = ssl._create_unverified_context() if args.https else None

    client = IPPClient(url, ssl_context=ssl_context)

    attrs = client.get_printer_attributes(requested_attributes=REQUESTED)

    print(f"IPP URL: {url}")
    for k in ["printer-name", "printer-info", "printer-state", "printer-state-message"]:
        if k in attrs:
            print(f"{k}: {attrs[k]}")

    names = attrs.get("marker-names")
    levels = attrs.get("marker-levels")
    highs = attrs.get("marker-high-levels")

    if not names or not levels:
        print("\nNo marker-names/marker-levels returned by IPP.")
        print("Try a different --path: /ipp/printer or /ipp/print, or try --https.")
        return

    print("\nSupplies:")
    for i, name in enumerate(names):
        lvl = levels[i] if i < len(levels) else None
        hi = highs[i] if highs and i < len(highs) else None
        if hi and isinstance(lvl, int):
            pct = max(0, min(100, int((lvl / hi) * 100)))
            print(f"  - {name}: {pct}% ({lvl}/{hi})")
        else:
            print(f"  - {name}: {lvl}")

if __name__ == "__main__":
    main()
