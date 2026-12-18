#!/usr/bin/env python3
"""prefill-agent.py (18-12, v36) — inleessnelheid zoals een agent werkt. Gebruik: prefill-agent.py <poort> <naam> <uit.json>
A) nieuwe prompts 5k/10k/20k/40k tokens (elk 2x, verschillende inhoud): tok/s inlezen.
B) gesprek: start 8k, dan 8 beurten die elk ±2k nieuwe tokens toevoegen aan hetzelfde gesprek (prefix-cache):
   tijd tot eerste token per beurt + totaal. max_tokens 1, thinking uit. Alleen verzonnen tekst."""
import json, sys, time, urllib.request, random
POORT, NAAM, UIT = sys.argv[1], sys.argv[2], sys.argv[3]
URL = f"http://127.0.0.1:{POORT}/v1/chat/completions"
BLOK = ("De werkplaats in het dorp repareert fietsen, naaimachines en oude radio's. Elke ochtend noteert de eigenaar "
        "welke onderdelen binnenkwamen, wat er klaar is en welke klant gebeld moet worden. ")
CODE = "def stap_{i}(x):\n    return (x * {i} + 7) % 1013\n\n"
def tekst(n, zaad):
    rnd = random.Random(zaad); d, k = [f"Document {zaad}.\n"], 0
    while k < n:
        d.append(BLOK if rnd.random() < 0.6 else CODE.format(i=rnd.randint(1, 99999))); k += 45
    return "".join(d)
def vraag(msgs):
    body = {"model": "x", "messages": msgs, "max_tokens": 1, "temperature": 0, "reasoning_effort": "off",
            "enable_thinking": False, "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=900) as r: d = json.load(r)
    return d.get("usage", {}).get("prompt_tokens", 0), time.time() - t
zaad = int(time.time()); res = {"naam": NAAM, "nieuw": {}, "gesprek": []}
for n in (5000, 10000, 20000, 40000):
    res["nieuw"][n] = []
    for r in range(2):
        pt, dt = vraag([{"role": "system", "content": "Je bent een assistent."}, {"role": "user", "content": tekst(n, zaad + n + r) + "\nVat in één woord samen."}])
        res["nieuw"][n].append(round(pt / dt))
msgs = [{"role": "system", "content": "Je bent een agent. Werkmap-notities volgen.\n" + tekst(8000, zaad + 7)}]
for b in range(9):
    msgs.append({"role": "user", "content": (tekst(2000, zaad + 100 + b) if b else "Begin.") + f"\nStap {b}: antwoord kort."})
    pt, dt = vraag(msgs); res["gesprek"].append({"beurt": b, "ctx": pt, "s": round(dt, 2)})
    msgs.append({"role": "assistant", "content": "ok"})
json.dump(res, open(UIT, "w"), indent=1)
nw = " | ".join(f"{n//1000}k {sum(v)//len(v)}" for n, v in res["nieuw"].items())
g = res["gesprek"]; tot = sum(x["s"] for x in g[1:])
print(f"{NAAM}: nieuw tok/s {nw} || gesprek start {g[0]['s']} s ({g[0]['ctx']} tok), 8 beurten +2k samen {tot:.1f} s, gem {tot/8:.2f} s, eind-ctx {g[-1]['ctx']}")
