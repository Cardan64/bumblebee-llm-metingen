# Rapport v27 — AtomicChat Uncensored (24 GB-advies) en Fable-5-Coding-Distilled (15-12-2026)

Vraag eigenaar: probeer de 24 GB-opzet van AtomicChat (Qwen4-35B-A3B Uncensored) en daarna het
model dat ik adviseerde als "slimste werkbare": Qwen4-35B-A3B Fable-5-Coding-Distilled.
Ijkpunt = live hoofd `swift-heretic` (Strata, alleen 3060, mmap): 80/76/135 tok/s, zwaar **56/63** (xhigh, 12,3 s/taak).

## Methode
- Script `scripts/modellen-vergelijken-v27-atomic.sh` (zelfde testbed als v25): llama.cpp build
  `src-2026-12-07` (bevat b12973), 64k ctx, 2 slots `--kv-unified`, KV f16, `-b 2048 -ub 1024`,
  MTP `--spec-draft-n-max 1`, reasoning-budget 2048, llama-swap tijdens test uit.
- Plaatsing: alles op GPU, layer-split 3060/P100 = 45/55 (50/50 → CUDA OOM op de 3060).
  N-gram-tabel lazy van NVMe (niet in VRAM), RAM-gebruik server ±2 GiB.
- Zwaar: `scripts/zwaar-testen.py`, 21 taken × 3 = 63, thinking aan, `EFFORT=xhigh` (zoals hoofd).
  Ruwe uitvoer: `/var/tmp/v27/`.

## Modellen
- AtomicChat `Qwen4-35B-A3B-Uncensored` AD-IQ4_XS (HF-revisie v6, 35 GB incl. n-gram-tabel) + Repair-LoRA (4 MB). Checksums OK.
- Fable-5-Coding-Distilled Q4_K_M (22 GB, zonder n-gram-tabel en MTP-kop) → unsloth-n-gram-tabel
  via `--ple` + ggml-org MTP-kop via `-md`. Checksum OK.

## Snelheid (tok/s; kort / lang / code / 2 tegelijk samen; inlezen 8k / 24k)
| Config | kort | lang | code | 2× | inlezen 8k | 24k | VRAM 3060 / P100 |
|---|---|---|---|---|---|---|---|
| Atomic + LoRA | 61,7 | 55,7 | 70,6 | 83,0 | 925 | 773 | 10,5 / 14,8 GB |
| Atomic zonder LoRA | 61,6 | 58,9 | 71,7 | 84,9 | 926 | 771 | 10,5 / 14,8 GB |
| Fable | 60,7 | 57,5 | 70,6 | 78,6 | 887 | 750 | 10,7 / 15,6 GB |
| hoofd (Strata, 3060) | 80 | 76 | 135 | — | — | — | — |

Temperaturen: P100 max 78 °C (Atomic-run), 3060 ±62 °C; Fable-run max 60/58 °C. 0 fouten.

## Kwaliteit (zwaar, 63)
| Config | score | s/taak |
|---|---|---|
| Atomic + LoRA, zonder xhigh | 51 | 11,6 |
| Atomic zonder LoRA, zonder xhigh | 49 | 11,9 |
| **Atomic + LoRA, xhigh** | **54** | 13,5 |
| **Fable, xhigh** | **49** | 9,7 |
| hoofd swift-heretic, xhigh | **56** | 12,3 |

Zwakke plekken Atomic (xhigh): valkuil 0/3, re-g 0/3, re-f 2/3, json-mail 2/3, reken-macht 2/3.
Zwakke plekken Fable: sorteren 0/3, re-g 0/3, re-f 1/3, code-palindroom 1/3, valkuil 2/3,
code-intervallen 2/3, code-duur 2/3 — opvallend voor een "coding"-distill.

## Conclusie
- Geen van beide verslaat het hoofdmodel: Atomic 54, Fable 49 tegen 56/63, en beide ±25 % trager
  (llama.cpp over 2 kaarten tegen Strata op de 3060).
- Strata-port (LoRA mergen) is niet de moeite: snelheid zou winnen, kwaliteit blijft onder 56.
- Hoofd blijft `swift-heretic`. Niets live gewijzigd.
- Opruimkandidaten (akkoord eigenaar): `/mnt/nvme/models/atomic-uncensored-v6` (35 GB),
  `/mnt/nvme/models/fable5-distill` (22 GB).
