import argparse
import requests
import urllib3
import xml.etree.ElementTree as ET

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag

def find_text(node: ET.Element, wanted_local: str):
    for e in node.iter():
        if local(e.tag) == wanted_local and e.text:
            t = e.text.strip()
            if t:
                return t
    return None

LABEL_MAP = {
    "K": "Black",
    "CMY": "Tri-Color (combined)",
    "C": "Cyan",
    "M": "Magenta",
    "Y": "Yellow",
}

def fetch_xml(ip: str) -> str:
    for url in (
        f"http://{ip}/DevMgmt/ConsumableConfigDyn.xml",
        f"https://{ip}/DevMgmt/ConsumableConfigDyn.xml",
    ):
        try:
            r = requests.get(url, timeout=5, verify=False)
            if r.status_code == 200 and r.text and "<" in r.text:
                return r.text
        except Exception:
            pass
    raise RuntimeError("Failed to fetch /DevMgmt/ConsumableConfigDyn.xml")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", required=True)
    args = ap.parse_args()

    root = ET.fromstring(fetch_xml(args.ip))

    # Gather % remaining keyed by label code (K, CMY, or C/M/Y etc.)
    levels = {}
    for node in root.iter():
        code = find_text(node, "ConsumableLabelCode")
        pct = find_text(node, "ConsumablePercentageLevelRemaining")
        if not code or not pct or not pct.isdigit():
            continue
        p = int(pct)
        if 0 <= p <= 100 and code not in levels:
            levels[code] = p

    if not levels:
        print("No consumable percentage levels found.")
        return

    # Print known items sorted low->high
    print(f"HP EWS levels from {args.ip} (/DevMgmt/ConsumableConfigDyn.xml):\n")
    for code, pct in sorted(levels.items(), key=lambda kv: kv[1]):
        label = LABEL_MAP.get(code, f"Cartridge {code}")
        flag = "  LOW" if pct <= 15 else ""
        print(f"  - {label}: {pct}%{flag}")

    # If printer only reports CMY, explain why no per-color exists
    if "CMY" in levels and not any(k in levels for k in ("C", "M", "Y")):
        print("\nNote: This printer reports a single Tri-Color (CMY) cartridge level.")
        print("      Individual Cyan/Magenta/Yellow levels are not available from this model/feed.")

if __name__ == "__main__":
    main()
