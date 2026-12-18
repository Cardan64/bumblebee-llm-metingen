#!/usr/bin/env bun
// Gepaarde A/B-vergelijking van twee kwaliteitstest-uitslagen (JSON-lijst van {taak, run, goed, sec}).
// Assay-regel (skills/Assay/Intents/Compare.md): oordeel alleen op het gepaarde verschil met 95%-BI
// over dezelfde taken, nooit op twee losse totalen; bij GELIJK een power-hint.
// Gebruik: bun Vergelijk.ts <A.json> <B.json> [--label-a A] [--label-b B] [--drempel 0.05] [--json]
// Exit 0 = oordeel gegeven, 1 = invoerfout (bestand, formaat of geen gedeelde taken).

type Rij = { taak: string; run?: number; goed: boolean; sec?: number };

const args = process.argv.slice(2);
const vlag = (n: string, d?: string) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : d; };
const pos = args.filter((a, i) => !a.startsWith("--") && !(i > 0 && args[i - 1].startsWith("--") && args[i - 1] !== "--json"));
if (pos.length < 2) { console.error("gebruik: Vergelijk.ts <A.json> <B.json> [--label-a A] [--label-b B] [--drempel 0.05] [--json]"); process.exit(1); }
const [fa, fb] = pos;
const la = vlag("--label-a", "A")!, lb = vlag("--label-b", "B")!;
const drempel = Number(vlag("--drempel", "0.05"));

async function lees(f: string): Promise<Map<string, { goed: number; n: number; sec: number }>> {
  let data: Rij[];
  try { data = await Bun.file(f).json(); } catch { console.error(`kan ${f} niet lezen als JSON`); process.exit(1); }
  if (!Array.isArray(data) || !data.every(r => typeof r?.taak === "string" && typeof r?.goed === "boolean")) {
    console.error(`${f}: verwacht een lijst van {taak, goed, sec}`); process.exit(1);
  }
  const m = new Map<string, { goed: number; n: number; sec: number }>();
  for (const r of data) {
    const e = m.get(r.taak) ?? { goed: 0, n: 0, sec: 0 };
    e.goed += r.goed ? 1 : 0; e.n += 1; e.sec += r.sec ?? 0; m.set(r.taak, e);
  }
  return m;
}

// t-kritiek (tweezijdig 95%) per vrijheidsgraad; daarboven ~1.96
const tKrit = (df: number) => [12.71, 4.30, 3.18, 2.78, 2.57, 2.45, 2.36, 2.31, 2.26, 2.23, 2.20, 2.18, 2.16, 2.14, 2.13, 2.12, 2.11, 2.10, 2.09, 2.09, 2.08, 2.07, 2.07, 2.06, 2.06, 2.06, 2.05, 2.05, 2.05, 2.04][df - 1] ?? 1.96;

function gepaard(d: number[]) {
  const n = d.length, gem = d.reduce((s, x) => s + x, 0) / n;
  const sd = n > 1 ? Math.sqrt(d.reduce((s, x) => s + (x - gem) ** 2, 0) / (n - 1)) : 0;
  const marge = n > 1 ? tKrit(n - 1) * sd / Math.sqrt(n) : Infinity;
  return { n, gem, sd, laag: gem - marge, hoog: gem + marge };
}

const A = await lees(fa), B = await lees(fb);
const taken = [...A.keys()].filter(t => B.has(t)).sort();
if (taken.length === 0) { console.error("geen gedeelde taken"); process.exit(1); }
const alleenA = [...A.keys()].filter(t => !B.has(t)), alleenB = [...B.keys()].filter(t => !A.has(t));

const dGoed = taken.map(t => B.get(t)!.goed / B.get(t)!.n - A.get(t)!.goed / A.get(t)!.n);
const dSec = taken.map(t => B.get(t)!.sec / B.get(t)!.n - A.get(t)!.sec / A.get(t)!.n);
const k = gepaard(dGoed), s = gepaard(dSec);

let oordeel: string;
if (k.laag > 0) oordeel = `${lb} BETER`;
else if (k.hoog < 0) oordeel = `${la} BETER`;
else oordeel = "GELIJK (BI omvat 0)";
// power-hint: taken nodig om het waargenomen verschil (of de drempel) te zien bij 80% power
const delta = Math.max(Math.abs(k.gem), drempel);
const nodig = k.sd > 0 ? Math.ceil(((1.96 + 0.84) * k.sd / delta) ** 2) : null;

const totaal = (m: typeof A) => taken.reduce((x, t) => x + m.get(t)!.goed, 0) + "/" + taken.reduce((x, t) => x + m.get(t)!.n, 0);
const uit = {
  a: la, b: lb, taken: taken.length, totaal_a: totaal(A), totaal_b: totaal(B),
  kwaliteit: { verschil: +k.gem.toFixed(4), bi95: [+k.laag.toFixed(4), +k.hoog.toFixed(4)] },
  sec_per_taak: { verschil: +s.gem.toFixed(2), bi95: [+s.laag.toFixed(2), +s.hoog.toFixed(2)] },
  oordeel, power_taken_nodig: oordeel.startsWith("GELIJK") ? nodig : null,
  alleen_in_a: alleenA, alleen_in_b: alleenB,
  verschillen: taken.map((t, i) => ({ taak: t, d: +dGoed[i].toFixed(2) })).filter(x => x.d !== 0),
};
if (args.includes("--json")) { console.log(JSON.stringify(uit, null, 2)); process.exit(0); }
console.log(`${la} ${uit.totaal_a}  vs  ${lb} ${uit.totaal_b}  (${taken.length} gedeelde taken)`);
console.log(`kwaliteit ${lb}-${la}: ${(k.gem * 100).toFixed(1)} %-punt per taak, 95%-BI [${(k.laag * 100).toFixed(1)}, ${(k.hoog * 100).toFixed(1)}]`);
console.log(`tijd per taak ${lb}-${la}: ${s.gem.toFixed(1)} s, 95%-BI [${s.laag.toFixed(1)}, ${s.hoog.toFixed(1)}]`);
console.log(`oordeel: ${oordeel}` + (uit.power_taken_nodig ? ` — ±${nodig} taken nodig om ${(delta * 100).toFixed(0)} %-punt te zien` : ""));
for (const v of uit.verschillen) console.log(`  ${v.d > 0 ? "+" : ""}${v.d}  ${v.taak}`);
if (alleenA.length || alleenB.length) console.log(`let op: niet gedeeld: ${[...alleenA, ...alleenB].join(", ")}`);
