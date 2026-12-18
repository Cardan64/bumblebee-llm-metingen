#!/usr/bin/env python3
"""prefill-meten.py — inleessnelheid (prefill) van een OpenAI-compatibele server, voor agent-werk (Hermes leest veel meer dan hij schrijft).
Gebruik: prefill-meten.py <poort> <naam>
Meet: ±10k tokens nieuw, dezelfde 10k nog eens (prefix-cache), ±20k tokens nieuw. max_tokens 1, dus tijd ≈ inlezen.
Alleen verzonnen tekst; geen privédata."""
import json, os, sys, time, urllib.request, random

POORT, NAAM = sys.argv[1], sys.argv[2]
URL = f"http://127.0.0.1:{POORT}/v1/chat/completions"
BLOK = ("De werkplaats in het dorp repareert fietsen, naaimachines en oude radio's. Elke ochtend noteert de eigenaar "
        "welke onderdelen binnenkwamen, wat er klaar is en welke klant gebeld moet worden. ")
CODE = "def stap_{i}(x):\n    return (x * {i} + 7) % 1013\n\n"


def tekst(doel_tokens, zaad):
    rnd = random.Random(zaad)
    delen, n = [f"Document {zaad}.\n"], 0
    while n < doel_tokens:
        i = rnd.randint(1, 99999)
        delen.append(BLOK if rnd.random() < 0.6 else CODE.format(i=i))
        n += 45
    return "".join(delen) + "\nVat in één woord samen."


def vraag(inhoud):
    body = {"model": os.environ.get("MODEL", "x"), "messages": [{"role": "user", "content": inhoud}],
            "max_tokens": 1, "temperature": 0, "enable_thinking": False, "reasoning_effort": "off",
            "chat_template_kwargs": {"enable_thinking": False}}  # 17-12: zelfde als snelheidsscript (llama.cpp gaf 500)
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.load(r)
    dt = time.time() - t
    return d.get("usage", {}).get("prompt_tokens", 0), dt


zaad = int(time.time())
uit = []
for label, n, z in (("10k nieuw", 10000, zaad), ("10k cache", 10000, zaad), ("20k nieuw", 20000, zaad + 1)):
    try:
        pt, dt = vraag(tekst(n, z))
        uit.append(f"{label} {pt} tok in {dt:.1f} s = {pt / dt:.0f} tok/s")
    except Exception as e:  # noqa: BLE001
        uit.append(f"{label} FOUT {e}")
print(f"{NAAM}: prefill " + " | ".join(uit))
