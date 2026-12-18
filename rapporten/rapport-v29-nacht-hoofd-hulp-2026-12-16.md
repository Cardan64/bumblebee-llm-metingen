# Rapport v29 — nachttests hoofd + hulp (16-12-2026)

Vraag van de eigenaar: hoofd en hulp op de juiste balans tussen intelligentie en snelheid voor de eigen workflows;
nagaan of er instellingen nooit aan stonden die nu wel bekend zijn. Niets is live gezet: alles hieronder wacht op akkoord.
Meetmethode: `scripts/modellen-vergelijken-v29-gsq.sh` (koud + warm snelheid, prefill 10k/20k via `scripts/prefill-meten.py`,
zware test 21 taken × 1 of 3 runs, effort xhigh). Alleen verzonnen testdata. Ruwe uitvoer: `/var/tmp/gsq/`.
Snelheid = tok/s kort / lang / code / 2-tegelijk samen. Code schommelt bij gelijke instellingen tussen 120 en 135.

## Samenvatting en advies

| # | Voorstel | Winst | Kosten | Advies |
|---|---|---|---|---|
| 1 | hoofd: Strata `--prefill 16384` (nu 4096) | inlezen +27–63 % (10k 1764 i.p.v. 1080, 20k 1652 i.p.v. 1300) | geen extra VRAM/RAM, schrijfsnelheid gelijk | **doen** (8k 2× gemeten, 16k 1×; zie §3) |
| 2 | hulp: MTP 1 (`--spec-type draft-mtp --spec-draft-n-max 1 -ub 512`) | tekst +10 % (42,8/41,3 i.p.v. 39,0/37,3), code 53 i.p.v. 37 | VRAM 15,6/16 GB | óf 2, óf 3 (zie §2) |
| 3 | hulp: kopieerhulp (`--spec-type ngram-mod -ub 512`) | code ×2 (79,9 i.p.v. 36,8), tekst gelijk | VRAM 14,8 GB | óf 2, óf 3 |
| 4 | hoofd: T 0,4 + top_p 0,9 + korte systeemprompt | score gelijk (56 vs 55/63), 21 % minder tokens, 18 % sneller per taak | prompt moet in Hermes (SOUL) | **doen** |

Afgewezen: Ollama (zelfde slimheid, 2–3× trager), GSQ als hoofd (51/63), GSQ-XXS als hulp (16/21), MTP 2 op hulp,
Strata reserve/kv-resident (geen winst), prefill 2k (inlezen −30 %), MTP 1 + ngram samen op hulp (past niet).

## 1. Ollama (verzoek eigenaar, video Code Bear)

Ollama v0.40.22 (gebruikersbinary, checksum gecontroleerd) met `qwen4:35b-a3b` (36 GB) over beide kaarten, flash-attention, KV q8_0.

| | kort | lang | code | 2× | zwaar 21 | s/taak |
|---|---|---|---|---|---|---|
| Ollama warm | 30,6 | 27,5 | 53,8 | 25,7 | 19/21 | 31,1 |
| hoofd live (Strata) | ±79 | ±75 | 120–135 | ±97 | 19–20/21 | ±10–14 |

Even slim, maar 2–3× trager (experts verdeeld over 2 kaarten + RAM). **Afgewezen.** Model staat nog in
`/mnt/nvme/ollama-test` (36 GB; opruimen = akkoord eigenaar).

## 2. Hulp (Ora 3.5bpw op P100): de MTP-kop stond nooit aan

Ora bevat een eigen voorspelkop (`nextn`-tensoren); de live config gebruikt hem niet.

| Hulp | kort | lang | code | 2× | VRAM | opmerking |
|---|---|---|---|---|---|---|
| live (geen spec) | 39,0 | 37,3 | 36,8 | 38,0 | 14,4 | |
| ngram-mod, ub 1024 | — | — | — | — | — | CUDA OOM |
| ngram-mod, ub 512 | 37,9 | 38,2 | **79,9** | 38,0 | 14,8 | |
| MTP 1, ub 1024 | — | — | — | — | 15,7 | OOM tijdens meten |
| MTP 1, ub 512 | **42,8** | **41,3** | 53,3 | **43,7** | 15,6 | acceptatie 0,51–0,61; prefill 488/442 |
| MTP 2, ub 1024 | — | — | — | — | | OOM, acceptatie 0,36–0,38 → afgewezen |
| MTP 1 + ngram, ub 512 | — | — | — | — | | CUDA OOM |
| MTP 1 + ngram, ub 256 | — | — | — | — | | CUDA OOM bij laden → past niet naast vision |

Keuze: hulp doet vooral tekst (Honcho-samenvattingen, compressie, vision-beschrijvingen) → **MTP 1** is de logische keuze;
doet hij veel code, dan de kopieerhulp. Bij 2 verzoeken tegelijk is één verzoek trager (21,9 + 42,4): hulp heeft `--parallel 1`.

## 3. Hoofd (Swift-Heretic op Strata, 3060): nooit getunede knoppen

Drie nulmetingen (zelfde instellingen als live) liggen binnen ±2 % op kort/lang/2× en inlezen.

| Variant | kort | lang | code | 2× | prefill 10k | 20k |
|---|---|---|---|---|---|---|
| nulmeting 1 | 79,6 | 74,2 | 122,0 | 96,7 | 1088 | 1316 |
| nulmeting 2 | 80,5 | 74,6 | 134,5 | 98,5 | 1077 | 1290 |
| nulmeting 3 | 76,1 | 76,2 | 120,4 | 96,1 | 1080 | 1302 |
| reserve 256 | 77,7 | 76,0 | 121,2 | 97,5 | 1078 | 1315 |
| kv-resident 8k | 78,4 | 72,3 | 120,5 | 96,4 | 1080 | 1316 |
| reserve 256 + kv 8k | 83,4 | 78,1 | 123,5 | 99,7 | 1098 | 1348 |
| prefill 2k | 79,7 | 76,6 | 134,8 | 96,4 | 755 | 770 |
| **prefill 8k** | 79,5 | 75,5 | 132,4 | 95,9 | **1256** | **1573** |
| prefill 8k herhaling | 82,7 | 76,5 | 133,8 | 96,3 | 1227 | 1569 |
| **prefill 16k** | 81,4 | 74,8 | 126,3 | 98,7 | **1764** | **1652** |

VRAM 11,0–11,1 GB en RAM vrij ±21–22 GiB bij alle varianten. Expert-cache `auto` vult de VRAM al goed; reserve en
kv-resident geven geen winst. Prefill bepaalt hoe snel lange prompts worden ingelezen; Hermes leest veel meer dan hij schrijft.
Prefill 8k is twee keer bevestigd (1256/1227 en 1573/1569). Prefill 16k (1×) leest 10k in 5,6 s i.p.v. 9,2 s, met
hetzelfde VRAM (11,1 GB, 2861 experts in VRAM) en RAM (±21 GiB vrij). Advies 16k; is de eerste dag iets vreemd,
dan 8k als tussenstap.

## 4. Hoofd: sampling + systeemprompt (zelftuning 16-12 00:23)

Zelftuning vond T 0,4 / top_p 0,9 + korte systeemprompt (57/63 op 21 taken × 3; ruis ±4). Bevestiging vannacht, zelfde server:

| | score | s/taak | fouten |
|---|---|---|---|
| T 0,4 + prompt | 56/63 | 9,7 (gem. 751 tokens) | valkuil 3, re-g 2, re-f 1, code-intervallen 1 |
| T 0,6 zonder prompt (nulmeting) | 55/63 | 11,9 (gem. 953 tokens) | valkuil 2, re-f 2, re-g 1, sorteren 1, json-mail 1, code-lru 1 |

Score gelijk (verschil valt in de ruis van ±4), maar 21 % minder tokens en 18 % minder tijd per taak; de
Hermes-relevante taken sorteren en json-mail gingen met prompt 3/3 goed. Winst = vooral snelheid per antwoord.
Toepassen kan alleen in de client (Hermes: temperatuur in `config.yaml`, prompt in SOUL), want Strata zet geen
standaard-sampling. Advies: doen voor Hermes-hoofd; terugdraaien = regels weghalen.

Prompt: `/var/tmp/gsq/systeem-zelftunen.txt` (797 tekens).

## 5. Eerder deze nacht

- GSQ IQ3_S als hoofd: snel (warm 100,7/96,6/143,1/120,7) maar zwaar **51/63** (json-mail 1/3) → niet live; eventueel
  apart model `snel`.
- GSQ IQ3_XXS als hulp: 16/21 → afgewezen.
- Strata 0.2.32, llama.cpp-varianten: geen winst. REAP50-update op HF: zelfde modelbestand.

## 6. Aandachtspunt: CPU-temperatuur

CPU haalde 87–96 °C tijdens Strata-metingen (3060 max 84 °C, P100 max 79 °C). Stof/koelpasta/CPU-koeler nakijken.

## Akkoordblokken

Elk blok apart; na elk blok testen. Niets hiervan staat live.

**Blok 1: hoofd prefill 16k** (repo-bestand, geen sudo)

```bash
cd ~/bumblebee-infra
f=llama-swap/strata-swift-heretic-3060-mmap.json
cp $f $f.bak-2026-12-16
jq '(.args,.args_written,.args_derived) |= (index("--prefill") as $i | .[$i+1]="16384")' $f.bak-2026-12-16 > $f
jq -c '[.args,.args_written,.args_derived] | map(.[index("--prefill")+1])' $f   # verwacht ["16384","16384","16384"]
systemctl --user restart llama-swap
```

Controle: een vraag aan `hoofd` geeft antwoord; `nvidia-smi` 3060 ±11,1 GB. Terug: `cp $f.bak-2026-12-16 $f` en herstart.

**Blok 2: hulp MTP 1** (`llama-swap/llama-swap.yaml`, model `ora-p100`)

In de `cmd`-regel `-b 2048 -ub 1024 --jinja --parallel 1` vervangen door
`-b 2048 -ub 512 --jinja --parallel 1 --spec-type draft-mtp --spec-draft-n-max 1`, dan `systemctl --user restart llama-swap`.
Doet hulp vooral code: `--spec-type ngram-mod` in plaats van de MTP-vlaggen.
Controle (belangrijk): **één foto laten beschrijven via hulp**. Vision is in deze test niet met een beeld gemeten en
VRAM is 15,6/16 GB; geeft dat OOM, dan terug. Terug: de oude regel terugzetten en herstart.

**Blok 3: Hermes-hoofd sampling + prompt** (live Hermes-config is niet door mij leesbaar)

In de Hermes-config bij het model/de provider van `hoofd`: `temperature: 0.4` en `top_p: 0.9`. In SOUL onderaan de
tekst uit `/var/tmp/gsq/systeem-zelftunen.txt` (4 alinea's: twee fases, rekenen/disassembly, strikvragen, JSON).
Controle: een sorteervraag en een JSON-uit-mail-vraag. Terug: de regels weer weghalen.
