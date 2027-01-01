#!/usr/bin/env python3
"""nl-teksten.py POORT NAAM UITMAP [RONDES] — 01-01-2027: Nederlandse antwoorden van nl-lek-testen.py opnieuw, met bewaarde teksten en een telling zonder woorden
die ook Nederlands zijn (is, in, of, as, at, on, have, be: die telde nl-lek-testen.py als Engels). Zelfde 12 opdrachten, T 0,6, vaste seeds."""
import json, os, re, sys, time, urllib.request
P, NAAM, UIT = sys.argv[1:4]; N = int(sys.argv[4]) if len(sys.argv) > 4 else 2
bron = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nl-lek-testen.py"), encoding="utf-8").read()
VRAGEN = re.findall(r'^    "(.+)",$', bron[bron.index("VRAGEN = ["):bron.index("EN = set(")], re.M)
assert len(VRAGEN) == 12
EN = set("the and to that it for with are this by from or which an not but you can will they their there what when where how many people your we our been was were would should could than then these those also only because about into more most some other after before very just".split()) - {"was", "we", "been", "not"}
HAN = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]")
res = []; w = e = h = 0
for r in range(N):
    for i, v in enumerate(VRAGEN):
        b = json.dumps({"model": NAAM, "messages": [{"role": "user", "content": v}], "max_tokens": 4000, "temperature": 0.6, "seed": 100 * r + i + 1}).encode()
        t = time.time()
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{P}/v1/chat/completions", b, {"Content-Type": "application/json"}), timeout=900) as f: c = json.load(f)["choices"][0]
        a = re.sub(r"(?s)<think>.*?</think>", "", c["message"].get("content") or "")
        ws = re.findall(r"[a-zà-ÿ']+", a.lower()); vw = set(re.findall(r"[a-zà-ÿ']+", v.lower()))
        en = [x for x in ws if x in EN and x not in vw]; han = HAN.findall(a)
        w += len(ws); e += len(en); h += len(han)
        res.append({"ronde": r + 1, "vraag": v, "antwoord": a, "einde": c.get("finish_reason"), "woorden": len(ws), "engels": en, "cjk": han, "s": round(time.time() - t, 1)})
        json.dump(res, open(f"{UIT}/{NAAM}-teksten.json", "w"), indent=1, ensure_ascii=False)
print(f"{NAAM}: NL-TEKSTEN echt Engels {e} op {w} woorden ({1000 * e / max(w, 1):.1f}/1000), CJK {h}, leeg {sum(not x['woorden'] for x in res)}, afgekapt {sum(x['einde'] == 'length' for x in res)}")
