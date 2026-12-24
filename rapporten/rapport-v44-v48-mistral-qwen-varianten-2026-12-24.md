# Rapport v44–v48 — Mistral 5 Nano, qwen4_fast en twee cyber-varianten (21 t/m 24-12-2026)

Vraag: is er iets beters dan ons hoofdmodel (LuceQwen4-35B-Fast UD-Q4_K_XL op de JetBrains-Strata-fork, RTX 3060)?
Antwoord: nee, niet voor dagelijks gebruik. Mistral 5 Nano scoorde hoger, maar is op deze server 3 tot 4 keer trager.

Hardware: i5-11600K, 30 GiB RAM, RTX 3060 12 GB (170 W), Tesla P100 16 GB (PCIe x4). Snelheid is warm, na een koude ronde.
Volgorde overal: kort / lang / code / 2 tegelijk. Kwaliteit: 21 taken × 3 = 63, effort xhigh, tenzij anders vermeld.

## Overzicht
| Model en route | tok/s | inlezen 10k / 20k | kwaliteit | s per taak |
|---|---|---|---|---|
| **Luce, JB-Strata-fork, alleen 3060 (hoofd)** | 84,6 / 77,9 / 116,4 / 87,9 | 2020 / 2044 | 56/63 | 6,0 |
| qwen4_fast, Qwen4 UD-IQ4_XS + DFlash2, alleen 3060 | 79,6 / 79,4 / **173,4** / 77,5 | 1789 / 1927 | 52/63 | 6,9 |
| Qwen4 UD-Q4_K_XL + Cyber-LoRA, llama.cpp, beide kaarten | 43,3 / 40,9 / 53,1 / 41,7 | 568 / 552 | 55/63 | 24,2 |
| Swift-Cyber-mix UD-Q4_K_XL, llama.cpp, beide kaarten | 62,0 / 59,0 / 76,2 / – | 868 / 826 | 27/33, afgebroken | 13,8 |
| Mistral 5 Nano 95B Q3_K (45,7 GB), llama.cpp, beide kaarten + RAM | 28,7 / 28,3 / 26,9 / 28,3 | 247 / 247 | 46/49, afgebroken, effort high | 32,0 |
| Mistral 5 Nano GSQ-RCO IQ3_XXS (37 GB), beste stand | 29,0 / 28,9 / 27,5 / 28,4 | 405 / 394 | niet gemeten | – |

De routes verschillen (Strata tegenover llama.cpp), dus dit vergelijkt complete opstellingen en niet alleen modellen.

## v45 — qwen4_fast tegen hoofd (zelfde dag, 64k)
- Gepaard: kwaliteit −6,3 %-punt, BI [−19,6; 6,9] = gelijk. Tijd per taak +1,0 s, BI [0,0; 2,0].
- Sneller op code, maar dezelfde prompt van 10k opnieuw kost 1,2–1,3 s tegen 0,1 s.
- Gesprek van 8 beurten met steeds 2k erbij: 19,7 s tegen 18,7 s.
- Luce zelf op deze engine: koud 11/11/26 tok/s. De snelle CPU-route werkt alleen als alle expertlagen een ondersteund type
  hebben; Luce UD-Q4_K_XL bevat ook Q5_K en Q6_K.

## v47 — cyber-varianten
- Met `-ub 1024` vielen beide om bij het eerste verzoek (P100 vol). `-ts 0.475,0.525 -ub 512` werkte.
- Eigen RE-set (`scripts/re-testen.py`): 10 zelfgeschreven C-functies × 3; het model ziet alleen de disassembly en geeft de returnwaarde.
  Hoofd 26/30 in 15,4 s per vraag, Cyber-LoRA 26/30 in 58,9 s. De specialisatie leverde op deze set dus geen winst op.
- Swift-Cyber is halverwege gestopt; de RE-set is daarmee niet gedraaid.
- Taal: Engelse woorden per 1000 in Nederlandse tekst: hoofd 34,3, Cyber-LoRA 33,7, Swift-Cyber 30,0, Mistral Q3_K 13,9.

## v44 en v48 — Mistral 5 Nano sneller maken (llama.cpp, 32k, q8-KV, effort low)
| Bestand | Stand | tok/s | inlezen 10k / 20k |
|---|---|---|---|
| Q3_K | mmap, standaard ub | 28,7 / 28,3 / 26,8 / 28,2 | 252 / 249 |
| Q3_K | MTP n1 | 27,3 / 26,7 / 32,1 / 26,5 | – |
| Q3_K | MTP n2 | 22,8 / 22,6 / 34,2 / 23,5 | – |
| Q3_K | MTP n3 | 19,0 / 18,6 / 32,4 / 17,1 | – |
| Q3_K | `--moe-cache-fit` | 22,7 / 22,5 / 24,4 / 18,4 | 92 |
| Q3_K | `-b 4096 -ub 4096 -lm none` | 28,2 / 26,8 / 26,5 / 27,8 | **466 / 453** |
| IQ3_XXS | 1: zelfde stand, build `7eac9b5` | 27,0 / 25,8 / 25,0 / 25,3 | 462 / 453 |
| IQ3_XXS | 2: build `38eff13` (24-12) | 25,4 / 25,6 / 25,0 / 24,9 | 474 / 461 |
| IQ3_XXS | 3: als 2, `-fitt 400` | 26,4 / 26,4 / 25,7 / 26,7 | **499 / 482** |
| IQ3_XXS | 4: als 3, `-ub 2048` | **29,0 / 28,9 / 27,5 / 28,4** | 405 / 394 |
| IQ3_XXS | 5: als 4, MTP n1 | 23,6 / 24,6 / 29,8 / 22,9 | 394 / 381 |

- **Kleiner is hier niet sneller:** 37 GB haalt hetzelfde als 45,7 GB. Wel blijft er meer RAM vrij (13 tegen 6,4 GiB).
- **Grootste winst:** `-b 4096 -ub 4096 -lm none`, inlezen +85 %.
- **MTP** helpt alleen bij code. In het log van stand 5 lag de acceptatie bij de laatste verzoeken op ±86 % en ±37 %.
- Strata 0.2.39 op alleen de 3060 gaf ±42 tok/s met zes CPU-draden, maar de CPU raakte de noodstop (99–100 °C). Geen volledige meting.
- Maximaal in v48: 3060 74 °C, P100 64 °C, CPU 94 °C. Geen noodstop.

## Openbaar gemeten door anderen, ter oriëntatie
Leaderboard `OpenEvals/local-llm-leaderboard` (Hugging Face, gelezen 24-12), Qwen4 UD-Q4_K_XL op DeepSWE:
met agent Terminus 2 521.890 uitvoertokens per taak en 60/113 geslaagd, met agent Pi 113.551 en 62/113.
Het agentprogramma bepaalt dus sterk hoeveel het model schrijft. Bij ons nog niet nagemeten.

## Beperkingen
- Eén run van 63 schommelt ongeveer ±4. Afgebroken tests zijn niet gelijkwaardig aan volledige.
- De kwaliteit van Mistral IQ3_XXS is niet gemeten. Mistral Q3_K draaide met effort high, hoofd met xhigh.
