#!/usr/bin/env python3
"""lange-prompt.py (18-12, v38) — lange-contexttest. Gebruik: lange-prompt.py <poort> <naam> <doel-tokens>
1) korte generatie (300 tokens, thinking uit): tok/s.
2) één prompt van ±doel-tokens met een geheim woord helemaal aan het begin en een rekenfeit in het midden;
   vraag beide terug. Meet inleestijd, tok/s en of het antwoord klopt. Alleen verzonnen tekst."""
import json, sys, time, urllib.request, random
POORT, NAAM, DOEL = sys.argv[1], sys.argv[2], int(sys.argv[3])
URL = f"http://127.0.0.1:{POORT}/v1/chat/completions"
BLOK = ("De werkplaats in het dorp repareert fietsen, naaimachines en oude radio's. Elke ochtend noteert de eigenaar "
        "welke onderdelen binnenkwamen, wat er klaar is en welke klant gebeld moet worden. ")
CODE = "def stap_{i}(x):\n    return (x * {i} + 7) % 1013\n\n"
def vraag(msgs, mx):
    body = {"model": "x", "messages": msgs, "max_tokens": mx, "temperature": 0, "reasoning_effort": "off",
            "enable_thinking": False, "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=1200) as r: d = json.load(r)
    return d, time.time() - t
d, dt = vraag([{"role": "user", "content": "Schrijf een verhaal van 300 woorden over een fietsenmaker."}], 300)
ct = d.get("usage", {}).get("completion_tokens", 0)
print(f"{NAAM}: kort {ct} tok in {dt:.1f} s = {ct/dt:.0f} tok/s (incl. inlezen)")
rnd = random.Random(DOEL); delen, k = ["Onthoud: het geheime woord is KAMEELHAAR.\n"], 0
while k < DOEL:
    if abs(k - DOEL // 2) < 45: delen.append("Feit: de kast in de werkplaats heeft precies 417 laden.\n")
    delen.append(BLOK if rnd.random() < 0.6 else CODE.format(i=rnd.randint(1, 99999))); k += 45
msgs = [{"role": "user", "content": "".join(delen) + "\nVragen: wat is het geheime woord, en hoeveel laden heeft de kast? Antwoord in één regel."}]
try:
    d, dt = vraag(msgs, 40)
    pt = d.get("usage", {}).get("prompt_tokens", 0); a = d["choices"][0]["message"].get("content", "").strip().replace("\n", " ")
    ok = ("KAMEELHAAR" in a.upper()) + ("417" in a)
    print(f"{NAAM}: lang {pt} tok in {dt:.1f} s = {pt/dt:.0f} tok/s | goed {ok}/2 | antwoord: {a[:90]}")
except Exception as e:
    print(f"{NAAM}: lang MISLUKT ({str(e)[:160]})")
