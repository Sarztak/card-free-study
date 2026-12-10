// Repayment disclosures on a few cards: prints the same lines as model/tests/repay.ml (the engines must match).
const E = require('./engine.js');
const money = (c) => `${c < 0 ? '-' : ''}$${Math.floor(Math.abs(c) / 100)}.${String(Math.abs(c) % 100).padStart(2, '0')}`;
const toClose = (t, s) => { for (;;) { const e = E.runDay(t, s, []); s = e.state; if (e.statement) return s; } };
function show(label, t, s) {
  const x = s.statements[0], r = E.repayment(t, s);
  console.log(`${label}: ${E.iso(x.closedOn)} closing ${money(x.closing)} minimum ${money(x.minimum)} -> ${r === null ? 'no box' : `${r.months === null ? 'never' : `${r.months} payments (shown ${r.months < 24 ? r.months + ' months' : E.shownYears(r.months) + ' years'})`}, total ${money(r.total)}${r.three ? `, 3 years at ${money(r.three[0])}, total ${money(r.three[1])}` : ''}`}`);
}
const card = (rate, o = {}) => E.makeTerms({ limit: 1000000, rate, dueDay: 20, minimum: { ...E.DEFAULT_MINIMUM, percent: o.pct ?? 1 }, annualFee: o.af ?? 0, deferred: o.deferred ?? null }).terms;
const opened = (t, b) => E.openCard(t, E.dayNum(2026, 1, 1), b).state;
for (const [label, rate, bal, pct] of [['$1,000 at 24%', 24, 100000, 1], ['$5,000 at 24%', 24, 500000, 1], ['$5,000 at 24%, percent 0', 24, 500000, 0],
  ['$30 at 24%', 24, 3000, 1], ['$1,000 at 0%', 0, 100000, 1], ['$2,000 at 18%, 2%', 18, 200000, 2]]) { const t = card(rate, { pct }); show(label, t, toClose(t, opened(t, bal))); }
{ const t = card(24, { af: 55000 }); show('$2,000 at 24%, $550 annual fee', t, toClose(t, opened(t, 200000))); }
{ const t = card(24, { deferred: { months: 12, minPercent: 1, rate: 24, penalty: true } });
  let s = E.borrowDeferred(t, opened(t, 0), 150000).state; s = E.borrow(t, s, 50000).state;
  show('deferred $1,500 for 12 months and $500', t, toClose(t, s)); }
{ const t = card(24, { deferred: { months: 18, minPercent: 1, rate: 24, penalty: true } }); show('deferred $1,000 for 18 months alone', t, toClose(t, E.borrowDeferred(t, opened(t, 0), 100000).state)); }
{ const t = card(24); let s = opened(t, 100000); for (let i = 0; i < 7; i++) s = toClose(t, s); show('never paid for 7 statements (penalty)', t, s);
  s = opened(t, 100000);
  for (let i = 0; i < 3; i++) { s = toClose(t, s); const x = s.statements[0]; while (s.today < x.due) s = E.runDay(t, s, []).state; if (s.balance > 0) s = E.pay(t, s, s.balance, E.NOON).state; }
  s = E.borrow(t, s, 80000).state; show('periods paid in full, then $800', t, toClose(t, s)); }
