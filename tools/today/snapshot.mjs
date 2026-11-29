// UTC snapshot for /{lang}/today/: build-time numbers and a 30-day phase table.
// Printed as JSON on stdout. Same Astronomy Engine build the page uses in the browser.
import { createRequire } from 'node:module';
import { moonPhase } from '../../assets/space/moonphase.js';
import { moonState, phaseKey, phaseToday } from '../../assets/today/moon-data.js';

const A = createRequire(import.meta.url)('./load_astronomy.cjs')();
const QUARTER = ['new', 'first', 'full', 'last'];
const now = new Date();
const km100 = (x) => Math.round(x / 100) * 100;
const s = moonState(A, now);
const ev = phaseToday(A, new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate())),
  new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + 1)));

const quarters = [];
let q = A.SearchMoonQuarter(now);
for (let i = 0; i < 4; i++) {
  quarters.push({ quarter: QUARTER[q.quarter], date: q.time.date.toISOString() });
  q = A.NextMoonQuarter(q);
}

const days = [];
for (let i = 0; i < 30; i++) {
  const start = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() + i));
  const end = new Date(start.getTime() + 86400000);
  const mid = new Date(start.getTime() + 12 * 3600000);
  const st = moonState(A, mid);
  const hit = phaseToday(A, start, end);
  days.push({
    date: start.toISOString().slice(0, 10),
    phaseKey: hit ? QUARTER[hit.quarter] : phaseKey(st.elongation),
    illumination: Math.round(st.illumination),
  });
}

const phaseNow = ev ? QUARTER[ev.quarter] : phaseKey(s.elongation);
const bg = moonPhase(now);
const frame = String((Math.round(bg.elongation / 5) % 72) * 5).padStart(3, '0');
process.stdout.write(JSON.stringify({
  at: now.toISOString(),
  frame,
  phaseKey: phaseNow,
  illumination: Math.round(s.illumination),
  ageDays: Math.round(s.ageDays * 10) / 10,
  distanceKm: km100(s.distanceKm),
  quarters,
  days,
}));
