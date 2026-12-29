# Rapport v69–v70: Muse Glimmer 30B en strata-relic op een RTX 3060 12 GB (29 december 2026)

Vraag: kan een ander model of een andere engine ons hoofdmodel op de RTX 3060 verslaan, in snelheid of in kwaliteit?
Opstelling: i5-11600K (limiet 65 W), 30 GiB RAM op 2133 MT/s, RTX 3060 12 GB in PCIe 4.0 x16, driver 580, Linux. Het hulpmodel op de Tesla P100 bleef aan.

## Conclusie

- **Muse Glimmer 1.5 30B op HDLab Lightning is het slimste model dat we op deze kaart hebben gemeten:** 123 van 126 taken goed tegen 109 voor het hoofdmodel. Het schrijft Nederlands wel 3× zo traag en doet 2,7× zo lang over een taak. We gebruiken het als aparte keuze voor moeilijke code.
- **strata-relic haalt meer tok/s, maar is per taak niet aantoonbaar sneller.** Het model schrijft 65 % meer tokens per taak. Kwaliteit gelijk.
- **Een drafter werkt alleen in de taal waarvoor hij getraind is.** Dezelfde drafter gaf op code 9× snelheid en op Nederlands vrijwel niets.

## Uitslagen

Snelheid in tok/s, warm. Taken: `scripts/zwaar-testen.py`, 21 taken × 3, twee rondes, code controleert het antwoord.

| Opstelling | Nederlands | code | 2 samen | inlezen 10k | goed (126) | s per taak | tokens per taak |
|---|---|---|---|---|---|---|---|
| **Hoofdmodel:** LuceQwen4-35B-Fast, JetBrains-fork van Strata, MTP, 96k | 79–84 | 116 | 90 | ±2.000 | 109 | 7,8 | 612 |
| **Muse**, effort high, 58k | 25–28 | 183 | 47–51 | ±1.050 | **123** | 20,8 | 1.395 |
| Muse, effort low, 58k | idem | idem | idem | idem | 113 | **5,6** | 361 |
| **strata-relic**, koele stand, 65k | 88–99 | 200–203 | 88–89 | ±1.650 | 114 | 7,1 | 1.011 |

Gepaard per taak tegen het hoofdmodel (`scripts/Vergelijk.ts`, 95 %-BI):

| Vergelijking | kwaliteit (procentpunt) | tijd per taak | Oordeel |
|---|---|---|---|
| Muse high | +11,1 [0,3; 22,0] | +13,1 s | beter |
| Muse low | +3,2 [−5,7; 12,0] | −2,1 s | gelijk |
| strata-relic | +4,0 [−7,3; 15,2] | −0,6 s [−2,1; 0,8] | gelijk |

- De winst van Muse high is nipt aangetoond: de ondergrens ligt net boven nul. Beide rondes gebruikten dezelfde seeds, dus ze zijn niet volledig onafhankelijk. Ronde 1 van het hoofdmodel is van 24 december.
- Muse wint vooral op twee reverse-engineeringtaken (assembly lezen) en de strikvragen.
- Engelse woorden per 1.000 in Nederlandse tekst: Muse 22–24, strata-relic 30–31, hoofdmodel 34–38.

## Muse op HDLab Lightning

- HDLab Lightning v0.92.2, checkpoint FITQ t3, drafter `5l-kor`, 2 gesprekken tegelijk.
- **Drafters vergeleken** (Nederlands / code):

| Drafter | Nederlands | code | context |
|---|---|---|---|
| `5l-kor` | 25–28 | 183 | 58k |
| `3l-kor` | 25–27 | 137 | 123k |
| geen | 23–24 | 20 | – |

- De maker noemt 120k context met `5l-kor`; op onze kaart paste 58k.
- **Bouwen op Ubuntu 26.04:** CUDA 12.9 botst met de nieuwe glibc. Met de compilers uit conda-forge lukte het.
- Maximaal: CPU 91 °C, 3060 84 °C.
- Ter vergelijking: op de P100 met llama.cpp haalde Muse 8,5 tok/s (v51).

## strata-relic

- Strata 0.2.37 met de twee patches van strata-relic 0.1.0, Swift-Qwen4 35B GSQ-RCO IQ3_XXS, Engram IQ4_NL en de Universal DFlash2-drafter. De maker testte met andere modelbestanden, dus dit is geen herhaling van zijn meting.
- **Noodstop:** met de standaardinstelling (vijf rekenkernen, actief wachten) werd onze CPU 97–99 °C. Met `STRATA_POOL_CORES=1,2,3 STRATA_POOL_SPIN_US=0` bleef hij onder 94 °C.
- De uitslag hierboven is van twee volledige rondes in die koele stand. Met de twee afgebroken rondes erbij: 168 van 192 (87,5 %).
- Twee verzoeken tegelijk worden na elkaar verwerkt.

## Beperkingen

- Eén machine met een CPU-koeler die waarschijnlijk slecht contact maakt. Op een koelere machine kan strata-relic sneller zijn.
- 126 taken zien geen kleine verschillen. "Gelijk" betekent: geen verschil aangetoond.
