import bz2, json, os, re
import indiapins

# Builds maharashtra_places.json from the public India Post office list (package "indiapins").
data = os.path.join(os.path.dirname(indiapins.__file__), "pins.json.bz2")
rows = [json.loads(l) for l in bz2.open(data).read().decode("utf-8").splitlines() if l.strip()]
rank = {"HO": 1, "PO": 2, "SO": 2, "BO": 3}
best = {}
for r in rows:
    if str(r.get("State", "")).upper() != "MAHARASHTRA":
        continue
    la, lo = r.get("Latitude"), r.get("Longitude")
    if not isinstance(la, (int, float)) or not isinstance(lo, (int, float)):
        continue
    if not (15.6 <= la <= 22.1 and 72.6 <= lo <= 80.95):
        continue
    name = re.sub(r"\s*\(.*?\)", "", str(r["Name"]))
    name = re.sub(r"\s+(B\.?O|S\.?O|H\.?O|P\.?O|G\.?P\.?O)\.?$", "", name, flags=re.I).strip()
    if len(name) < 2 or re.search(r"\d", name):
        continue
    name = " ".join(w.capitalize() if w.isupper() and len(w) > 3 else w for w in name.split())
    dist = str(r.get("District", "")).title().strip()
    rk = rank.get(str(r.get("BranchType", "BO")).upper(), 3)
    key = (name.lower(), dist.lower())
    if key not in best or rk < best[key]["r"]:
        best[key] = {"name": name, "region": dist + ", Maharashtra", "lat": round(la, 4), "lon": round(lo, 4), "r": rk}

out = [p for p in best.values() if p["name"] not in ("Narhe", "Dhayari")]
out += [
    {"name": "Narhe", "name_mr": "नऱ्हे", "region": "Pune, Maharashtra", "region_mr": "पुणे, महाराष्ट्र", "lat": 18.455, "lon": 73.82, "r": 2},
    {"name": "Dhayari", "name_mr": "धायरी", "aliases": ["Dhayri"], "region": "Pune, Maharashtra", "region_mr": "पुणे, महाराष्ट्र", "lat": 18.4467, "lon": 73.811, "r": 2},
]
out.sort(key=lambda x: (x["r"], x["name"]))
with open("maharashtra_places.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("Done:", len(out), "places written to maharashtra_places.json")
