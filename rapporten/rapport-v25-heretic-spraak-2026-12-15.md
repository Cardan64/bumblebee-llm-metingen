# Rapport v25 — Qwen4 Heretic v3 (Q4/IQ4_XS/IQ3_S), tensor split en spraak (Whisper + Breeze 2)

Datum: 15-12-2026 (metingen 11:41–±16:30 UTC). Alles lokaal, niets naar een online model.
Ruwe uitvoer: `/var/tmp/v25/` (logs, JSON per config, `temperaturen.csv`, wav's per spraakconfig).
Scripts: `scripts/modellen-vergelijken-v25-heretic-split.sh` (+ `inlezen-meten.py`,
`v25-tts-meten.sh`, `v25-whisper-server.py`, `v25-eerste-byte.py`).

## 1. Kort antwoord

- **Beste Heretic-config: UD-IQ4_XS, `-sm layer -ts 0.50,0.50`** — 56,8 / 53,6 / 69,9 tok/s
  (kort/lang/code), 2 tegelijk 76,1, inlezen 1000 tok/s (8k). Alles op GPU (3060 11,1 + P100 12,4 GB),
  server-RSS ±1,7 GiB, RAM vrij ≥ 23 GiB → "niets in RAM" zoals bij qwen38.
- **Tensor split (`-sm tensor`) is hier slechter**: ±17 % trager schrijven, ±45 % trager inlezen,
  en `-ts` wordt grotendeels genegeerd (P100 krijgt het meeste). NCCL zit niet in de build;
  `-sm row` wordt door deze build niet ondersteund. Bij qwen38 werkte je setup met `-sm layer` + `-ts`.
- **Q4_K_XL (24,7 GB) past alleen krap**: met KV q8_0 + ub 512 + `-ts 0.44,0.56` (P100 15,2/16 GB).
  Snelheid gelijk aan IQ4_XS, maar geen ruimte meer voor Whisper/Breeze.
- **IQ3_S is niet sneller** dan IQ4_XS (51 vs 55 tok/s) en scheelt alleen VRAM (±4 GB).
- **Breeze TTS 2 spreekt geen Nederlands** (alleen Engels/Chinees): NL-tekst teruggelezen door Whisper
  geeft WER 0,80–0,93; Engels WER 0,0. Voor Nederlandse spraak is Breeze dus onbruikbaar.
- Ter vergelijking: huidig hoofdmodel (Strata, 3060 + RAM-experts) 80 / 74 / 120 tok/s.
  Heretic via llama.cpp is ±30 % trager, maar volledig op GPU.

- **Kwaliteit (63 taken):** IQ4_XS 52, IQ3_S 52, Q4_K_XL 53 → gelijk binnen de ruis; live hoofd 56–58.

## 2. Methode

- Runtime: llama.cpp `src-2026-12-07` (Qwen4 + MTP), `--spec-type draft-mtp --spec-draft-n-max 1`,
  2 slots `--kv-unified`, 64k ctx, `-fa on -b 2048 -ub 1024`, KV f16 tenzij vermeld, `--lazy-mode on`
  (n-gram-tabel lazy van NVMe), reasoning-budget 2048, poort 8090. llama-swap stond tijdens de test uit.
- Modellen: `OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF` (UD-Q4_K_XL 24,72 GB,
  UD-IQ4_XS 20,52 GB, GSQ-RCO-IQ3_S 16,61 GB) in `/mnt/nvme/models/qwen4-heretic-v3/`;
  shard 2 identiek aan unsloth (sha256 gecontroleerd → symlink), `sha256sum -c` 3× OK.
- Snelheid: `strata-snelheid-v16.py` (kort / lang / code / 2 verzoeken tegelijk, tok/s schrijven).
  Inlezen: `inlezen-meten.py` (prompt ±8k en ±24k tokens, `timings.prompt_per_second`).
- Kwaliteit: `zwaar-testen.py` (21 taken × 3 runs = 63, zelfde set als v10/hoofd).
- Plaatsing: elke minuut temp/W/VRAM per kaart + RAM vrij + server-RSS (`temperaturen.csv`).
- Spraak: Breeze-TTS-2.cpp (commit 155e608, CUDA sm60+sm86) met GGUF **q4_k** (2,5 GB);
  faster-whisper large-v3-turbo (zelfde model als Hermes). Deel 1: los (RTF, eerste audio, WER via
  Whisper-teruglezen, STT op 60 s NL-radio); deel 2: 3 spraakrondjes (15 s NL → Whisper → LLM max
  120 tok, thinking uit → Breeze eerste audio); deel 3: alles tegelijk onder vollast.

## 3. Snelheid en plaatsing (tok/s: kort / lang / code / 2× samen; inlezen 8k / 24k)

| Config | Schrijven | Inlezen | VRAM 3060 + P100 (GB) | Opmerking |
|---|---|---|---|---|
| **iq4xs layer 50/50** | **56,8 / 53,6 / 69,9 / 76,1** | **1000 / 844** | 11,1 + 12,4 | beste |
| iq4xs layer 45/55 | 54,7 / 52,4 / 68,4 / 74,7 | 932 / 778 | 10,2 + 13,6 | |
| iq4xs layer 40/60 | 55,5 / 52,2 / 67,4 / 73,8 | 884 / 734 | | |
| iq4xs 45/55 KV q8 | 53,7 / 51,9 / 66,8 / 74,3 | 930 / 774 | 9,9 + 13,1 | ±0,7 GB minder |
| iq4xs 45/55 ub 512 | 55,5 / 51,3 / 68,6 / 74,7 | 847 / 706 | 9,7 + 12,6 | inlezen trager |
| iq4xs 45/55 ub 2048 | 54,4 / 52,6 / 68,7 / 75,8 | 925 / 760 | 10,8 + 15,0 | geen winst |
| iq4xs 45/55 n-max 2 | 48,7 / 44,6 / 78,5 / 67,3 | — | | alleen code sneller |
| q4xl layer 44/56, KV q8, ub 512 | 55,2 / 51,7 / 66,8 / 76,6 | 820 / 694 | 10,7 + 15,2 | past net |
| iq3s layer 45/55 | 51,2 / 48,9 / 64,8 / 68,5 | 926 / 773 | 7,9 + 11,6 | |
| iq3s tensor 45/55 | 42,6 / 40,1 / 52,7 / 58,3 | 514 / 450 | 5,9 + 13,6 | |
| iq3s tensor 40/60 | 42,4 / 40,9 / 52,4 / 56,4 | 513 / 450 | 5,9 + 13,6 | `-ts` geen effect |

Mislukt: q4xl met KV f16 (OOM P100, ook layer 40/60); alle `-sm row` (build: "does not support split
buffers"); iq4xs/q4xl `-sm tensor` (OOM, wil 14–17,5 GB op één kaart).
Temperaturen: 3060 max 64 °C, P100 max 79 °C; RAM vrij steeds ≥ 23,4 GiB, server-RSS 1–2,4 GiB.

## 4. Kwaliteit (zware test, 63 taken)

| Config | ZWAAR | s/taak | Fout (van 3) |
|---|---|---|---|
| iq4xs layer 50/50 | **52/63** | 10,4 | valkuil 3, re-g 3, re-f 2, sorteren 1, code-romeins 1, code-duur 1 |
| iq3s layer 45/55 | **52/63** | 11,6 | valkuil 3, re-g 3, re-f 3, sorteren 1, json-mail 1 |
| q4xl layer 44/56 (KV q8) | **53/63** | 10,7 | valkuil 3, re-g 3, re-f 1, sorteren 1, json-mail 1, code-palindroom 1 |
| (ref) hoofd Strata xhigh | 56–58/63 | 13,4–14,7 | v24f / 11-12 |
| (ref) qwen4 Q4_K_M llama.cpp | 51/63 | — | v10 |

Let op: llama.cpp kent geen `reasoning_effort`; hier thinking aan met budget 2048 (hoofd draait xhigh).
De drie quants (52–53) zijn gelijk binnen de ruis (±2). Heretic kost geen meetbare intelligentie
t.o.v. de gewone Q4_K_M (51), maar blijft ±4 onder het live hoofd.
Temperaturen zware fase: 3060 en P100 beide max 74 °C; RAM vrij min. 18,8 GiB (page-cache), swap stabiel.

## 5. Spraak: Whisper + Breeze 2 naast het LLM

RTF = keer sneller dan realtime. "Rondje" = 15 s NL-spraak tot eerste hoorbare audio.

| Opzet | Breeze los (cfg1/cfg3) | Whisper los | Rondje | LLM onder vollast | TTS / STT onder vollast | VRAM |
|---|---|---|---|---|---|---|
| alleen spraak, beide 3060 | 2,90× / 2,48× | 36,5× (fp16) | — | — | — | 5,0 GB |
| iq3s + Breeze 3060 + Whisper P100 fp32 | 2,88× / 2,48× | 20,1× | ±2,6–3,2 s* | 27 / 27 / 37 / 38 | 2,41× / 12,4× | 10,9 + 15,6 |
| iq3s + Breeze P100 + Whisper 3060 fp16 | 1,81× / 1,41× | 36,5× | 1,8–2,3 s | 16 / 15 / 20 / 25 | 1,21× / 33,6× | 10,1 + 14,6 |
| iq4xs (q8 KV, ub512, 35/65) + Breeze 3060 + Whisper CPU | 2,88× | 5,1× (CPU int8) | 5,0–5,9 s | 42 / 40 / 51 / 49 | 2,30× / 4,3× | 10,7 + 14,3 |
| iq4xs 50/50 + Breeze P100 + Whisper CPU | 1,82× | ±5× | 5,2–6,0 s | 17,5 / 17 / 23 / 28 | 1,19× / 4,5× | |

\* eerste-audio-meting in deze run was nog fout (0 ms, headers i.p.v. audio); STT + LLM wel juist.

**Herhaling met juiste eerste-audio-meting (13:32, `/var/tmp/v25/tts-1332`):**
iq3s 45/55 + Breeze 3060 + Whisper P100 fp32 → eerste audio 59–86 ms, rondjes **2,98 / 2,69 / 2,10 s**
(STT 0,8–0,9 s + LLM 1,2–2,1 s + TTS 0,07 s). Onder vollast LLM 31,7 / 27,1 / 35,8 / 36,8, TTS 2,41×,
STT 12,3×. VRAM 10,9 + 15,6 GB, temperatuur max 3060 69 °C.
**iq4xs (35/65, KV q8, 32k) + Whisper op P100 past niet**: Whisper fp32 OOM (P100 al 13,5 GB).
→ Alleen met **IQ3_S** past het hele pakket (LLM + Breeze + Whisper) volledig op de GPU's.

Conclusies spraak:
- **Breeze op de P100 is slecht**: TTS nauwelijks realtime (1,2×) en het LLM zakt naar 16–17 tok/s.
- **Breeze op de 3060** blijft ruim realtime (2,3–2,9×), eerste audio ±60–200 ms.
- **Whisper op de GPU** maakt het rondje ±3 s sneller dan op CPU (STT 0,5–0,9 s i.p.v. ±4 s).
- Onder vollast (LLM + TTS + STT tegelijk) zakt het LLM altijd fors; in echt gebruik wisselen ze af.
- **Nederlands:** Breeze leest NL-tekst met Engelse uitspraak (luister zelf: wav's in
  `/var/tmp/v25/tts-1225/*-spraak-*/`). Voor NL-spraak is een andere TTS nodig (bv. Piper NL).

## 6. Advies (ter bespreking, niets live gezet)

1. **Hoofdmodel niet vervangen.** Strata-hoofd blijft sneller (80/74/120) en slimmer (56–58/63).
   Heretic is alleen interessant als "uncensored zonder RAM-gebruik" (bv. naast `cyber-q4` voor RE/PS4).
2. **Als Heretic in llama-swap komt:** IQ4_XS `-sm layer -ts 0.50,0.50`, KV f16, ub 1024, 64k, 2 slots
   (52/63, 57/54/70 tok/s). Q4_K_XL levert +1 punt maar vult de P100 tot 15,2 GB — niet de moeite.
3. **Tensor split niet gebruiken** met deze build (geen NCCL, geen row): altijd slechter dan layer.
4. **Spraak:** Breeze spreekt geen Nederlands → voor Hermes-spraak in het NL niet geschikt. Wil je toch
   een spraakpakket naast een LLM op de GPU's, dan: IQ3_S (45/55) + TTS op 3060 + Whisper fp32 op P100
   (±2–3 s tot eerste audio). Voorstel volgende test: NL-TTS (Piper `nl_NL`, CPU, licht) i.p.v. Breeze.
5. Opruimen (pas na jouw akkoord): Breeze-model + build (±3 GB), en de Heretic-quants die je niet kiest.

## 7. Wat er op schijf is bijgekomen

- `/mnt/nvme/models/qwen4-heretic-v3/` (3 quants, 58 GB echt op schijf; shard 2 = symlink naar unsloth).
- `/mnt/nvme/models/breeze-tts-2/` (q4_k 2,5 GB + ref_voice.wav; q8 verwijderd).
- `/mnt/nvme/src/breeze-tts-cpp` (build-cuda), `/mnt/nvme/whisper/` (venv + modellen + testaudio).
- Niets aan llama-swap-config, Hermes of systemd gewijzigd; llama-swap na de test weer gestart.
