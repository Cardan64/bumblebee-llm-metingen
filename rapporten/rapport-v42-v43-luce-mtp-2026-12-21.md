# Rapport v42–v43 — MTP-diepte en LuceQwen4-35B-Fast (21-12-2026)

Aanleiding: video "max tok/s uit Qwen4 35B" (eigenaar). Vraag: zit er iets in wat we nog niet geprobeerd hebben?
Live setup unchanged.

## Bronnen nagelopen
- **Unsloth-MTP-update (7/8-12):** al in gebruik. Onze UD-Q4_K_XL shard 1 heeft sha256 `df7f699d…`, gelijk aan de
  Hub-commit "Official Qwen4 MTP update"; de MTP-kop van `hoofd` komt uit dat bestand (v35). Register 17-12: gelijk.
- **Unsloth-gids:** "Draft depth 2 is the recommended default; depth 3 and 4 were slower" (llama.cpp).
- **Basalt:** alleen RTX 50-reeks (eigenaar) → overgeslagen.
- **LuceQwen4-35B-Fast** (Lucebox, apache-2.0): eigen kaart −50,6 % tokens, 116/130 vs 117/130, alleen Engels getest,
  generieke tekst 92,8 % top-1 t.o.v. basis. HF-discussies: geen meldingen. Lucebox-site onbereikbaar (DNS).
  Shard 2 (PLE) is bit-gelijk aan de unsloth-shard (sha256 `419b9385…`) → alleen shard 1 gedownload (24,7 GB).

## Methode
- Snelheid: warm na koude ronde; kort/lang/code/2 tegelijk; prefill 10k/20k (`modellen-vergelijken-v30.sh`).
- Kwaliteit: `zwaar-testen.py`, 21 taken × 3 = 63, xhigh; gepaard vergeleken met `Vergelijk.ts` (bootstrap 95 %-BI).
- Plaatsing hoofd-route: JetBrains Strata-fork `junie-0385cd90c`, alleen RTX 3060, 12gb-preset, 64k, 2 slots,
  experts deels in RAM (CPU-pool cores 1-3, geen spin), MTP uit shard 1, draft-vocab en.
- Noodstop: 3060 > 88 °C, P100 > 86 °C, CPU > 98 °C, RAM vrij < 2 GiB. Niet geraakt.

## v42a — Strata `--spec` (MTP-diepte), hoofd-route
| `--spec` | kort | lang | code | 2× samen | prefill 10k |
|---|---|---|---|---|---|
| 2 | 81,9 | 77,7 | 120,2 | 85,7 | 2010 |
| 3 (bundel, = live) | 82,9 | 77,6 | 112,9 | 91,0 | 2030 |
| 4 | 78,6 | 77,3 | 113,2 | 88,1 | 2033 |

Gelijk binnen ruis (code schommelt 113–135). Strata telt het controletoken mee (`--spec 2` = gewone decode-placeholder
in de code), dus spec 3 ≈ Unsloth's diepte 2. **Besluit: spec 3 blijft.** Max 3060 83 °C, CPU 87 °C.
Draft-acceptatie: de fork logt die niet (alleen "0 of 3"), dus niet gemeten.

## v42b — sneltest LuceQwen4 vs unsloth, llama.cpp over beide kaarten (45/55, MTP n1, f16-KV, 21 taken)
| | unsloth Q4_K_XL | LuceQwen4 Fast |
|---|---|---|
| goed | 19/21 | 18/21 |
| tokens samen | 26.180 | 12.815 (−51 %) |
| tijd per taak | 15,6 s | 8,3 s |
| tok/s warm kort/lang/code | 58,9 / 54,8 / 73,8 | 57,4 / 55,4 / 71,2 (koud) |

VRAM 3060 10,9 GB + P100 15,7 GB; RAM vrij ±20–25 GiB. Max P100 76 °C, CPU 81 °C.

## v43 — LuceQwen4 op de hoofd-route vs hoofd (63 taken + NL-lektest)
| | hoofd (`jb-q4-mtp-c3`) | LuceQwen4 (`jb-luce-mtp-c3`) |
|---|---|---|
| zwaar | **55/63** | **54/63** |
| tokens samen (63) | 75.276 (±1194/taak) | 42.822 (±679/taak, **−43 %**) |
| tijd per taak | 13,5 s | 8,1 s |
| warm kort/lang/code/2× | 81,8 / 76,4 / 115,4 / 89,5 | 83,1 / 76,9 / 112,8 / 90,2 |
| prefill 10k / 20k | 2019 / 2041 | 2034 / 2063 |
| NL-lek (Engels /1000 woorden) | 33,3, CJK 0 | 37,6, CJK 0 |
| VRAM / RAM vrij | 11,1 GB / ±6 GiB | 11,1 GB / ±6 GiB |
| max temp | 3060 83 °C, CPU 83 °C | 3060 81 °C, CPU 92 °C |

Gepaard (`Vergelijk.ts`): kwaliteit luce−hoofd **−1,6 %-punt, BI [−7,4; 4,3] → GELIJK**; tijd per taak
**−5,4 s, BI [−8,2; −2,6] → echt sneller klaar**. Verschillen per taak: code-duur en code-romeins −1, code-palindroom +1.
Beide fout op dezelfde taken: valkuil, re-f, re-g (elk 1/3).

## Conclusie
- MTP-diepte: geen winst; Unsloth-MTP zat er al in. Van de video bleef één echte hefboom over: **minder denktokens**.
- LuceQwen4 is even slim op onze 63 taken, even snel per token, en is **±40 % sneller klaar** doordat hij 43 % minder
  tokens schrijft. Minpunten: iets meer Engels in Nederlandse tekst (37,6 vs 33,3, binnen de ruis van eerdere runs
  31–37 maar niet beter), en CPU-piek 92 °C (één meting; hoofd 83–87).
- Vergelijk ThinkingCap (19-12): −15 % tokens, niet live gezet. Luce bespaart bijna drie keer zoveel.

## Voorstel (akkoord eigenaar nodig)
1. Luce als **proef op eigen naam** in llama-swap (bijv. `luce`), zelfde serve-script als hoofd met de Luce-bundel;
   hoofd ongemoeid. Hermes kan hem dan per taak kiezen.
2. Na een paar dagen proef: Luce als `hoofd`. Terugweg = cmd terug naar `jb-hoofd-serve.sh` met de huidige bundel.
3. Eerst nog een tweede run van 63 (ruis ±4) en een NL-schrijftest (mailconcepten), omdat Luce alleen in het Engels
   getraind is.

Bestanden: `/var/tmp/v30/{jb-q4-mtp-s2-1801,jb-q4-mtp-c3-1805,jb-q4-mtp-s4-1808,lcpp-unsloth-1812,lcpp-luce-1824,
jb-luce-mtp-c3-1837,jb-q4-mtp-c3-1850}`; scripts `v42-*.sh`, `v43-keten.sh`.
