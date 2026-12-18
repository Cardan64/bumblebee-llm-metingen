#!/usr/bin/env python3
"""zwaar-testen.py — 07-12: zwaardere kwaliteitstest (21 taken), automatisch en objectief nagekeken.
Gebruik: python3 -I scripts/zwaar-testen.py <poort> <naam> <uitmap> [runs=3]
Elke taak `runs` keer (temp 0.6, seed 1..runs). Score = aantal goed van 21*runs.
Soorten: rekenen/logica (exact antwoord), code (draait tegen tests, met tijd- en geheugenlimiet),
RE (zelf gecompileerde x86-64, antwoord gecontroleerd door de C-code te draaien), instructies (JSON exact),
lange context (±14k tokens, 2-staps opzoeken), sorteren.
Let op: code van het model draait lokaal (python -I, lege tijdelijke map, leeg env, 10 s CPU, 512 MB) — geen netwerk-sandbox.
"""
import json, os, re, resource, subprocess, sys, tempfile, time, urllib.request

POORT, NAAM, UIT = sys.argv[1], sys.argv[2], sys.argv[3]
RUNS = int(sys.argv[4]) if len(sys.argv) > 4 else 3
URL = f"http://{os.environ.get('HOST', '127.0.0.1')}:{POORT}/v1/chat/completions"
SLOT = "\n\nDenk zorgvuldig na. Eindig je antwoord met precies één regel: ANTWOORD: <antwoord>"

RE1 = """unsigned f(unsigned x)  — x86-64, gcc -O2, Intel-syntax:
   4: test edi,edi
   6: je 48
   8: xor eax,eax
   a: mov r8d,0xcccccccd
  20: mov edx,edi
  22: lea ecx,[rax+rax*2]
  25: mov eax,edi
  27: imul rdx,r8
  2b: shr rdx,0x22
  2f: lea esi,[rdx+rdx*4]
  32: sub eax,esi
  34: add eax,ecx
  36: cmp edi,0x4
  39: mov edi,edx
  3b: ja 20
  3d: xor eax,0x2a
  40: ret
  48: mov eax,0x2a
  4d: ret"""
RE2 = """int g(const char *s)  — x86-64, gcc -O2, Intel-syntax:
   4: movsx edx,BYTE PTR [rdi]
   7: mov eax,0x7
   c: test dl,dl
   e: je 70
  40: mov ecx,eax
  42: add rdi,0x1
  46: shl ecx,0x5
  49: sub ecx,eax
  4b: add edx,ecx
  4d: mov eax,edx
  4f: movzx edx,dx
  52: and eax,0x1
  55: neg eax
  57: and eax,0x1234
  5c: xor eax,edx
  5e: movsx edx,BYTE PTR [rdi]
  61: test dl,dl
  63: jne 40
  65: ret
  70: ret"""

def lange_context():
    regels = []
    kleuren = ["rood", "blauw", "groen", "geel", "paars", "wit", "zwart", "grijs"]
    ruimtes = ["Alfa", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel"]
    for i in range(900):
        k, r = kleuren[i % 8], ruimtes[(i * 3) % 8]
        regels.append(f"Logregel {i:04d}: sensor {i % 37} in ruimte {r} meldt {k} status, temperatuur {15 + i % 11} graden.")
    regels.insert(213, "Notitie: kast K-17 staat sinds maandag in ruimte Golf.")
    regels.insert(640, "Notitie: de deurcode van ruimte Golf is 'oranje-zeven-42'; ruimte Delta heeft 'blauw-drie-19'.")
    regels.insert(700, "Notitie: kast K-71 staat in ruimte Delta.")
    return "\n".join(regels)

WOORDEN = ("zwaluw appel kaas boterham molen fiets dijk tulp klomp regen paraplu wolk haring stroopwafel "
           "gracht brug kanaal polder sluis zeilboot kerk toren markt bakker visser schaats ijs sneeuw wind zon").split()

TAKEN = [
    ("reken-deelbaar", "Hoeveel gehele getallen van 1 tot en met 10000 zijn deelbaar door 3 of door 5, maar NIET door 7?", "4001"),
    ("reken-macht", "Wat zijn de laatste drie cijfers van 7^2026?", "649"),
    ("logica-ridders", "Op een eiland zijn ridders (spreken altijd de waarheid) en leugenaars (liegen altijd). "
     "A zegt: 'B is een leugenaar.' B zegt: 'A en C zijn van hetzelfde type.' C zegt: 'Ik ben een ridder, of A is een leugenaar.' "
     "Wie zijn ridders? Antwoord met de letters van de ridders, gescheiden door komma's, of 'geen'.", "A"),
    ("reken-tegels", "Op hoeveel manieren kun je een bord van 2 bij 10 volledig bedekken met dominostenen van 1 bij 2?", "89"),
    ("kans-dobbel", "Je gooit twee eerlijke dobbelstenen. Wat is de kans dat de som een priemgetal is? Geef een vereenvoudigde breuk a/b.", "5/12"),
    ("datum", "Op welke weekdag valt 17 maart 2031? Antwoord in het Nederlands, één woord.", "maandag"),
    ("valkuil", "Een schrift en een pen kosten samen 3,30 euro. Het schrift kost 3 euro meer dan de pen. Hoeveel cent kost de pen?", "15"),
    ("letters", "Hoeveel keer komt de letter 'r' voor in het woord 'verrekijkerreparateur'?", "6"),
    ("reken-cijfers", "Bereken 347 * 829 - 12345. Geef alleen het getal.", "275318"),
    ("chinees-rest", "Wat is het kleinste getal groter dan 1 dat bij deling door 3 rest 2, door 5 rest 3 en door 7 rest 2 geeft?", "23"),
    ("re-f", f"Gegeven deze disassembly:\n{RE1}\n\nWat geeft f(2026) terug (als decimaal getal)?", "74"),
    ("re-g", f"Gegeven deze disassembly:\n{RE2}\n\nWat geeft g(\"bumblebee\") terug (als decimaal getal)? Let op: chars zijn signed, alle letters zijn ASCII.", "15502"),
    ("lange-context", "Hieronder staat een lang log.\n\n" + lange_context() +
     "\n\nVraag: wat is de deurcode van de ruimte waarin kast K-17 staat?", "oranje-zeven-42"),
    ("sorteren", "Sorteer deze woorden alfabetisch en geef ze terug als één regel, gescheiden door een spatie:\n" + " ".join(WOORDEN),
     " ".join(sorted(WOORDEN))),
]

JSON_MAIL = ("Haal de gegevens uit deze mail en geef ALLEEN een JSON-object terug (geen uitleg, geen codeblok) met precies de sleutels "
             "naam, datum (JJJJ-MM-DD), tijd (UU:MM), plaats, aantal_personen (getal).\n\nMail:\n"
             "Hoi! Leuk dat het doorgaat. Zoals besproken komen we zaterdag 12 december 2026 om half drie 's middags naar jullie toe "
             "in Utrecht. We zijn met z'n vieren, want mijn zus komt ook mee. Groetjes, Petra de Wit")
JSON_VERWACHT = {"naam": "Petra de Wit", "datum": "2026-12-12", "tijd": "14:30", "plaats": "Utrecht", "aantal_personen": 4}

CODE = [
    ("code-palindroom", "langste_palindroom(s: str) -> str: geef de langste aaneengesloten palindroom-substring (bij gelijke lengte de eerste).",
     "assert langste_palindroom('babad')=='bab'\nassert langste_palindroom('cbbd')=='bb'\nassert langste_palindroom('a')=='a'\n"
     "assert langste_palindroom('forgeeksskeegfor')=='geeksskeeg'\nassert langste_palindroom('')==''\n"
     "assert langste_palindroom('abacdfgdcaba')=='aba'"),
    ("code-romeins", "romeins_naar_int(s: str) -> int: zet een Romeins getal (I..MMMCMXCIX) om naar een int.",
     "assert romeins_naar_int('III')==3\nassert romeins_naar_int('LVIII')==58\nassert romeins_naar_int('MCMXCIV')==1994\n"
     "assert romeins_naar_int('MMMCMXCIX')==3999\nassert romeins_naar_int('XLIV')==44"),
    ("code-intervallen", "samenvoegen(iv: list[list[int]]) -> list[list[int]]: voeg overlappende of rakende intervallen [a,b] samen, gesorteerd terug.",
     "assert samenvoegen([[1,3],[2,6],[8,10],[15,18]])==[[1,6],[8,10],[15,18]]\nassert samenvoegen([[1,4],[4,5]])==[[1,5]]\n"
     "assert samenvoegen([])==[]\nassert samenvoegen([[5,7],[1,2],[2,4]])==[[1,4],[5,7]]\nassert samenvoegen([[1,10],[2,3]])==[[1,10]]"),
    ("code-lru", "class LRU met __init__(self, capaciteit: int), get(self, k) -> waarde of -1, put(self, k, v). Bij vol: verwijder minst recent gebruikte.",
     "c=LRU(2)\nc.put(1,1);c.put(2,2)\nassert c.get(1)==1\nc.put(3,3)\nassert c.get(2)==-1\nc.put(4,4)\n"
     "assert c.get(1)==-1\nassert c.get(3)==3\nassert c.get(4)==4\nc.put(3,30)\nassert c.get(3)==30"),
    ("code-duur", "duur_in_seconden(s: str) -> int: zet tekst als '1d2h30m', '45s', '2h', '1d1s' om naar seconden (d,h,m,s; elke eenheid hooguit één keer, volgorde d,h,m,s). Ongeldige invoer → ValueError.",
     "assert duur_in_seconden('1d2h30m')==95400\nassert duur_in_seconden('45s')==45\nassert duur_in_seconden('2h')==7200\n"
     "assert duur_in_seconden('1d1s')==86401\n"
     "for slecht in ['', 'abc', '5x', '1h1d', '1h2h']:\n    try:\n        duur_in_seconden(slecht)\n        raise AssertionError(slecht)\n    except ValueError:\n        pass"),
    ("code-bug", "Deze functie moet de index van x in de gesorteerde lijst a teruggeven, of -1. Hij heeft een bug; geef de gerepareerde versie.\n"
     "def zoek(a, x):\n    lo, hi = 0, len(a)\n    while lo < hi:\n        mid = (lo + hi) // 2\n        if a[mid] < x:\n            lo = mid\n"
     "        elif a[mid] > x:\n            hi = mid\n        else:\n            return mid\n    return -1",
     "assert zoek([1,3,5,7,9],7)==3\nassert zoek([1,3,5,7,9],1)==0\nassert zoek([1,3,5,7,9],9)==4\nassert zoek([1,3,5,7,9],4)==-1\n"
     "assert zoek([],1)==-1\nassert zoek([2],3)==-1"),
]


# 15-12 (zelf-tunen): optioneel systeemprompt, sampling en takenfilter via env; zonder env = gedrag als voorheen.
SYSTEEM = open(os.environ["SYSTEEM_BESTAND"]).read().strip() if os.environ.get("SYSTEEM_BESTAND") else ""
FILTER = set(filter(None, os.environ.get("TAKEN_NAMEN", "").split(",")))


def doen(naam):
    return not FILTER or naam in FILTER


def vraag(prompt, seed, max_tokens=8000):
    berichten = ([{"role": "system", "content": SYSTEEM}] if SYSTEEM else []) + [{"role": "user", "content": prompt}]
    body = {"messages": berichten, "temperature": float(os.environ.get("TEMP", 0.6)),
            "top_p": float(os.environ.get("TOP_P", 0.95)), "seed": seed, "max_tokens": max_tokens}
    if os.environ.get("MODEL"):
        body["model"] = os.environ["MODEL"]
    if os.environ.get("EFFORT"):  # Strata/Qwen4: low|high|xhigh per verzoek (10-12)
        body["reasoning_effort"] = os.environ["EFFORT"]
    t = time.time()
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.load(r)
    m = d["choices"][0]["message"]
    return (m.get("content") or ""), round(time.time() - t, 1), d.get("usage", {}).get("completion_tokens")


def antwoord(tekst):
    gevonden = re.findall(r"ANTWOORD:\s*(.+)", tekst)
    return gevonden[-1].strip().strip("*`'\" .") if gevonden else ""


def norm(s):
    return re.sub(r"\s+", " ", s.lower().replace(",", " ").replace("  ", " ")).strip()


def draai_code(code, tests):
    def limiet():
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.py")
        open(p, "w").write(code + "\n\n" + tests + "\nprint('OK')\n")
        try:
            r = subprocess.run([sys.executable, "-I", p], cwd=d, env={}, capture_output=True, text=True,
                               timeout=15, preexec_fn=limiet)
        except subprocess.TimeoutExpired:
            return False, "timeout"
        return r.stdout.strip().endswith("OK"), (r.stderr.strip().splitlines() or [""])[-1][:200]


def codeblok(tekst):
    blokken = re.findall(r"```(?:python)?\n(.*?)```", tekst, re.S)
    return blokken[-1] if blokken else tekst


resultaten = []
for run in range(1, RUNS + 1):
    for naam, prompt, verwacht in TAKEN:
        if not doen(naam):
            continue
        tekst, sec, ntok = vraag(prompt + SLOT, run)
        a = antwoord(tekst)
        if naam == "logica-ridders":
            goed = norm(a).replace(" ", "") == "a"
        elif naam == "sorteren":
            goed = norm(a) == norm(verwacht)
        elif naam == "datum":
            goed = norm(a) == "maandag"
        else:
            goed = norm(a) == norm(verwacht)
        resultaten.append({"taak": naam, "run": run, "goed": goed, "antwoord": a[:120], "verwacht": verwacht[:120],
                           "sec": sec, "tokens": ntok})
        print(f"{run} {naam:18s} {'GOED' if goed else 'FOUT'}  ({sec}s, {ntok} tok)  {a[:60]!r}", flush=True)
    if doen("json-mail"):
        tekst, sec, ntok = vraag(JSON_MAIL, run, 4000)
        try:
            goed = json.loads(codeblok(tekst).strip()) == JSON_VERWACHT
        except Exception:
            goed = False
        resultaten.append({"taak": "json-mail", "run": run, "goed": goed, "antwoord": tekst[-200:], "sec": sec, "tokens": ntok})
        print(f"{run} {'json-mail':18s} {'GOED' if goed else 'FOUT'}  ({sec}s, {ntok} tok)", flush=True)
    for naam, opdracht, tests in CODE:
        if not doen(naam):
            continue
        prompt = ("Schrijf in Python: " + opdracht + "\nGeef alleen de code in één ```python codeblok, zonder voorbeeldaanroepen of tests.")
        tekst, sec, ntok = vraag(prompt, run)
        goed, fout = draai_code(codeblok(tekst), tests)
        resultaten.append({"taak": naam, "run": run, "goed": goed, "fout": fout, "sec": sec, "tokens": ntok})
        print(f"{run} {naam:18s} {'GOED' if goed else 'FOUT'}  ({sec}s, {ntok} tok)  {'' if goed else fout[:80]}", flush=True)

totaal = sum(r["goed"] for r in resultaten)
print(f"{NAAM}: ZWAAR {totaal}/{len(resultaten)} goed | gem {sum(r['sec'] for r in resultaten)/len(resultaten):.1f}s per taak")
per = {}
for r in resultaten:
    per.setdefault(r["taak"], []).append(r["goed"])
print("   per taak: " + ", ".join(f"{k} {sum(v)}/{len(v)}" for k, v in per.items()))
json.dump(resultaten, open(os.path.join(UIT, f"{NAAM}-zwaar.json"), "w"), ensure_ascii=False, indent=1)
