from pysnmp.hlapi import (
    SnmpEngine, CommunityData, UdpTransportTarget, ContextData,
    ObjectType, ObjectIdentity, nextCmd
)

IP = "192.168.50.222"
COMMUNITY = "public"
TIMEOUT = 1.0
RETRIES = 0

OIDS = {
    "desc":  "1.3.6.1.2.1.43.11.1.1.6.1",
    "level": "1.3.6.1.2.1.43.11.1.1.9.1",
    "max":   "1.3.6.1.2.1.43.11.1.1.8.1",
    "type":  "1.3.6.1.2.1.43.11.1.1.5.1",
    "class": "1.3.6.1.2.1.43.11.1.1.4.1",
}

def walk(label, base_oid):
    print(f"\n--- {label} ({base_oid}) ---")
    for (errInd, errStat, errIdx, varBinds) in nextCmd(
        SnmpEngine(),
        CommunityData(COMMUNITY, mpModel=1),
        UdpTransportTarget((IP, 161), timeout=TIMEOUT, retries=RETRIES),
        ContextData(),
        ObjectType(ObjectIdentity(base_oid)),
        lexicographicMode=False,
    ):
        if errInd:
            print("ERROR:", errInd)
            return
        if errStat:
            print("ERROR:", errStat.prettyPrint())
            return
        for oid, val in varBinds:
            print(f"{oid} = {val}")

if __name__ == "__main__":
    for k, oid in OIDS.items():
        walk(k, oid)
