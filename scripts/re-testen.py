#!/usr/bin/env python3
"""re-testen.py — 24-12: reverse-engineering-test (10 zelfgeschreven functies), automatisch nagekeken.
Gebruik: python3 -I scripts/re-testen.py <poort> <naam> <uitmap> [runs=3]   (alleen controleren: <poort> = droog)
Elke functie wordt hier met gcc gecompileerd; het model krijgt alleen de disassembly en moet de returnwaarde geven.
Het juiste antwoord komt uit het draaien van dezelfde binaire code. Alles onschuldig en zelf verzonnen.
"""
import json, os, re, subprocess, sys, tempfile, time, urllib.request

POORT, NAAM, UIT = sys.argv[1], sys.argv[2], sys.argv[3]
RUNS = int(sys.argv[4]) if len(sys.argv) > 4 else 3
URL = f"http://{os.environ.get('HOST', '127.0.0.1')}:{POORT}/v1/chat/completions"

# naam, gcc-optimalisatie, C-code, aanroep, uitleg van de aanroep
TAKEN = [
    ("bits", "-O2", "unsigned f(unsigned x){unsigned n=0;while(x){x&=x-1;n+=3;}return n^0x15;}",
     "f(0xDEAD)", "unsigned f(unsigned x)"),
    ("collatz", "-O1", "int f(int n){int s=0;while(n!=1){n=(n&1)?3*n+1:n>>1;s++;}return s;}",
     "f(27-8)", "int f(int n)"),
    ("xor-som", "-O1", "int f(const unsigned char*s,int n){int t=0;for(int i=0;i<n;i++)t+=(s[i]^(0x5a+i));return t;}",
     'f((const unsigned char*)"GEHEIM",6)', "int f(const unsigned char *s, int n)"),
    ("rol-hash", "-O2", "unsigned f(const char*s){unsigned h=0x1f;while(*s){h=(h<<5|h>>27)^(unsigned char)*s++;}return h;}",
     'f("n8n")', "unsigned f(const char *s)"),
    ("deel", "-O2", "int f(int x){return x/7*3+x%7;}", "f(-1000)", "int f(int x)"),
    ("recursie", "-O0", "int f(int n){if(n<2)return n+1;return f(n-1)+2*f(n-2);}", "f(7)", "int f(int n)"),
    ("struct", "-O1", "struct p{char t;short a;int b;long long c;};long long f(const struct p*q,int n){long long r=0;"
     "for(int i=0;i<n;i++)if(q[i].t==2)r+=q[i].a*q[i].b;else r-=q[i].c;return r;}",
     "f((struct p[]){{2,3,50,9},{1,7,8,40},{2,-4,6,1}},3)", "long long f(const struct p *q, int n), "
     "met struct p { char t; short a; int b; long long c; }"),
    ("sleutel", "-O1", "int f(const char*s){int i=0,t=0;for(;s[i];i++){if(s[i]=='-')continue;t=t*3+(s[i]-'0');}"
     "return i==9&&t%11==0?1:t;}", 'f("1234-5678")', "int f(const char *s)"),
    ("lus-dubbel", "-O1", "int f(int n){int r=0;for(int i=1;i<=n;i++)for(int j=i;j<=n;j+=i)r+=(i^j)&3;return r;}",
     "f(9)", "int f(int n)"),
    ("tekens", "-O0", "int f(signed char a,unsigned char b){a+=100;b-=200;return a<b?a-b:a+b;}", "f(60,50)",
     "int f(signed char a, unsigned char b)"),
]


def voorbereiden(opt, code, aanroep):
    with tempfile.TemporaryDirectory() as d:
        c, o, m = (os.path.join(d, x) for x in ("f.c", "f.o", "m"))
        vlag = ["gcc", opt, "-w", "-fcf-protection=none", "-fno-stack-protector", "-fno-tree-vectorize",
                "-fno-asynchronous-unwind-tables"]
        open(c, "w").write(code + "\n")
        subprocess.run(vlag + ["-c", c, "-o", o], check=True)
        dis = subprocess.run(["objdump", "-d", "-M", "intel", "--no-show-raw-insn", o], check=True,
                             capture_output=True, text=True).stdout
        hoofd = os.path.join(d, "m.c")
        open(hoofd, "w").write("#include <stdio.h>\n" + code.replace(" f(", " __attribute__((noipa)) f(", 1)
                               + f"\nint main(){{printf(\"%lld\",(long long){aanroep});}}\n")
        subprocess.run(vlag + [hoofd, "-o", m], check=True)
        waarde = subprocess.run([m], check=True, capture_output=True, text=True, timeout=10).stdout
    return dis[dis.index("<f>:"):].strip(), waarde


def vraag(prompt, seed):
    body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0.6, "top_p": 0.95, "seed": seed,
            "max_tokens": 8000, "model": os.environ.get("MODEL", NAAM), "reasoning_effort": os.environ.get("EFFORT", "xhigh")}
    t = time.time()
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.load(r)
    return d["choices"][0]["message"].get("content") or "", round(time.time() - t, 1), d.get("usage", {}).get("completion_tokens")


klaar = [(n, sig, a, *voorbereiden(o, c, a)) for n, o, c, a, sig in TAKEN]
if POORT == "droog":
    for n, sig, a, dis, w in klaar:
        print(f"{n:12s} {a} = {w}  ({len(dis.splitlines())} regels)")
    sys.exit()

res = []
for run in range(1, RUNS + 1):
    for n, sig, a, dis, w in klaar:
        tekst, sec, ntok = vraag(f"Gegeven deze disassembly (x86-64, gcc, System V ABI, Intel-syntax) van {sig}:\n{dis}\n\n"
                                 f"Wat geeft de aanroep {a} terug, als decimaal getal?\n\nDenk zorgvuldig na. Eindig je antwoord "
                                 "met precies één regel: ANTWOORD: <getal>", run)
        g = re.findall(r"ANTWOORD:\D*?(-?\d+)", tekst.replace("−", "-"))
        goed = bool(g) and g[-1] == w
        res.append({"taak": n, "run": run, "goed": goed, "antwoord": g[-1] if g else "", "verwacht": w, "sec": sec, "tokens": ntok})
        print(f"{run} {n:12s} {'GOED' if goed else 'FOUT'}  ({sec}s, {ntok} tok)  {g[-1] if g else '-'} / {w}", flush=True)
json.dump(res, open(os.path.join(UIT, f"{NAAM}-re.json"), "w"), indent=1)
print(f"{NAAM}: RE {sum(r['goed'] for r in res)}/{len(res)} goed | gem {sum(r['sec'] for r in res)/len(res):.1f}s per taak | "
      + ", ".join(f"{n} {sum(r['goed'] for r in res if r['taak'] == n)}/{RUNS}" for n, *_ in klaar))
