# Register: geteste instellingen en modellen (Bumblebee)

Bijwerken na elke test: datum, uitslag, besluit. Eerst hier kijken voor je iets opnieuw test.
Ruis: zwaar (63) schommelt ±4 tussen runs; 21 taken is te weinig voor kwaliteitsverschillen < 15 %-punt.

| Datum | Wat | Uitslag | Besluit |
|---|---|---|---|
| 10-12 | Strata effort xhigh + eigen NL draft-vocab | 90/84/122/102 tok/s | LIVE |
| 10-12 | DFlash2, Loop, KV k8v4 | niet sneller | afgewezen |
| 11-12 | Strata `--mmap-experts` | ±20 GiB RAM vrij, 5–13 % trager | LIVE |
| 15-12 | Strata EP2 over 3060+P100 | trager kort/code/2×, thinking op hol, kost hulp | afgewezen |
| 15-12 | Heretic v3 IQ4_XS llama.cpp 50/50 (build vóór 12-12) | 57/54/70, zwaar 52/63 | hertest 17-12 (bugfixes) |
| 16-12 | Strata `--prefill 16384` | inlezen 1604/1490 i.p.v. 1080/1300 | LIVE |
| 16-12 | hulp eigen MTP-kop n1, `-ub 512` | +10 % tekst | LIVE |
| 17-12 | Q4_K_M ggml-org over beide kaarten | 60/58/75/62, 18/21 | niet live (trager, kost hulp) |
| 17-12 | QUASAR n1 vs Ora (hulp) | beide 51/63, gepaard GELIJK | Ora blijft |
| 17-12 | Strata engine 0.1.83 (control 0.1.82) | 77/72/130/93 = gelijk | niet bijwerken |
| 17-12 | nieuwe MTP-kop (1207) | 79/71/133/93 = gelijk | blijft (al live) |
| 17-12 | cache `--prompt-cache 12 --prompt-cache-every 4096 --prompt-cache-spread --prompt-cache-tail` | inleestijd 105 s i.p.v. 238 s (Hermes-patroon) | LIVE 18-12 |
| 17-12 | cache `--conversation-cache-slots 8` | 188 s | minder dan every4k |
| 17-12 | Swift-gewoon (niet-Heretic) | 74/75/129/93 | niet sneller |
| 17-12 | Ora + Multilingual-LoRA | NL-lek 32,1 i.p.v. 34,7 /1000; zwaar 54/63 gelijk | LIVE 17-12 |
| 17-12 | Strata zwaar 3 runs | CPU 99–100 °C (CPU-expertpool) | zie spin0/cores |
| 17-12 | Strata `--no-pool` | start niet (VRAM) | afgewezen |
| 17-12 | `STRATA_POOL_SPIN_US=0` | 75/73/128/92, CPU 84–90, piek 98 | alleen samen met cores |
| 17-12 | `STRATA_POOL_CORES=1,2,3` + spin0 | 71/74/129/90, zwaar 56/63, CPU max 83 °C | LIVE 18-12 |
| 17-12 | Heretic v3 IQ4_XS 50/50 (nieuwe build) | 58/55/75/80, zwaar 50/63, 6 CJK | afgewezen |
| 17-12 | hulp SM_60-fix (#25593) + LoRA | 44/42/54/44, prefill −8 %, 53/63 GELIJK, NL-lek 26,6, 0 CJK | LIVE 18-12 |
| 17-12 | hulp SM_60 + 16 shinbunbun-patches | 44/43/55/44, 55/63 GELIJK | geen winst |
| 17-12 | hulp v1.1.0 + 53 patches | met mmproj OOM; zonder 51/48/61/54, prefill −20 %, 55/63 | niet live (geen oog, trager inlezen) |
| 17-12 | duo Q4_K_M op v1.1.0 | start niet (VRAM) | afgewezen |
| 18-12 | DFlash2 (start nu echt; control 0.1.80 en 0.1.82/engine 0.1.83) | 64–66/63–66/107–118/76–80 vs MTP 75/70/129/78 | afgewezen (2e keer) |
| 18-12 | basis hoofd live (every4k + 3 workers) | 75/70/129/78, prefill 1787/1648 | referentie; 2× lager dan 90 (every4k?) → A/B volgende ronde |
| 18-12 | Pools op "Zeg ok" | alleen zonder systeemprompt + thinking uit, ook gewone Qwen4 | onschuldig (Hermes stuurt systeemprompt) |
| 18-12 | hulp GSQ-RCO Q3_K_XXS (SM_60 + LoRA + oog) | 52/47/60/48 (+15 %), prefill +8 %, 14,6 GB, 53/63 GELIJK, NL-lek 36,6 | kandidaat (slechter NL) |

## Feiten
- Strata 3060: expert-cache in VRAM vangt 89–91 %; missers rekent de CPU-pool (±660 % CPU). `--no-pool` = missers op GPU via PCIe.
- llama.cpp-builds vóór 12-12 hadden de hc-norm-device-bug en vóór 16-12 de MUL_MAT_ID-bug: oude duo-uitslagen kunnen te laag zijn.
- Strata cache: `--prompt-cache-every` standaard 16384 → missers precies op 16384 hergebruik.

## GitHub-kennis (17-12, Strata-issues, publiek)
- #7698: pool-workers spinnen 20 ms tussen lagen → veel cores bezig zonder winst. `STRATA_POOL_SPIN_US=0`: zelfde tok/s, ±4 i.p.v. 14 cores; op een RTX 3060 + Qwen4-35B: CPU-tijd 52 → 26 s per 1000 tokens (met passieve host-waits). Test: config `strata-spin0`.
- #8557: `STRATA_CPU_GOVERNOR=1` (lagere prioriteit, spin ≤50 µs) — Windows-voorstel; op Linux alleen de spin-cap relevant.
- #7919: Qwen4-template zet "Reasoning effort is set to …" (±12 tokens) vóór de systeemprompt → `prompt_cache_root` schakelt uit. Fix aangekondigd 07-12 "voor de volgende update"; niet nagegaan of 0.1.79 hem heeft.
- #9499: prompt-cache-missers op Windows/Balanced; op Linux 0.1.79 werkt hergebruik wel (eigen meting: 10k cache 0,1–0,2 s).
- #8853: 3060 Compact-pack zonder MTP 69 tok/s, 262k ctx haalbaar; MTP-drafter is de VRAM-muur, niet de KV.
| 18-12 | Qwen4-origineel vs Swift-Heretic vs Swift gewoon (mmap, 3×63) | 174 / 159 / 159 van 189, snelheid gelijk | origineel = standaardkandidaat |
| 18-12 | RAM-profiel (experts in RAM) + belaste hulp | engine weg bij 3,7 GiB vrij | afgewezen |
| 18-12 | RAM 5 workers vs 3 | +5 % tok/s, CPU 99 vs 90 °C | 3 blijft |
| 18-12 | `--resident-budget-gib 10` | 57/49 i.p.v. 75/67, engine weg | afgewezen |
| 18-12 | GSQ Q3_K_XXS hulp + NL-systeemprompt | 51/63 vs Ora 54 | afgevallen |
| 18-12 | Heretic v3 UD-Q4_K_XL (mmap, 3×63) | 167/189, gepaard GELIJK aan origineel, snelheid gelijk | 2e keus uncensored |
| 18-12 | JetBrains-fork + UD-Q3_K_XL + DFlash2, alle kernen | noodstop CPU 99 °C | kernen 1-3 zonder spin verplicht |
| 18-12 | JetBrains-fork + Q3 + DFlash2 (c3) | 75/73/177/85, 54/63, RAM vrij 10 GiB | niet als hoofd |
| 18-12 | JetBrains-fork + Q4 + DFlash2 | 72/69/162/73, 57/63 | code-snel (op naam) |
| 18-12 | JetBrains-fork + Q4 + MTP | 82/79/115/89, 58/63, inlezen +15–42 %, gesprek −26 % | hoofd (proef) |
| 18-12 | hoofd fork 64k / 96k / 128k | 2/2 naald alle drie; RAM min 6,9 / 6,9 / 4,6 GiB | 96k live |
| 18-12 | hulp P100 64k (4 varianten) | laadt, crasht bij 1e verzoek (CUDA-pool OOM) | hulp blijft 32k |
| 21-12 | Strata JB-fork `--spec 2/3/4` (MTP-diepte) | 82/78/120/86 · 83/78/113/91 · 79/77/113/88 | gelijk; spec 3 blijft |
| 21-12 | Unsloth MTP-update (07-12) | al in onze UD-Q4_K_XL (sha256 gelijk aan Hub) | al live |
| 21-12 | LuceQwen4-35B-Fast vs unsloth, llama.cpp duo, 21 taken | 18 vs 19/21, tokens −51 %, tok/s gelijk | kandidaat |
| 21-12 | LuceQwen4-35B-Fast op hoofd-route (JB-fork + MTP), 63 taken | 54 vs 55/63 GELIJK, tokens −43 %, tijd/taak −5,4 s (BI [−8,2; −2,6]), NL-lek 37,6 vs 33,3 | kandidaat (niet live) |
| 21-12 | Mistral 5 Nano Q3_K (45,7 GB), llama.cpp over beide kaarten | 28,7/28,3/26,9, inlezen 247; zwaar 46/49 (afgebroken), 32 s/taak, NL-lek 13,9 | slim maar 3–4× trager; niet live |
| 23-12 | v44 Mistral: MTP n1/n2/n3, moe-cache, `-b/-ub 4096 -lm none` | n1 27/27/32; n2 en n3 trager op tekst; ub 4096 zonder mmap inlezen 247 → 466 | alleen ub 4096 nuttig |
| 23-12 | v44 Mistral op Strata 0.2.39, alleen 3060 | ±42 met 6 CPU-draden, noodstop CPU 99–100 °C | pas opnieuw na koeling |
| 23-12 | v44 hoofd: Strata 0.2.37 op 96k | 75,5/71,1/114,7, 20k inlezen 1556 vs 2046 | JB-fork blijft |
| 24-12 | v45 qwen4_fast (UD-IQ4_XS + DFlash2) vs hoofd | 79,6/79,4/173,4; 52 vs 56/63 GELIJK; +1,0 s/taak; cache 1,2 vs 0,1 s | hoofd blijft |
| 24-12 | v47 Cyber-LoRA op Qwen4 UD-Q4_K_XL, llama.cpp duo | 43/41/53, 55/63, 24,2 s/taak, RE 26/30 (hoofd ook 26/30, 15 tegen 59 s) | afgevallen |
| 24-12 | v47 Swift-Cyber UD-Q4_K_XL, llama.cpp duo | 62/59/76, 27/33 bij stop, NL-lek 30,0 | gestopt door eigenaar |
| 24-12 | v48 Mistral GSQ-RCO IQ3_XXS (37 GB), vijf standen | beste tekst 29,0/28,9/27,5 (ub 2048, `-fitt 400`); beste code 29,8 met MTP n1; inlezen 381–499 | niet sneller dan Q3_K; afgewezen op snelheid |
| 25-12 | v49 qwen4_fast GSQ-RCO IQ3_XXS vs Luce, 3060 | 92/92/190 vs 84/79/116; 56 vs 56/63 GELIJK; 6,2 vs 6,0 s/taak | Luce blijft |
| 25-12 | v51 Muse Glimmer 30B IQ3_XXS + DFlash-2, P100 | 8,5/8,3/22, inlezen 125 | te traag |
| 25-12 | v53 Neo 1.0.0 (Swift IQ3_XXS) low/high/xhigh, P100 | 85/86/116, inlezen 1036; 53/63 in alle standen; 7,5/10,5/10,8 s | LIVE op low |
| 25-12 | v54 NariQ 2,51 bpw, straf 1,05 / 1,0 | 112/103/217; 46 / 52 van 63 | afgevallen |
| 25-12 | v56 D8H IQ3_S, zes standen | ±72 tekst, 86–109 code; 52/63; 15,9 s/taak | afgevallen (NVMe + x4) |
| 25-12 | v58 hoofd 3/4/5 CPU-kernen | 79/74/112 · 85/75/116 · 83/77/119; 4 en 5 tot 96–97 °C | 3 blijft |
| 25-12 | v59 Neo CUDA 12.9.1 vs 12.6 | verschil < 1 % | gelijk; 12.9 in gebruik |
| 25-12 | v59 denkstanden Luce none/low/xhigh | 43 / 50 / 51 van 63 | none niet gebruiken |
| 25-12 | v60 Mistral 5 Nano IQ2_S, Strata 0.2.42, 3060 | 37/41/39 zonder, 24/26/22 met speculeren; noodstop CPU | geparkeerd |
| 25-12 | v61/v63 gesprekscache | Neo vergeet na 4 andere gesprekken, Luce niet (hertest) | instellingen blijven |
| 27-12 | v64 NVIDIA Dory 2.0 4B, P100, 2 / 4 rondes | 36/35/37 · 24/25/24; NL-lek 57,7 / 76,7 | afgevallen |
| 27-12 | v65 Neo 1.2.0 + slapend wachten + NL-lijst | nl/en/code/bewerken 88/96/119/242 (1.0: 86/89/113/185); kwaliteit GELIJK; CPU −11 °C | LIVE |
| 27-12 | v65 NL-drafterlijst op Luce | +2 % | niet ingevoerd |
| 29-12 | v69 Muse Glimmer 30B FITQ t3 + 5l-kor, HDLab Lightning 0.92.2, 3060 | nl/code 26/183; high 123/126 (20,8 s), low 113/126 (5,6 s) vs hoofd 109/126 (7,8 s) | LIVE als aparte keuze |
| 29-12 | v69 Muse drafter 3l-kor / zonder | nl/code 26/137 · 24/20 | 5l-kor gekozen |
| 29-12 | v70 strata-relic 0.1.0, Swift IQ3_XXS, 3 kernen zonder spin | 92–99/88–92/200–203; 114/126 GELIJK; 7,1 s, 1011 tokens per taak | niet live; opnieuw na koeling |
