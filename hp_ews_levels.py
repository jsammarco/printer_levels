import requests
import re
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

IP = "192.168.50.222"
BASE_URLS = [
    f"http://{IP}",
    f"https://{IP}",
]

TIMEOUT = 5

def fetch(url):
    return requests.get(url, timeout=TIMEOUT, verify=False)

def try_common_endpoints():
    paths = [
        "/hp/device/DeviceStatus/Index",
        "/hp/device/this.LCDispatcher",
        "/DevMgmt/ConsumableConfigDyn.xml",
        "/DevMgmt/ProductStatusDyn.xml",
        "/hp/device/InternalPages/Index",
    ]

    for base in BASE_URLS:
        for p in paths:
            url = base + p
            try:
                r = fetch(url)
                if r.status_code == 200 and len(r.text) > 200:
                    yield url, r.text
            except Exception:
                pass

def extract_levels(text):
    results = []

    # Common HP patterns
    patterns = [
        r"(Black|Tri-Color|Cyan|Magenta|Yellow)[^%]{0,40}(\d{1,3})\s*%",
        r"(black|color)[^%]{0,40}(\d{1,3})\s*%",
    ]

    for pat in patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            name = m.group(1)
            pct = int(m.group(2))
            if 0 <= pct <= 100:
                results.append((name, pct))

    return results

def main():
    print(f"Querying HP EWS on {IP}...\n")
    for url, text in try_common_endpoints():
        levels = extract_levels(text)
        if levels:
            print(f"Source: {url}")
            for name, pct in levels:
                print(f"  - {name}: {pct}%")
            return

    print("Could not extract ink levels.")
    print("This printer may require authentication or uses a newer JS-only UI.")
    print("If the web UI shows levels, we can add a model-specific endpoint.")

if __name__ == "__main__":
    main()
