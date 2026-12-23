# Rapport video — LTX-2.3 en LTX-2.5 op een RTX 3060 12 GB naast een Tesla P100 (3 t/m 22-12-2026)

Vraag: kan een thuisserver met een 12 GB-kaart lokaal bruikbare video maken, terwijl een taalmodel op de tweede kaart
blijft werken? Antwoord: ja. Een clip van 4-5 s kost 1,5 tot 3 minuten, een film van 20 s ongeveer 20 minuten.

**Lees de tijden als richtgetallen.** Bijna elke meting is één run. Beeldkwaliteit is met het oog beoordeeld op losse
beelden, zonder score of blinde vergelijking.

## Opstelling
| Onderdeel | Keuze |
|---|---|
| Hardware | i5-11600K, 30 GiB RAM, RTX 3060 12 GB (170 W), Tesla P100 16 GB |
| Software | ComfyUI v0.47.1, torch 2.14.1+cu126 (bevat sm_60 én sm_86), ComfyUI-GGUF `6ea2651` met patch voor LTX-2.5 |
| Videomodel | LTX-2.5 22B distilled Q4_K_M (13,6 GB); eerder LTX-2.3 22B distilled Q4_K_M (14,3 GB) |
| Tekst-encoder 2.5 | Gemma 4 12B met LTX-projectie, zelf omgezet naar scaled fp8 (15,4 GB, relatieve fout 2,65 % per laag) |
| Opschalen | latent x2-upscaler van LTX; SeedVR2 3B int8 voor de scherpe variant |
| Tussenbeelden | FILM fp16, van 24 naar 48 beelden/s |
| Container | geheugengrens 22 GB, `--reserve-vram 1.2`, `--offline`, poort alleen op 127.0.0.1 |

Bestanden: `video/docker/`. Scripts: `video/`.

## Test 1 — LTX-2.3 tegen LTX-2.5 (20-12)
Foto van een hond, 768x512, 97 beelden, seed 42, koude start inclusief laden, tekst-encoder op de P100.

| Variant | Tijd | Beeld |
|---|---|---|
| LTX-2.3, 8 stappen | 162 s | kop vervormt aan het eind |
| LTX-2.5, één fase | 126 s | schoon |
| LTX-2.5, twee fasen (384x256, x2, 3 stappen) | **87 s** | schoon, volgt de prompt beter |

Maximaal 11,8 GB op de 3060 (78 °C) en 14,5 GB op de P100.

## Test 2 — video naast een taalmodel (20-12)
Het taalmodel blijft op de P100, dus alles van LTX moet op de 3060.

| Tekst-encoder | Tijd per clip van 4 s | Opmerking |
|---|---|---|
| op de CPU | 204 s | CPU ongeveer een minuut op 100 °C: afgewezen |
| kort op de 3060, daarna weggeschoven | **102 s** | gekozen; minimaal 7 GiB RAM vrij |

Het taalmodel haalde tijdens het renderen 41-44 tokens/s, normaal ongeveer 47.

## Test 3 — films van meerdere scènes (20-12)
Elke scène krijgt de laatste 17 beelden van de vorige als gids; die overlap wordt er daarna afgeknipt.

| Onderdeel | Tijd |
|---|---|
| Scène van 5 s, 576x1024 | 135-156 s |
| FILM naar 48 beelden/s | 27 s per scène |
| Refine-Details-LoRA | 367 s per scène, kleine winst |
| SeedVR2 rechtstreeks naar 1080p | 9,4 s per beeld, OOM bij 121 beelden |
| SeedVR2 naar 720p, daarna lanczos | 3,6 s per beeld, op het oog bijna gelijk aan 1080p |
| Film van 20 s, 1080x1920 (5 scènes) | 1192 s |
| Film van 20 s met SeedVR2, 1920x1080 (5 scènes) | 3318 s |

- **Verloop:** na 3-4 vervolgscènes veranderde de hond zichtbaar. Na twee vervolgscènes opnieuw vanaf de foto beginnen hielp.
- **OOM bij SeedVR2:** opgelost met stukken van 49 beelden en `VAEDecodeTiled`.
- **Geluid:** LTX leverde ongeveer -48 dB; na `loudnorm` -13,3 LUFS.

## Test 4 — effect-LoRA's (20-12)
Beeld naar video, 4 s, seed 4242, drie startbeelden, 96-135 s per clip.

| Startbeeld | Beste op het oog | Waarom |
|---|---|---|
| Waterval, liggend | Cinemagraph (1,1) | beeld staat vast, alleen water en mist bewegen |
| Kat bij haard, vierkant | Cinemagraph (1,1) | alleen de vlammen bewegen; zonder LoRA zoomt de camera |
| Lopende vrouw op strand, staand | Slow motion 2x | rustig; Cinemagraph houdt een lopend persoon niet stil |

- Slow motion 5x gaf bij een landschap nauwelijks verschil.
- De slowmotion-LoRA in fase 2 gaf 4 van de 4 keer OOM. Alleen in fase 1: nog 1 op 6. Met ComfyUI `/free` vooraf: 2 van 2 goed.

## Test 5 — hele aflevering uit een shotlijst (22-12)
1024x576 per shot, maximaal 5 s, daarna een ruwe montage op 720p.

| Film | Shots | Lengte | Totale tijd |
|---|---|---|---|
| Proef 1 | 10 | 51 s | 1559 s |
| Proef 2 | 15 | 106 s | 1610 s |

- Een gewoon LTX-shot kostte 133-172 s, één shot met SeedVR2 534 s, een foto met inzoom 3-8 s.
- Proef 1 maximaal: 3060 85 °C en 11,8 GB, CPU 93 °C, 5,2 GiB RAM vrij. Geen OOM.
- Vervolgshots en een shot met een vos lukten goed. "Iemand soldeert" en "de robot doet de lamp uit" volgden de prompt niet.

## Wat niet werkte
- **Torch 2.14 op de P100:** vervangt bewerkingen door Triton-kernels, die geen sm_60 kennen en een C-compiler willen.
  `bumblebee_patches` zet dat uit.
- **DisTorch2 (ComfyUI-MultiGPU):** importfout met ComfyUI v0.47.1.
- **MultiGPU-loader voor LTX-2.3 op de 3060:** OOM; de gewone GGUF-loader met `--reserve-vram 1.2` werkte wel.
- **Wan 2.2 TI2V-5B** (704x1280, 20 stappen): na 10 minuten nog niet klaar, afgebroken.
- **ffmpeg op alle kernen:** CPU 94-100 °C. Met vier kernen (`taskset`, `nice`) maximaal 89 °C.
- **ffmpeg `-shortest` met `apad`:** geluid liep uit (54 in plaats van 50,6 s).
- **ffmpeg 8.0.1, `atempo` boven 1 samen met `apad`:** blokkeert; tempo in een aparte stap werkt.

## Niet getest
INT8-versie van LTX-2.5, shots langer dan 5 s op 1024x576, een render langer dan een uur, de Ingredients-LoRA voor
een vast personage, en herhaalde runs voor de spreiding.
