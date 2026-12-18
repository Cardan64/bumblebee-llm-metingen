# Rapport v32 — modelkeuze hoofd en RAM (18-12-2026)

Opdracht eigenaar (18-12): "op maximale intelligentie draaien met het standaardmodel; Heretic altijd als optie
(RE/jailbreak); liggen snelheid en intelligentie gelijk, dan wordt Heretic de standaard." Daarnaast: 3 tegen 5
workers op RAM en RAM-gebruik vastpinnen.

## Conclusie

- **Qwen4-origineel (unsloth UD-Q4_K_XL) is slimmer dan beide Swift-varianten, bij gelijke snelheid.**
  189 taken per model (3× zware test, zelfde profiel, door elkaar gedraaid):
  Qwen4-origineel **174/189 (92 %)**, Swift-Heretic **159/189 (84 %)**, gewone Swift **159/189 (84 %)**.
- Advies: **hoofd = Qwen4-origineel** in het huidige live profiel (mmap, 3 workers, every4k, prefill 16384).
  Swift-Heretic blijft op eigen naam (`swift-heretic`, alias `heretic`) voor RE/jailbreak.
- **RAM-profiel (experts volledig in RAM) niet gebruiken naast de hulp:** de engine viel weg bij 3,7 GiB vrij en
  de swap groeide naar 4 GiB. mmap blijft.
- **RAM vastpinnen (`--resident-budget-gib`) afgewezen:** trager (57 i.p.v. 75 kort) en de engine viel weg.

## Intelligentie (zware test, 63 taken per run, xhigh)

| Model | Ronde 1 | Ronde 2 | Ronde 3 | Totaal | s per taak |
|---|---|---|---|---|---|
| Qwen4-origineel | 57 | 60 | 57 | **174/189** | 13,7 |
| Swift-Heretic | 54 | 52 | 53 | 159/189 | 11,2 |
| Swift gewoon | 54 | 54 | 51 | 159/189 | 12,4 |

Gepaard per taak (ModelAfstemmen `Vergelijk.ts`, 21 taken × 9 pogingen):

- Qwen4-origineel vs Heretic: +7,9 %-punt, 95 %-BI [−0,3; 16,1]: net op de grens. Maar elke ronde van het
  origineel (57–60) ligt boven elke Heretic-ronde ooit (52–56, sinds 15-12), en eerdere metingen van het origineel
  waren 58 en 57. Samen: het origineel is slimmer.
- Qwen4-origineel vs Swift gewoon: +7,9 %-punt, BI [0,6; 15,3] → **origineel BETER** (statistisch zeker).
- Heretic vs Swift gewoon: 0,0 %-punt → gelijk. Swift zelf (niet de Heretic-bewerking) kost de punten.
- Winst van het origineel zit vooral in json-mail (+0,33) en code-taken. Het origineel denkt ±2,5 s langer per
  taak (meer redeneertokens, geen lagere tok/s).

NL-lektest (Engelse woorden per 1000, ronde 1): origineel 33,7 / 32,7, Heretic 32,1, Swift gewoon 27,6 / 26,1.
Het origineel gaf in één run 56 CJK-tekens, in de herhaling 0: kleine kans op Chinese tekens, nog niet gezien in
gewoon gebruik.

## Snelheid (warm, tok/s kort/lang/code/2 tegelijk; mmap, 3 workers)

| Model | runs | kort | lang | code | 2× |
|---|---|---|---|---|---|
| Qwen4-origineel | 3 | 76–81 | 70–72 | 132 | 90–92 |
| Swift-Heretic | 2 | 78–81 | 69–70 | 131 | 90–92 |
| Swift gewoon | 3 | 76–79 | 71–73 | 131–133 | 90–92 |

Inlezen (prefill 10k/20k): origineel 1716/1632 tok/s, gelijk aan Heretic. VRAM 11,1 GB op de 3060, RAM vrij
±22 GiB met hulp geladen. Max 3060 82 °C, CPU 83–88 °C. **Snelheid gelijk → intelligentie beslist.**

## Workers op RAM (Swift-Heretic, experts in RAM)

| | kort | lang | code | 2× | CPU max |
|---|---|---|---|---|---|
| 3 workers | 82 | 75 | 132 | 87 | 90 °C |
| 5 workers | 86 | 79 | 136 | 94 | 99 °C |

5 workers is ±5 % sneller maar de CPU raakt de noodstopgrens. RAM-profiel is ±9 % sneller dan mmap, maar:
met de hulp geladen en belast viel de engine na 11 taken weg (keten17; laagste vrije RAM 3,74 GiB, swap
3,3 → 4,0 GiB, Hermes meldde "memory pressure elevated"). Valt onder de norm (min. 4 GiB vrij) → **afgewezen**.

## RAM vastpinnen (--resident-budget-gib)

Strata-engine 0.1.79 heeft `--resident-budget-gib N`: de N GiB meest gebruikte experts staan vast in RAM, de
rest via mmap/file-cache. RAM-gebruik ligt daarmee vast, zonder groei. Getest naast de belaste hulp:

| Profiel (hulp belast ernaast) | kort | lang | code | 2× | RAM vrij | stabiel |
|---|---|---|---|---|---|---|
| mmap (live, controle) | 75 | 67 | 128 | 90 | 23 GiB | ja |
| mmap + `--resident-budget-gib 10` | 57 | 49 | 114 | 60 | 10,5–12,9 GiB | **nee**: engine weg na 5 taken (11 GiB vrij) |

Pinnen is trager en instabiel in deze engine (0.1.79); 14 GiB daarom niet afgemaakt. **Afgewezen.**
`STRATA_RAM_KEEP_GIB` (RAM vrijhouden) bestaat ook, maar 1 GiB vrij is te weinig voor systeem + hulp + diensten.
mmap gebruikt vrij RAM al als file-cache en geeft het terug als iets anders het nodig heeft: dat is de beste vorm.

## Verstoringen tijdens de test

- Twee runs stopten door een SIGTERM van buitenaf (07:43:18 en 08:13:06), tegelijk met de hulp. Geen
  geheugentekort (23 GiB vrij), geen noodstop, geen timer. Valt samen met het einde van lange wachtcommando's van
  mijn sessie; na overstap op kortere controles niet meer gezien. Beide runs automatisch herhaald en volledig.
- Daardoor draaiden de runs na 07:43 zonder geladen hulp (geen invloed op score; RAM ruim voldoende).

## Voorstel live (akkoord eigenaar nodig)

1. Nieuw profiel `llama-swap/strata-qwen4-v32-3060-mmap.json` = live Swift-profiel met alleen model/pack/tokenizer
   van Qwen4-origineel (identiek aan het geteste profiel).
2. `llama-swap.yaml`: nieuw model `qwen4` met alle huidige hoofd-aliassen (`hoofd`, `laptop`, enz.);
   `swift-heretic` houdt eigen naam + alias `heretic`; beide in groep `hoofd` (één tegelijk op de 3060).
3. Terug: aliassen terug naar `swift-heretic`.

Uitvoer: `/var/tmp/v30/strata-{q4o,heretic,swiftg}-mmap-c3-*`, `/var/tmp/v31/ram17|ram19|ram20`.
