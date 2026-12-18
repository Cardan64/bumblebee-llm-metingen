# Bumblebee LLM measurements — Qwen4-35B-A3B on an RTX 3060 12 GB + Tesla P100 16 GB

Real measurements from a home server, shared so others with similar (older, mixed) hardware can skip the dead ends.
Reports are in Dutch; this README summarises them in English.

## Hardware and software

- CPU i5-11600K, **30 GiB RAM**, NVMe for model files
- GPU 0: **RTX 3060 12 GB** (170 W); GPU 1: **Tesla P100 16 GB** (sm_60, FP32-only paths, 200 W)
- Driver 580, CUDA 12; Linux
- Engines: **Strata** (q4-lite engine 0.1.79, control 0.1.80–0.1.82), **llama.cpp** (builds of Nov–Dec 2026), llama-swap as router

## Method

- **Speed**: warm run after a cold warm-up pass; short (~370 tok), long (1500 tok), code edit (1820 tok), and two requests at once. tok/s generation.
- **Prefill**: 10k and 20k token prompts, new and cached.
- **Quality ("zware test")**: 21 tasks × 3 runs = 63 per run, reasoning effort xhigh: arithmetic, trick questions,
  regex, JSON extraction, sorting, five small coding tasks. Deterministic checks, no LLM judge. See `scripts/zwaar-testen.py`.
- **Noise**: one run of 63 swings about ±4. Compare models paired per task over several runs
  (`scripts/Vergelijk.ts`, bootstrap 95 % CI). A single +2 is noise.
- **Language leak**: Dutch prompts, count English words and CJK characters per 1000 words (`scripts/nl-lek-testen.py`).
- Safety stop during tests: 3060 > 88 °C, P100 > 86 °C, CPU > 98 °C or free RAM < 2 GiB.

## Key results (Dec 2026)

**Main model on the RTX 3060 alone (Strata, Qwen4-35B-A3B UD-Q4_K_XL, experts via mmap, MTP, KV int8, 64k):**

| Model (same profile) | Quality (189 tasks) | short / long / code / 2× tok/s |
|---|---|---|
| Qwen4-35B-A3B (unsloth UD-Q4_K_XL) | **174/189 (92 %)** | 76–81 / 70–72 / 132 / 90–92 |
| Swift-Qwen4 Heretic (uncensored) | 159/189 (84 %) | 78–81 / 69–70 / 131 / 90–92 |
| Swift-Qwen4 (not Heretic) | 159/189 (84 %) | 76–79 / 71–73 / 131–133 / 90–92 |

The original beats Swift by ~8 points per task; Heretic itself costs nothing on top of Swift.

**Where the speed goes (from ~90 to ~79 tok/s short):**

- Experts fully in RAM is 5–13 % faster than `--mmap-experts`, but needs ~21 GiB anonymous RAM. With a second
  model on the P100 beside it, the engine died at 3.7 GiB free. mmap leaves ~20 GiB free.
- 5 CPU pool workers (default, spinning) vs 3 without spin (`STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0`):
  ~5 % faster, but CPU 99 °C vs ~84 °C. Quality identical.
- `--resident-budget-gib 10` (pin hot experts in RAM, rest mmap): slower (57/49 tok/s), not useful here.

**Helper model on the P100 (llama.cpp):** Qwen4 Ora 3.5 bpw + MTP head (n-max 1), 32k, `--cache-ram 0`,
vision via mmproj Q8_0: ~44/42/54 tok/s, 53–55/63. An sm_60 FP32 fix build and a multilingual LoRA kept
quality equal with less English leakage.

**Rejected (details in reports and `resultaten/register-geteste-vlaggen.md`):** Strata EP2 over both cards
(slower, thinking runaway), DFlash2 drafting, llama.cpp MoE cache on the 3060, two-card duo setups (slower than
the 3060 alone for one request), effort high instead of xhigh (−2), several uncensored/distilled variants.

## Contents

- `rapporten/` — full reports v25–v32 (Dutch)
- `resultaten/register-geteste-vlaggen.md` — every flag/setting tried, with outcome
- `scripts/` — the test harness (bash + Python, OpenAI-compatible endpoint) and the paired comparison tool

Scripts assume your own model paths; they are shared as reference, not as a turnkey tool.
Licence: MIT for the scripts, CC BY 4.0 for the measurements and reports.
