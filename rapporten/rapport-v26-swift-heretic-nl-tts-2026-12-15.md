# Rapport v26 — Swift-Qwen4 Heretic in Strata (eis ≥ 56/63) + Nederlandse TTS (Piper, Pocket, Chatterbox)

Datum: 15-12-2026 (13:50–14:40 UTC). Alles lokaal. Ruwe uitvoer: `/var/tmp/v26/` (`voortgang.log` met
temp/W/VRAM/RAM per minuut, `llm/`, `tts/<engine-stem>/zin1..5.wav` om te beluisteren).
Scripts: `scripts/v26-swift-en-spraak.sh`, `scripts/v26-nl-tts-meten.py`.

## 1. Kort antwoord

- **Swift-Qwen4-35B-A3B Uncensored Heretic (UD-Q4_K_XL) haalt de eis: ZWAAR 56/63** (xhigh), en is
  **sneller per taak (12,3 s vs hoofd 13,4–14,7 s)** omdat Swift korter nadenkt.
- **Snelheid warm, zelfde live-profiel (3060, mmap-experts, 64k, 2 slots, KV int8, MTP):
  80,3 / 76,0 / 134,8 tok/s, 2 tegelijk 99,2** — gelijk aan of beter dan het live hoofd
  (hermeting 11-12: 79,7 / 73,5 / 119,5 / 88,3). VRAM 3060 11,1 GB, P100 vrij, RAM vrij ±22 GiB, 3060 max 81 °C.
- Heretic = uncensored (jouw voorkeur), 0 experts aangeraakt; MMLU volgens maker −0,25 pt (niet significant).
- **Beste NL-TTS voor jouw setup: Pocket TTS NL (Kyutai) op CPU** — klinkt natuurlijk, ±5× realtime,
  eerste audio ±100 ms, geen VRAM. **Piper NL** is de lichte terugval (±52× realtime, robotischer).
- **Chatterbox niet gemeten**: start faalt op zijn ingebouwde audio-watermerk-module (perth); de fix
  (pakket in de test-venv) is door de veiligheidscontrole tegengehouden → vanavond samen beslissen.

## 2. Swift-Heretic: methode en resultaten

- Bron: `OS-Software/Swift-Qwen4-35B-A3B-Uncensored-Heretic-GGUF` (basis `ukisai/Swift-Qwen4-35B-A3B`,
  "54 % minder denktokens, beter dan basis op coding/agentic"). Alleen shard 1 (24,7 GB) gedownload;
  shard 2 (n-gram/PLE) is volgens de maker ongewijzigd → de bestaande unsloth-shard gebruikt.
- Voorbereid met Strata's eigen tools (`qwen4_split_gguf.py` → `trunk40.gguf`, `iq_pack.py --compat-bf16`
  → `/mnt/nvme/packs/swift-heretic-ud-q4_k_xl`), ±3 min. Swift's eigen MTP-laag kon niet omgezet worden
  ("gate experts are 13, not Q8_0") → het bestaande MTP-drafter + NL-draft-vocab van het hoofd gebruikt
  (drafts worden geverifieerd, uitvoer blijft die van Swift).
- Profiel = kopie van live `strata-qwen4-3060-mmap.json` met alleen de pack/trunk-paden anders
  (`/var/tmp/v26/strata-swift-3060-mmap.json`), poort 8092, `STRATA_BATCH_MTP=1`.

| Meting | Swift-Heretic | Live hoofd (ref) |
|---|---|---|
| kort / lang / code (warm) | **80,3 / 76,0 / 134,8** | 79,7 / 73,5 / 119,5 (11-12) |
| 2 tegelijk samen | **99,2** | 88,3 (11-12) |
| eerste (koude) meting | 47,9 / 64,0 / 112,2 / 94,5 | — |
| ZWAAR (63, xhigh) | **56/63**, 12,3 s/taak | 57/63 13,8 s (11-12), 58/63 13,4 s (v24f) |
| VRAM / RAM vrij | 11,1 GB (3060) / ±22 GiB | 11,1 GB / ±21 GiB |

Fouten Swift (van 3): valkuil 2, re-g 2, json-mail 2, code-romeins 1. Beter dan hoofd op re-f (3/3) en sorteren (3/3).
De zware test is één run van 3×21; verschil 56 vs 57–58 valt binnen de ruis (±2).

## 3. Nederlandse TTS (5 NL-zinnen, Whisper large-v3-turbo leest terug → WER; lagere WER = verstaanbaarder)

| Engine / stem | Waar | RTF | Eerste audio | WER gem. | Opmerking |
|---|---|---|---|---|---|
| Piper `nl_NL-pim-medium` | CPU | 53,9× | ±125 ms (per zin) | 0,068 | licht (60 MB), vlak |
| Piper `nl_NL-ronnie-medium` | CPU | 54,1× | | 0,075 | |
| Piper `nl_BE-nathalie-medium` | CPU | 51,7× | | 0,092 | Vlaams |
| Piper `nl_NL-mls-medium` | CPU | 51,9× | | 0,153 | |
| **Pocket NL `vera`** | CPU | 5,0× | ±95 ms | **0,058** | natuurlijk, 220 MB, stem klonen mogelijk |
| Pocket NL `anna` | CPU | 5,0× | ±100 ms | 0,063 | |
| Pocket NL `daan` | CPU | 4,9× | ±100 ms | 0,065 | |
| Pocket NL-24l `daan`/`anna` | CPU | 1,6× | ±320 ms | 0,08–0,12 | groter, niet beter |
| Chatterbox Multilingual | P100 | — | — | — | start faalt (watermerk-module) |

WER-restfouten zijn vooral getallen/Engelse woorden ("200 gigabyte" → "gigabieten").
**Naast Swift onder last** (LLM-meter + Pocket tegelijk): Pocket 3,8× realtime (WER 0,083), LLM 72 / 62 / 112 / 98
(kort/lang/code/2×) → Pocket op CPU kost het LLM weinig. Pocket gebruikt geen GPU, dus `hulp` op de P100 blijft staan.

## 4. Advies (ter bespreking; niets live gewijzigd)

1. **Swift-Heretic als nieuw hoofd** voorstellen: zelfde snelheid of sneller, 56/63 (eis gehaald), kortere
   denktijd, uncensored. Stap: llama-swap-model `swift-heretic` naast `qwen4-strata` (terugval blijft),
   eerst een week naast elkaar. Daarna eventueel zware test herhalen (2e run) voor zekerheid.
2. **Spraak:** Pocket TTS NL (stem `vera` of `daan`) op CPU als Hermes-TTS; Whisper blijft op CPU-terugval
   of P100. Je kunt ook je eigen stem/voorkeurstem klonen (gated model, HF-akkoord nodig).
3. **Strata 0.2.31** (14-12) is uit (wij: 0.2.29): nieuwe "main route" (experts in RAM) zou 1K+ context en
   prompt-inlezen ±2× sneller maken (cijfers maker, op RTX 5070; 3060/P100 niet genoemd). Update = live-wijziging
   → alleen na akkoord, met terugval.
4. Chatterbox: alleen verder als je hem wilt (heeft een onhoorbaar watermerk in elke audio; GPU nodig).
5. Opruimen na keuze (akkoord): Heretic-v3-quants (58 GB), Breeze (±3 GB), Pocket-24l, Chatterbox-venv.

Bronnen onderzoek: HF `OS-Software/Swift-Qwen4-35B-A3B-Uncensored-Heretic-GGUF`, `ukisai/Swift-Qwen4-35B-A3B`,
`kyutai/pocket-tts-without-voice-cloning` (languages/dutch), `rhasspy/piper-voices`,
github.com/Niko1221/Strata/releases (0.2.30/0.2.31).
