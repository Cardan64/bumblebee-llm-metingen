# Bumblebee LLM measurements — Qwen4-35B-A3B on an RTX 3060 12 GB + Tesla P100 16 GB

Real measurements from a home server, shared so others with similar (older, mixed) hardware can skip the dead ends.
Reports are in Dutch; this README summarises them in English.

## Hardware and software

- CPU i5-11600K, **30 GiB RAM**, NVMe for model files
- GPU 0: **RTX 3060 12 GB** (170 W); GPU 1: **Tesla P100 16 GB** (sm_60, FP32-only paths, 200 W)
- Driver 580 (CUDA 13.0); Linux
- Engines: **Strata** (q4-lite engine 0.1.79, control 0.1.80–0.1.82; JetBrains fork junie-0385cd90c = engine 0.1.77), **llama.cpp** (builds of Nov–Dec 2026), llama-swap as router

## Method

- **Speed**: warm run after a cold warm-up pass; short (~370 tok), long (1500 tok), code edit (1820 tok), and two requests at once. tok/s generation.
- **Prefill**: 10k and 20k token prompts, new and cached; agent-style (`scripts/prefill-agent.py`) and long-context needle test (`scripts/lange-prompt.py`).
- **Quality ("zware test")**: 21 tasks × 3 runs = 63 per run, reasoning effort xhigh: arithmetic, trick questions,
  regex, JSON extraction, sorting, five small coding tasks. Deterministic checks, no LLM judge. See `scripts/zwaar-testen.py`.
- **Noise**: one run of 63 swings about ±4. Compare models paired per task over several runs
  (`scripts/Vergelijk.ts`, bootstrap 95 % CI). A single +2 is noise.
- **Language leak**: Dutch prompts, count English words and CJK characters per 1000 words (`scripts/nl-teksten.py` since 1 Jan 2027).
  **Correction:** the older `scripts/nl-lek-testen.py` also counted *is*, *in* and *of*, which are ordinary Dutch words. Its "English words per 1000" figures, here and in reports up to v70, are not usable, not even for comparing models.
- Safety stop during tests: 3060 > 88 °C, P100 > 86 °C, CPU > 98 °C or free RAM < 2 GiB.

## Current setup (29 Dec 2026)

| Role | Engine / model | tok/s | Quality |
|---|---|---|---|
| main (RTX 3060) | JetBrains Strata fork + LuceQwen4-35B-Fast UD-Q4_K_XL + MTP, 96k | 84 / 79 / 116 (short/long/code) | 56/63 |
| hard code, on request (RTX 3060, swaps with main) | **HDLab Lightning 0.92.2** + Muse Glimmer 1.5 30B FITQ t3 + DFlash2 drafter, 58k | 26 / 183 (Dutch/code) | 62 and 61/63 |
| helper (Tesla P100) | **Project Neo 1.2.0** + Swift-Qwen4 35B IQ3_XXS, 64k, effort low, vision | 88 / 96 / 119 / 242 (Dutch/English/code/editing) | 52/63 |

**What we tested on 1 Jan 2027 (v80–v81, report `rapporten/rapport-v80-v81-agnes-venus-2027-01-01.md`), llama.cpp, nothing replaced:**

| Candidate | card | short / long / code tok/s | quality | verdict |
|---|---|---|---|---|
| Agnes 3.1 Flash NanoPlus (14.8 GB) | P100 | 36 / 36 / 34 | 46/63 | main model better (paired −13.5 pt, CI [−25.9, −1.1]) |
| Agnes 3.1 Flash Q4_K_M + MTP | both | 43 / 39 / 69 | 46/63 | main model better (−13.5 pt, CI [−24.4, −2.6]); tool use 21/21 |
| Agent-Venus-35BA3B IQ3_XXS (15.5 GB) | P100 | 41 / 41 / 39 | 14/21 vs Swift 17/21, one run, not conclusive | dropped: poor Dutch (17.4 vs 1.4 English words per 1000, plus German and made-up words) |

Venus was not tested on tool use, its intended purpose, nor on Project Neo (three `Q1_0` tensors that Neo 1.2.0 does not list).

**What we tested on 29 Dec (v69–v70, report `rapporten/rapport-v69-v70-muse-relic-2026-12-29.md`), all on the RTX 3060:**

| Setup | Dutch / code / 2× tok/s | prefill 10k | quality (126 tasks) | s/task | tokens/task |
|---|---|---|---|---|---|
| Luce on the JetBrains fork (main) | 79–84 / 116 / 90 | ~2000 | 109 | 7.8 | 612 |
| **Muse Glimmer 30B, effort high** | 25–28 / 183 / 47–51 | ~1050 | **123** | 20.8 | 1395 |
| Muse Glimmer 30B, effort low | same | same | 113 | 5.6 | 361 |
| strata-relic 0.1.0 + Swift-Qwen4 IQ3_XXS | 88–99 / 200–203 / 88–89 | ~1650 | 114 | 7.1 | 1011 |

- **Muse high is the smartest setup we measured on this card** (paired +11.1 pt vs main, 95 % CI [0.3, 22.0], so narrowly), but 2.7× slower per task.
- **strata-relic** has the higher tok/s, yet uses 65 % more tokens, so time per task is not measurably better. Quality paired equal.
- **Drafters are language-bound:** the same Muse drafter gives 183 vs 20 tok/s on code and almost nothing on Dutch (25–28 vs 23–24).
- strata-relic's default CPU pool drove our CPU to 97–99 °C; `STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0` kept it at or below 94 °C.

**What we tested on 25–27 Dec (v49–v65, report `rapporten/rapport-v49-v65-p100-neo-2026-12-27.md`):**

- **Neo on one P100** is about 2× faster than our llama.cpp helper (short/long/code 85/86/116 vs 46/45/57 tok/s for Neo 1.0.0), reads
  prompts 2× faster (1036 vs 468 tok/s) and finishes a task in 7.5 s instead of 25.1 s. No quality difference shown
  (53 vs 54/63, paired 95 % CI [−14.7, 11.6]).
- **Neo 1.2.0 vs 1.0.0:** 92/102/129/235 vs 86/89/113/185 tok/s (Dutch/English/code/editing), quality paired equal.
- **Cooler CPU:** Neo busy-waits on the card, which keeps one core at 100 %. One CUDA call (blocking sync,
  `patches/neo-1.2.0-calm.patch`, `NEO_CALM=1`) made our CPU about 10 °C cooler for up to 8 % less speed.
- **Dutch draft vocabulary:** missing tokens fell from 11.2 % to 1.7 %, but speed rose only 1–3 %.
- **CUDA 12.9 vs 12.6 on a P100:** no difference (< 1 %).
- **Rejected:** NariQ (217 tok/s on code but 46/63 with the maker's settings, 52/63 without repetition penalty), D8H (limited by our NVMe
  and PCIe x4), Muse Glimmer 30B (8.5 tok/s), NVIDIA Dory 2.0 4B (24–36 tok/s), Mistral 5 Nano on the 3060 alone (37–41 tok/s, CPU too hot).
- **qwen4_fast with a 3-bit file on the 3060:** 92/92/190 tok/s, same quality and time per task as Luce: the extra speed went into extra thinking.

## Setup on 18 Dec 2026 (after v38; main model replaced on 21 Dec, see below)

| Role | Engine / model | Settings | short / long / code / 2× tok/s | Quality |
|---|---|---|---|---|
| main (3060) | **JetBrains Strata fork** `junie-0385cd90c` + UD-Q4_K_XL + own MTP head | `--preset 12gb`, **96k ctx**, 2 slots, KV int8, 16k KV resident in VRAM (rest streamed from RAM), CPU pool cores 1-3, no spin | 82 / 79 / 115 / 89, prefill ~2000 tok/s | 58/63 (equal to upstream Strata) |
| fast code (3060, by name) | same fork + UD-Q4_K_XL + DFlash2 drafter | 12gb preset, 64k | 72 / 69 / **162** / 73 | 57/63 |
| uncensored (3060, by name) | upstream Strata + Heretic v3 UD-Q4_K_XL | mmap experts | ~75 / 70 / 128 / 90 | 167/189 (equal to original) |
| helper (P100) | llama.cpp sm_60 FP32 build + Qwen4 Ora 3.5 bpw + multilingual LoRA + MTP + vision | 32k, KV q8 | ~44 / 42 / 54 | 53–55/63 |

Free RAM with main + helper loaded: ~7 GiB idle, 5.0 GiB minimum with two ~80k prompts at once.

**What we tested on 21–24 Dec (v44–v48, report `rapporten/rapport-v44-v48-mistral-qwen-varianten-2026-12-24.md`):** the main model
is now LuceQwen4-35B-Fast on the JetBrains fork (96k). Nothing below replaced it.

| Candidate | short / long / code tok/s | prefill 10k | quality | s/task |
|---|---|---|---|---|
| **LuceQwen4-35B-Fast (main, 3060)** | 85 / 78 / 116 | 2020 | 56/63 | 6.0 |
| qwen4_fast, UD-IQ4_XS + DFlash2 (3060) | 80 / 79 / **173** | 1789 | 52/63 (paired equal) | 6.9 |
| Qwen4 + Cyber-LoRA (llama.cpp, both cards) | 43 / 41 / 53 | 568 | 55/63 | 24.2 |
| Mistral 5 Nano 95B Q3_K, 45.7 GB (both cards + RAM) | 29 / 28 / 27 | 247 | 46/49 (cut short) | 32.0 |
| Mistral 5 Nano GSQ-RCO IQ3_XXS, 37 GB | 29 / 29 / 28 | 405 | not measured | – |

- A smaller Mistral quant was **not** faster with part of the experts in RAM; it only left more RAM free.
- `-b 4096 -ub 4096 -lm none` raised Mistral prefill by 85 % (252 → 466 tok/s). MTP helped code only.
- A cyber-tuned LoRA tied with the main model on our small reverse-engineering set (26/30 each) at about 4× the time (`scripts/re-testen.py`).

**What changed on 21 Dec (v42–v43, report `rapporten/rapport-v42-v43-luce-mtp-2026-12-21.md`):**

- **MTP draft depth does not matter on Strata here.** `--spec 2/3/4` on the JetBrains fork gave 82/78/120/86,
  83/78/113/91 and 79/77/113/88 tok/s (short/long/code/2×): equal within noise. Strata counts the verify token, so the
  default `spec 3` is already Unsloth's recommended draft depth 2. Unsloth's updated MTP head (7 Dec) was already in our
  UD-Q4_K_XL file (same sha256 as the Hub commit).
- **LuceQwen4-35B-Fast** (Lucebox, concise-reasoning finetune of Qwen4-35B-A3B, UD-Q4_K_XL; its PLE shard is
  byte-identical to Unsloth's) on the same RTX 3060 route as our main model, 63 tasks at xhigh:
  **54/63 vs 55/63, paired equal** (−1.6 pt, 95 % CI [−7.4, 4.3]); same tok/s and prefill; **43 % fewer output tokens**
  (42.8k vs 75.3k) and **5.4 s less per task** (8.1 vs 13.5 s, CI [−8.2, −2.6]). Slightly more English leaking into
  Dutch answers (37.6 vs 33.3 per 1000 words, 0 CJK). On llama.cpp over both cards (21 tasks): 18 vs 19/21, −51 % tokens.
  Of all the tricks in the "max tok/s" genre, fewer thinking tokens was the only one that moved our wall-clock time.

**What changed on 18 Dec (v33–v38, report `rapporten/rapport-v33-v38-jetbrains-fork-context-2026-12-18.md`):**

- The JetBrains fork reads prompts 15–42 % faster than upstream Strata with mmap experts, and an agent-style
  conversation (8k start, +2k per turn) waits 26 % less per turn (2.3 vs 3.2 s). Generation +10 % on text, −10 % on code.
  Cost: ~14 GiB less free RAM. Quality paired-equal.
- Context: the fork keeps 16k KV per layer in VRAM and streams the rest from RAM, so more context costs RAM, not VRAM.
  64k → 96k cost nothing extra; 128k left 4.6 GiB free without the helper. Needle tests (word at the start, fact in the
  middle) passed 2/2 at 56k, 87k and 119k tokens, ~1900 tok/s prefill.
- The helper on the P100 *loads* at 64k but crashes on the first request (CUDA pool OOM): measuring load alone is misleading.
- Heretic v3 (uncensored, same unsloth format) is paired-equal to the original.
- JetBrains' 200 tok/s claim is an RTX 4090 capped to 12 GB; on a 3060 the fork + Q3 + DFlash2 gives 177 tok/s on code
  but needs the CPU pool limited (all cores hit 99 °C).
- NVIDIA's NVFP4 checkpoint (46.9 GB) needs Blackwell + vLLM/SGLang: not usable on Ampere/Pascal.

## Earlier results (17–18 Dec, upstream Strata)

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

## Local video: LTX-2.5 on the RTX 3060 (3–22 Dec 2026)

Setup and scripts in `video/`, full report in `rapporten/rapport-video-ltx-2026-12-23.md`. Mostly single runs; image
quality was judged by eye.

| Test | Result |
|---|---|
| LTX-2.3, 768x512, 97 frames, cold | 162 s |
| LTX-2.5 two-stage, same clip and seed | **87 s**, cleaner image |
| LTX-2.5 with everything on the 3060, LLM running on the P100 | 102 s per 4 s clip, LLM at 41–44 tok/s (normally ~47) |
| 20 s vertical film, 5 scenes, 1080x1920, 48 fps | 1192 s |
| 20 s film with SeedVR2 upscaling, 1920x1080 | 3318 s |
| 15-shot episode, 106 s | 1610 s |

- LTX-2.5 22B Q4_K_M peaks at 11.8 GB VRAM. The text encoder runs briefly on the 3060; on the CPU it took twice as long and hit 100 °C.
- Subjects drift after 3–4 chained scenes. Restarting from the photo after two helped.
- SeedVR2 to 720p plus lanczos looked nearly the same as direct 1080p and was 2.6× faster per frame.
- Torch 2.14 breaks on Pascal cards through its Triton overrides; `video/docker/bumblebee_patches` turns them off.

## Contents

- `rapporten/` — full reports v25–v81 and video (Dutch)
- `patches/` — small engine patch (CPU sleeps while waiting for the P100)
- `video/` — ComfyUI setup and scripts for local video
- `resultaten/register-geteste-vlaggen.md` — every flag/setting tried, with outcome
- `scripts/` — the test harness (bash + Python, OpenAI-compatible endpoint) and the paired comparison tool

Scripts assume your own model paths; they are shared as reference, not as a turnkey tool.
Licence: MIT for the scripts, CC BY 4.0 for the measurements and reports.
