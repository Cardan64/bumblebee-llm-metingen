# Rapport v80–v81: Agnes 3.1 Flash en Agent-Venus-35BA3B op een RTX 3060 + Tesla P100 (1 januari 2027)

Vraag: is een van deze twee afgeleiden van Qwen4-35B-A3B beter dan ons hoofdmodel (RTX 3060) of hulpmodel (Tesla P100)?
Opstelling: i5-11600K, 30 GiB RAM, RTX 3060 12 GB, Tesla P100 16 GB (PCIe x4, 200 W), driver 580, Linux. Engine: llama.cpp `7b6f97fc`, voor de P100 met eigen sm_60-aanpassingen.

## Conclusie

- **Agnes 3.1 Flash valt af**, zowel sterk samengeperst op de P100 als in Q4_K_M op beide kaarten: 46/63, ons hoofdmodel is aantoonbaar beter. Gereedschap (21/21) en mail sorteren (20/20) gingen met Q4_K_M wel goed.
- **Agent-Venus in IQ3_XXS valt voor ons af op Nederlands.** Het is even snel als Swift-Qwen4 in dezelfde maat, maar mengt Engels en Duits door de tekst en verzint woorden.
- **Onze taalmeting telde verkeerd.** `nl-lek-testen.py` rekende "is", "in" en "of" als Engels. Zie "Correctie" onderaan; dat raakt ook eerdere rapporten.

## Snelheid en warmte

tok/s, warm, context 32k, KV q8_0, één verzoek tegelijk.

| Model | Kaart | kort / lang / code | inlezen 10k / 20k | P100 max | CPU max |
|---|---|---|---|---|---|
| Agnes NanoPlus (14,8 GB), zonder MTP | P100 | 35,8 / 35,6 / 33,8 | 454 / 371 | 80 °C | 63 °C |
| Swift IQ3_XXS, zelfde nacht, zonder MTP | P100 | 41,3 / 41,0 / 38,7 | 467 / 422 | 80 °C | 63 °C |
| Agnes Q4_K_M (37,7 GB met n-gram-tabel), MTP n-max 2 | 3060 + P100 | 43,0 / 38,7 / 68,5 | 647 / 592 | 80 °C | 67 °C |
| **Venus IQ3_XXS** (15,5 GB), zonder MTP | P100 | 40,8 / 40,9 / 38,6 | 462 / 426 | 80 °C | 64 °C |
| Swift IQ3_XXS, zelfde ochtend, zonder MTP | P100 | 41,2 / 40,9 / 38,9 | 465 / 424 | 80 °C | 63 °C |

Venus met MTP (n-max 1) haalde in een korte proef van twee antwoorden 56–57 tok/s, met 86–88 % geaccepteerde tokens. VRAM: Venus 14,4 GB, met MTP 15,1 GB.

## Kwaliteit

`scripts/zwaar-testen.py`, denkstand xhigh, T 0,6; gepaard vergeleken met `scripts/Vergelijk.ts` (procentpunt, 95 %-BI).

| Model | goed | s per taak | Gepaard | Oordeel |
|---|---|---|---|---|
| Agnes NanoPlus | 46/63 | 51,8 | tegen hoofdmodel −13,5 [−25,9; −1,1] | hoofdmodel beter |
| Agnes Q4_K_M | 46/63 | 26,1 | tegen hoofdmodel −13,5 [−24,4; −2,6] | hoofdmodel beter |
| Agnes Q4_K_M | 46/63 | 26,1 | tegen Muse Glimmer high −24,6 [−40,5; −8,7] | Muse beter |
| Venus IQ3_XXS | 14/21 (één ronde) | 46,5 | tegen Swift (17/21) −14,3 [−40,4; 11,9] | verschil niet aangetoond |

- Hoofdmodel = LuceQwen4-35B-Fast UD-Q4_K_XL op de JetBrains-fork van Strata, 109/126 (29 december).
- Venus is maar één ronde getest; dat zegt weinig. Twee taken liepen vast op de grens van 8.000 tokens zonder antwoord.
- **Niet getest bij Venus:** gereedschap gebruiken, waar het model voor gemaakt is, en mail. Ook niet op Project Neo.

## Nederlands

Twaalf opdrachten, twee rondes, dezelfde seeds, met MTP. Nieuwe telling in `scripts/nl-teksten.py`, alle teksten staan in `resultaten/`.

| Model | Engelse woorden per 1.000 | Chinese tekens | woorden | zonder antwoord |
|---|---|---|---|---|
| Swift IQ3_XXS | **1,4** (8) | 7 | 5.604 | 0 van 24 |
| Venus IQ3_XXS | **17,4** (62) | 14 | 3.563 | 1 van 24 |

De telling kent alleen een vaste lijst met veelvoorkomende woorden en mist er dus een aantal, bij beide modellen. Gelezen voorbeelden van Venus:

- "weddenken jullie van herte welkom om voorbij te komen"
- "Verwijder de Fremdkörper uit de band en check de binnenkant op een second gate."
- "Met de meeste attention schrijf ik over een bezorging"
- "eenmalige angsten" en "dagelijkse bearbeiding"

Ook inhoudelijk ging het mis: bij het plakken van een fietsband moest er zeep op de lap in plaats van lijm. Swift maakt ook fouten ("During de werkzaamheden", "Je internetprovider bringingt internet binnen"), maar duidelijk minder.
De maker noemt Engels en Chinees als talen. Deze uitslag geldt voor deze 3-bitsversie; of de originele Venus beter Nederlands schrijft, is niet gemeten.

## Venus op Project Neo: niet geprobeerd

Alleen de bestandskop is vergeleken. Het bestand heeft dezelfde 911 tensors als Swift IQ3_XXS, waarvan 47 met een ander type. Drie expert-matrices (`blk.24.ffn_down_exps`, `blk.29.ffn_gate_exps`, `blk.29.ffn_up_exps`) zijn `Q1_0`.
Dat type staat niet in de typelijst van Neo 1.2.0. Wie het wil proberen, moet die drie eerst omzetten.

## Correctie op eerdere rapporten

`scripts/nl-lek-testen.py` telt Engelse woorden in Nederlandse tekst, maar de lijst bevat ook "is", "in", "of", "as", "at", "on", "have" en "be". De eerste drie zijn gewone Nederlandse woorden en maken het grootste deel van de telling uit.
In de Swift-uitslag van vandaag waren van de bewaarde treffers maar twee woorden echt Engels. Dezelfde Swift scoort met de oude telling 28,9 per 1.000 en met de nieuwe 1,4 (andere antwoorden, zelfde opdrachten).

**De cijfers "Engelse woorden per 1.000" in de rapporten tot en met v70 zijn dus niet bruikbaar**, ook niet om modellen onderling te vergelijken. Dat geldt onder meer voor "Luce 37,6 tegen 33,3". De tellingen van Chinese tekens, snelheid en taken zijn niet geraakt.
De oude antwoorden zijn niet bewaard en kunnen niet opnieuw geteld worden.

## Bestanden

| Bestand | Bron | sha256 (begin) |
|---|---|---|
| Agnes NanoPlus | `IsValorum/Agnes-3.1-Flash-VAL-APEX-NanoPlus-V3-GGUF` @ `f9544293` | `ac58cd05` |
| Agnes Q4_K_M | `analogalok/Agnes-3.1-Flash-GGUF` @ `a6685e49` | `943c4a7a` |
| Venus IQ3_XXS | `lavendercomputing/Agent-Venus-35BA3B-GSQ-RCO-GGUF` @ `995e9354` | `616cda28` |
| n-gram-tabel BF16 (Venus en Swift, v81) | `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` | `7acac59c` (opgave; volgens de maker van het Venus-bestand gelijk aan die van Venus) |

Vlaggen P100: `-lm mmap -lzm on -ot per_layer_token_embd=CPU,token_embd.weight=CPU -c 32768 -ngl 99 -fa on -ctk q8_0 -ctv q8_0 -b 2048 -ub 512 --jinja --parallel 1`, MTP: `--spec-type draft-mtp --spec-draft-n-max 1`.
Agnes Q4_K_M: daarbij `-sm layer -ts 0.42,0.58` en `--spec-draft-n-max 2`.
