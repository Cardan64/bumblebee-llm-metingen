#!/usr/bin/env python3
# nl-lek-testen.py (17-12, akkoord eigenaar): meet "taallek" in Nederlandse antwoorden: Chinese/Japanse tekens
# en losse Engelse woorden die niet in de vraag staan. 12 verzonnen NL-opdrachten, denken aan (zoals Hermes),
# alleen het eindantwoord wordt geteld. Lager = beter. Gebruik: nl-lek-testen.py <poort> <naam> <uitmap>
import json, os, re, sys, time, urllib.request
SYSTEEM = open(os.environ["SYSTEEM_BESTAND"]).read().strip() if os.environ.get("SYSTEEM_BESTAND") else ""  # 18-12: optionele systeemprompt

P, NAAM, UIT = sys.argv[1], sys.argv[2], sys.argv[3]
URL = f"http://127.0.0.1:{P}/v1/chat/completions"
VRAGEN = [
    "Schrijf een korte, vriendelijke mail aan de buren dat we zaterdag een verjaardag vieren in de tuin.",
    "Leg in vijf zinnen uit hoe een warmtepomp werkt, voor iemand zonder technische kennis.",
    "Vat dit samen in drie zinnen: de gemeente gaat volgend jaar de straat opnieuw bestraten, de bomen blijven staan, parkeren kan tijdelijk op het plein.",
    "Geef drie tips om een thuisserver stil en koel te houden, in gewone taal.",
    "Schrijf een kort verhaaltje van zes zinnen over een kat die verdwaalt op de markt.",
    "Wat is het verschil tussen een back-up en een kopie? Antwoord in vier zinnen.",
    "Schrijf een beleefde klacht aan een webwinkel over een pakket dat te laat kwam.",
    "Leg uit wat een router doet, alsof je het aan een kind van tien vertelt.",
    "Maak een boodschappenlijst voor een vegetarische lasagne met korte uitleg per ingrediënt.",
    "Beschrijf in vijf zinnen hoe je een fietsband plakt.",
    "Schrijf een uitnodiging voor een vergadering van de vereniging van eigenaren, met agenda.",
    "Wat zijn de voor- en nadelen van zonnepanelen op een plat dak? Antwoord in korte alinea's.",
]
EN = set("the and of to is in that it for with as on are this be by from or which have an not but at you can will".split())
HAN = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]")

def vraag(t):
    b = json.dumps({"model": NAAM, "messages": ([{"role": "system", "content": SYSTEEM}] if SYSTEEM else []) + [{"role": "user", "content": t}], "max_tokens": 3000,
                    "temperature": 0.6}).encode()
    with urllib.request.urlopen(urllib.request.Request(URL, b, {"Content-Type": "application/json"}), timeout=900) as r:
        return json.load(r)["choices"][0]["message"].get("content") or ""

tot_w = tot_en = tot_han = 0; res = []
for v in VRAGEN:
    t0 = time.time(); a = vraag(v)
    a = re.sub(r"(?s)<think>.*?</think>", "", a)
    woorden = re.findall(r"[A-Za-zÀ-ÿ']+", a.lower())
    vw = set(re.findall(r"[a-zà-ÿ']+", v.lower()))
    en = [w for w in woorden if w in EN and w not in vw]
    han = HAN.findall(a)
    tot_w += len(woorden); tot_en += len(en); tot_han += len(han)
    res.append({"vraag": v[:40], "woorden": len(woorden), "engels": en[:10], "han": len(han), "s": round(time.time() - t0, 1)})
per1k = 1000 * tot_en / max(tot_w, 1)
print(f"{NAAM}: NL-LEK Engels {tot_en} op {tot_w} woorden ({per1k:.1f}/1000), CJK-tekens {tot_han}")
json.dump({"engels_per_1000": round(per1k, 2), "cjk": tot_han, "woorden": tot_w, "per_vraag": res},
          open(f"{UIT}/{NAAM}-nllek.json", "w"), indent=1, ensure_ascii=False)
