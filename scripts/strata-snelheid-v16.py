#!/usr/bin/env python3
"""strata-snelheid-v16.py — 09-12: snelheid van één draaiende Strata-server (OpenAI-API), denken uit.
Gebruik: strata-snelheid-v16.py <poort> <naam> <uitmap>
  kort  : ±300 tokens antwoord, 3x (mediaan)
  lang  : ±1200 tokens, 1x
  code  : bestaande code terugschrijven met kleine wijziging (speculatief decoderen scoort hier hoog), 2x
  twee  : twee verzoeken tegelijk (elk ±600 tokens): tok/s per verzoek en samen (som tokens / wandtijd)
tok/s = completion_tokens / wandtijd (incl. inlezen prompt; prompts zijn kort, code ±1500 tokens).
Alleen verzonnen testdata. Schrijft <uitmap>/<naam>.snelheid.json en print een samenvatting.
"""
import json, statistics, sys, threading, time, urllib.request

POORT, NAAM, UIT = sys.argv[1], sys.argv[2], sys.argv[3]
URL = f"http://127.0.0.1:{POORT}/v1/chat/completions"
GEEN_DENKEN = {"enable_thinking": False, "reasoning_effort": "off",
               "chat_template_kwargs": {"enable_thinking": False}}


def vraag(tekst, max_tokens, temp=0.7):
    body = {"model": "x", "temperature": temp, "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": tekst}], **GEEN_DENKEN}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.load(r)
    dt = time.time() - t
    n = d.get("usage", {}).get("completion_tokens", 0)
    return {"tokens": n, "sec": round(dt, 2), "tps": round(n / dt, 1) if dt else 0}


KORT = "Schrijf een uitleg van ongeveer 250 woorden over hoe een warmtepomp werkt, voor een leek."
LANG = ("Schrijf een verhaal van ongeveer 1000 woorden over een vuurtorenwachter die een "
        "mysterieus signaal opvangt. Gebruik dialoog en een duidelijke afloop.")
CODE_BRON = "\n".join(
    f"def functie_{i}(waarde, factor={i}):\n    \"\"\"Hulpfunctie {i}.\"\"\"\n"
    f"    resultaat = waarde * factor + {i}\n    if resultaat > 100:\n        resultaat -= {i}\n"
    f"    return resultaat\n" for i in range(1, 31))
CODE = ("Hieronder staat Python-code. Hernoem overal de variabele `resultaat` naar `uitkomst` en geef "
        "het VOLLEDIGE bestand terug, zonder uitleg, in één codeblok.\n\n```python\n" + CODE_BRON + "\n```")
TWEE = ["Schrijf ongeveer 450 woorden over de geschiedenis van de fiets.",
        "Schrijf ongeveer 450 woorden over hoe bijen honing maken."]

uit = {"naam": NAAM}
vraag("Zeg alleen: ok", 8)  # opwarmen
uit["kort"] = [vraag(KORT, 400) for _ in range(3)]
uit["lang"] = [vraag(LANG, 1500)]
uit["code"] = [vraag(CODE, 2500, temp=0.2) for _ in range(2)]

res = [None, None]
def los(i):
    res[i] = vraag(TWEE[i], 700)
t0 = time.time()
th = [threading.Thread(target=los, args=(i,)) for i in range(2)]
[x.start() for x in th]; [x.join() for x in th]
wand = time.time() - t0
som = sum(r["tokens"] for r in res)
uit["twee"] = {"per_verzoek": res, "wand_sec": round(wand, 2), "samen_tps": round(som / wand, 1)}

med = lambda k: statistics.median(r["tps"] for r in uit[k])
uit["samenvatting"] = {"kort": med("kort"), "lang": med("lang"), "code": med("code"),
                       "twee_samen": uit["twee"]["samen_tps"]}
json.dump(uit, open(f"{UIT}/{NAAM}.snelheid.json", "w"), indent=1)
s = uit["samenvatting"]
print(f"   {NAAM}: kort {s['kort']} | lang {s['lang']} | code {s['code']} | 2-tegelijk samen {s['twee_samen']} tok/s"
      f" (per verzoek {res[0]['tps']} + {res[1]['tps']})", flush=True)
