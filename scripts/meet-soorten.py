#!/usr/bin/env python3
"""meet.py POORT NAAM UIT.json [HERHAAL]: schrijfsnelheid per soort tekst (nl/en/code/bewerk/denk), vaste seeds, standaardinstellingen van de server. Geen vragen uit het lijst-corpus."""
import json, sys, time, urllib.request, collections, os
P, naam, uit = sys.argv[1:4]; H = int(sys.argv[4]) if len(sys.argv) > 4 else 2
code = "".join(open(os.path.abspath(__file__)).readlines()[:40])
T = {"nl": ["Schrijf een uitleg van 300 woorden over hoe een fietsversnelling werkt.", "Schrijf een verhaal van 500 woorden over een schipper die in de mist verdwaalt. Gebruik dialoog.",
  "Schrijf een brief aan de gemeente over een gevaarlijke oversteekplaats bij de school.", "Leg uit wat inflatie is en wat een gezin daarvan merkt, in ongeveer 350 woorden.",
  "Geef een recept voor erwtensoep met uitleg waarom elke stap nodig is.", "Beschrijf hoe een dijk wordt gebouwd en onderhouden, in ongeveer 400 woorden.",
  "Schrijf een nieuwsbericht over een dorp dat zijn bibliotheek zelf openhoudt.", "Hoe plan je een treinreis naar Italië met twee kinderen? Geef praktische tips.", "Vat in eigen woorden samen waarom bijen belangrijk zijn voor de landbouw.",
  "Schrijf een klacht over een lekkend dakraam en daarna het antwoord van de aannemer.", "Leg het verschil uit tussen een hypotheek met vaste en met variabele rente.", "Beschrijf een wandeling door een herfstbos in de ochtend."],
 "en": ["Write about 350 words on how lighthouses worked before electricity.", "Write a short story of 400 words about a lost letter."],
 "code": ["Write a Python class for a bounded LRU cache with expiry and a few unit tests.", "Schrijf een bashscript dat oude logbestanden comprimeert en leg elke regel uit in het Nederlands."],
 "bewerk": ["Hernoem in deze code overal `naam` naar `label` en geef alleen het volledige bestand terug:\n\n```python\n" + code + "```"]}
r = collections.defaultdict(list); vol = []
def doe(p, seed, denk=False, mx=800):
    b = {"model": "x", "messages": [{"role": "user", "content": p}], "max_tokens": mx, "seed": seed}
    if not denk: b["reasoning_effort"] = "none"
    if os.environ.get("EXTRA"): b.update(json.loads(os.environ["EXTRA"]))
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{P}/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=600) as f: d = json.load(f)
    dt = time.time() - t; m = d.get("timings") or {}
    if m.get("predicted_ms"): dt = m["predicted_ms"] / 1000
    return d["usage"]["completion_tokens"], dt, d
doe("Zeg ok", 1, mx=300); doe(T["nl"][0], 1)
for h in range(H):
    for s, ps in T.items():
        for i, p in enumerate(ps):
            n, dt, d = doe(p, 100 * h + i + 7); r[s].append((n, dt)); vol.append({"soort": s, "i": i, "h": h, "n": n, "s": round(dt, 2), "tekst": d["choices"][0]["message"].get("content"), "usage": d.get("usage"), "timings": d.get("timings")})
    n, dt, d = doe("Wat is verstandiger voor een huis uit 1975: eerst isoleren of eerst een warmtepomp? Denk goed na.", h + 5, True, 1500); r["denk"].append((n, dt))
som = {s: round(sum(n for n, _ in v) / sum(t for _, t in v), 1) for s, v in r.items()}
json.dump({"naam": naam, "som": som, "alles": vol}, open(uit, "w"), ensure_ascii=False)
dn = sum((v.get("timings") or {}).get("draft_n") or 0 for v in vol if v["soort"] == "nl"); da = sum((v.get("timings") or {}).get("draft_n_accepted") or 0 for v in vol if v["soort"] == "nl"); nt = sum(v["n"] for v in vol if v["soort"] == "nl")
print(f"   {naam}: " + " | ".join(f"{k} {v}" for k, v in som.items()) + (f" || nl: geraden {dn}, goed {da} ({100*da/dn:.0f} %), {100*da/nt:.0f} % van de tekst" if dn else ""), flush=True)
