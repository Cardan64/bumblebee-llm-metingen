# Rapport v33–v38 (18-12-2026): Heretic v3, JetBrains Strata-fork, leessnelheid en contextgrens

Hardware: RTX 3060 12 GB (hoofdmodel), Tesla P100 16 GB (hulpmodel), i5-11600K, 30 GiB RAM, driver 580 (CUDA 13.0).
Model hoofd: Qwen4-35B-A3B unsloth UD-Q4_K_XL. Methode zoals in de README (warm, 63-takentest, gepaard 95%-BI, noodstop).

## Opstelling nu (18-12, na deze ronde)

| Rol | Engine / model | Instellingen | Snelheid (kort/lang/code/2×) | Kwaliteit |
|---|---|---|---|---|
| hoofd (3060) | JetBrains Strata-fork `junie-0385cd90c` + UD-Q4_K_XL + eigen MTP-kop | `--preset 12gb`, **96k**, 2 slots, KV int8, 16k KV in VRAM (rest RAM), CPU-pool kernen 1-3 zonder spin | 82 / 79 / 115 / 89 tok/s, inlezen ±2000 tok/s | 58/63 (gelijk aan upstream-Strata) |
| code-snel (3060, op naam) | zelfde fork + UD-Q4_K_XL + DFlash2-drafter | 12gb-preset, 64k | 72 / 69 / **162** / 73 | 57/63 |
| uncensored (3060, op naam) | upstream Strata + Heretic v3 UD-Q4_K_XL | mmap-experts | ±75 / 70 / 128 / 90 | 167/189 (gelijk aan origineel) |
| hulp (P100) | llama.cpp (eigen sm_60-FP32-build) + Qwen4 Ora 3.5 bpw + meertalige LoRA + MTP + vision | 32k, KV q8 | ±44 / 42 / 54 | 53–55/63 |

RAM vrij met hoofd + hulp geladen: ±7 GiB in rust, min. 5,0 GiB bij twee prompts van ±80k tegelijk (norm ≥ 4 GiB).

## v33 — Heretic v3 (uncensored van exact het origineel)
Zelfde unsloth-formaat; experts en MTP-tensors bit-identiek, 44 2D-tensors gewijzigd.
Snelheid gelijk aan origineel (±74–78 / 70 / 128 / 90). Zwaar 58/56/53 = 167/189 vs origineel 229/252; gepaard +2,5 pt voor origineel, BI [-2,0; 7,0] = **GELIJK**. Heretic denkt korter (1,9 s/taak sneller). NL-lek 28,9/1000 Engels (origineel 33). → tweede keus uncensored.

## v34 — JetBrains-fork + UD-Q3_K_XL + DFlash2
Aanleiding: JetBrains-blog "Qwen4-35B-A3B on a 12 GB GPU". Hun 200 tok/s is een RTX 4090 begrensd op 12 GB; geen 3060 getest.
- Met alle CPU-kernen: noodstop CPU 99 °C na 25/63 taken. Met kernen 1-3 zonder spin: stabiel.
- 75 / 73 / **177** / 85 tok/s, inlezen ±2150 tok/s. Zwaar 54/63 vs upstream 55–60; gepaard GELIJK (BI [-12,0; 2,5]), maar tegen alle 4 basisruns negatief.
- 3060 83 °C, RAM vrij 10 GiB (upstream ±22). → niet als hoofd; code +38 %.

## v35 — eigen Q4-model op de fork
| | upstream Strata (mmap) | fork + DFlash2 | fork + MTP |
|---|---|---|---|
| kort/lang/code | 73–77 / 71–72 / 128 | 72 / 69 / 162 | 82 / 79 / 115 |
| 2-tegelijk | 89–91 | 73 | 89 |
| zwaar | 55–60/63 | 57/63 | 58/63 |
| max 3060 / CPU | 78 / 82–88 °C | 78 / 82 °C | 83 / 88 °C |
| RAM vrij | ±22 GiB | 5,8 GiB | 6,1 GiB |
Beide fork-varianten gepaard GELIJK in kwaliteit. Q4+DFlash2 wint van Q3+DFlash2 als code-model.

## v36 — leessnelheid zoals een agent werkt
`scripts/prefill-agent.py`: nieuwe prompts 5k–40k (2×) en een gesprek (start 8k, 8 beurten van +2k met prefix-cache).
| tok/s | 5k | 10k | 20k | 40k | gesprek, s per beurt |
|---|---|---|---|---|---|
| upstream Strata (mmap) | 1393 | 1760 | 1429 | 1738 | 3,2 |
| fork + MTP | 1740 | 2024 | 2032 | 2008 | **2,3** |
Fork leest 15–42 % sneller, het agentgesprek wacht 26 % korter, en de uitslag is stabieler (upstream wisselt door mmap-experts via file-cache). Prijs: ±14 GiB minder RAM vrij. → hoofd = fork + MTP (proef sinds 18-12).

## v37/v38 — contextgrens
`scripts/lange-prompt.py`: één prompt van (ctx − 6k) tokens, geheim woord vooraan + feit in het midden, beide terugvragen.
| hoofd (fork+MTP, 2 slots) | prompt | inlezen | goed | RAM vrij min | 3060 |
|---|---|---|---|---|---|
| 64k | 56,5k | 28,9 s (1956 tok/s) | 2/2 | 6,9 GiB | 68 °C |
| 96k | 87,3k | 45,4 s (1924 tok/s) | 2/2 | 6,9 GiB | 68 °C |
| 128k | 118,7k | 63,3 s (1875 tok/s) | 2/2 | 4,6 GiB (zonder hulp) | 73 °C |
- De fork houdt 16k KV per laag in VRAM en streamt de rest uit RAM: meer context kost RAM, geen VRAM. 96k kost niets extra t.o.v. 64k; 128k zakt met hulp erbij onder 4 GiB → **96k live**.
- Live controle met hulp geladen: twee prompts ±80k tegelijk, beide 2/2 goed, RAM vrij min 5,0 GiB.
- Hulp (P100) op 64k: laadt (15,1–15,9 van 16 GB in vier varianten), maar crasht bij het eerste verzoek (CUDA-pool OOM). **Alleen laden meten is misleidend.** Hulp blijft 32k; agent-taken die ≥ 64k eisen gaan naar hoofd.

## Overig
- NVIDIA Qwen4-35B-A3B-NVFP4 (46,9 GB, BF16-scores): alleen Blackwell, vLLM/SGLang → niet bruikbaar op Ampere/Pascal of met 30 GiB RAM.
- Resizable BAR staat uit (nodig voor de P100); niet gemeten.

## Lessen
1. Een fork met dezelfde engine-versie kan de inleessnelheid meer verbeteren dan de generatiesnelheid; voor agents telt inlezen het zwaarst.
2. CPU-pool op 3 kernen zonder spin is op een 6-kerner verplicht bij lange runs (anders 99 °C).
3. Test context altijd met een echte lange prompt en een terugvraag, niet alleen met laden.
