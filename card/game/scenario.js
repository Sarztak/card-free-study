// The shared scenario (same as card/model/tests/scenario.ml), printed in the same format.
const E = require('./engine.js');
const money = (c) => (c < 0 ? '-' : '') + Math.floor(Math.abs(c) / 100) + '.' + String(Math.abs(c) % 100).padStart(2, '0');
const pad = (s, n) => String(s).padStart(n), padR = (s, n) => String(s).padEnd(n);
const why = (r) => r.why === 'no_transfer_offer' ? 'no transfer offer' : r.why === 'no_promo_plan' ? 'no promotional plan' : r.why === 'no_deferred_plan' ? 'no deferred plan' : r.why === 'amount_not_above_zero' ? 'amount not above zero' : r.why === 'charged_off' ? 'charged off' : r.why === 'over_credit_cap' ? 'over credit cap ' + money(r.limit) : 'over available ' + money(r.limit);

const empty = (n) => Array.from({ length: n }, () => []);
const script = [[['borrow', 50000]], ...empty(9), [['pay', 20000, E.NOON], ['borrow', 60000]], ...empty(19),
  [['borrow', 5000], ['pay', 100000, E.NOON]], ...empty(5), [['pay', 0, E.NOON], ['borrow', 120000], ['borrow', 9000]], ...empty(30), [['pay', 1500, E.NOON]], ...empty(9), [['pay', 700, E.FIVE_PM]], ...empty(150), [['pay', 150000, E.NOON]], ...empty(200)];

function run(label, terms, sc = script, balance = 12345) {
  console.log('== ' + label);
  let s = E.openCard(terms, E.dayNum(2026, 1, 14), balance).state;
  for (const acts of sc) {
    const d = E.runDay(terms, s, acts);
    const multi = d.state.parts.length > 1, nm = (i) => E.ruleOf(terms, d.state, i).name;
    for (const r of d.rows) console.log(`${E.iso(r.on)}  ${padR(r.what, 9)} ${pad(money(r.amount), 10)}  balance ${pad(money(r.balanceAfter), 10)}${multi && r.part !== undefined ? ' in ' + nm(r.part) : ''}`);
    for (const r of d.refused) console.log(`${E.iso(s.today)}  refused   ${why(r)}`);
    const x = d.statement;
    if (x) { console.log(`statement ${E.iso(x.from)}..${E.iso(x.closedOn)}  opening ${money(x.opening)}  purchases ${money(x.purchases)}  payments ${money(x.payments)}  interest ${money(x.interest)}  late fees ${money(x.lateFees)}  annual fee ${money(x.annualFees)}${x.transactionFees > 0 ? '  fees ' + money(x.transactionFees) : ''}  closing ${money(x.closing)}  due ${E.iso(x.due)}  past due ${money(x.pastDue)}  minimum ${money(x.minimum)}  year: interest ${money(x.interestYear)} fees ${money(x.feesYear)}`);
      console.log(`  subject to interest: ${x.parts.flatMap((p, i) => p.subject.map(([r, a]) => `${nm(i)} ${r.toFixed(2)}% ${money(a)}`)).join(', ') || 'none'}`);
      if (multi) x.parts.forEach((p, i) => { const l = d.state.parts[i].lot; console.log(`  ${nm(i)}: purchases ${money(p.purchases)}  interest ${money(p.interest)}  closing ${money(p.closing)}${p.payBy !== undefined ? `  pay by ${E.iso(p.payBy)}` : ''}  rate ${p.rate.toFixed(2)}%${l && l.deferred ? `  held ${money(Math.round(l.built))} ends ${E.iso(l.endsOn)}${l.holding ? '' : ' charging'}${l.ended ? ' ended' : ''}` : l ? `  promo ends ${E.iso(l.endsOn)}${l.ended ? ' ended' : ''}` : ''}`); }); }
    const a = s.stage, b = d.state.stage;
    if (JSON.stringify(a) !== JSON.stringify(b)) console.log(`${E.iso(d.state.today)}  rate stage ${b.kind === 'normal' ? 'normal' : b.kind === 'notice' ? 'notice, penalty from ' + E.iso(b.start) : `penalty since ${E.iso(b.since)}, on time ${b.onTime}${b.streakAlive ? '' : ' (streak broken)'}, next review ${E.iso(b.nextReview)}, ${b.clean ? 'clean' : 'not clean'}${b.lowerOn !== null ? ', returns ' + E.iso(b.lowerOn) : ''}`}`);
    if (s.chargedOff === null && d.state.chargedOff !== null) console.log(`${E.iso(d.state.chargedOff)}  charged off, ${money(d.state.balance)} still owed`);
    s = d.state;
  }
}
run('default terms (360, compounded, due 20th, statement 25 days before)', E.makeTerms({ limit: 100000, rate: 29.99, dueDay: 20 }).terms);
run('365, not compounded, due last day, statement fixed on the 3rd, minimum interest $2, credit cap $500, annual fee $95, late fees $25/$35, penalty 35%, minimum $25 / 2% of whole balance / to the cent / over-limit added',
  E.makeTerms({ limit: 100000, rate: 29.99, dueDay: 'last', dayBasis: 365, compounding: 'none', statementRule: { kind: 'fixed', day: 3 }, minimumInterest: 200, creditCap: 50000, annualFee: 9500, lateFeeFirst: 2500, lateFeeRepeat: 3500, penaltyRate: 35,
    minimum: { floor: 2500, percent: 2, base: 'whole', addOverLimit: true } }).terms);
// Never paid: charged off at the end of the month the first minimum is 180 days past due.
run('default terms, never paid', E.makeTerms({ limit: 100000, rate: 29.99, dueDay: 20 }).terms, [[['borrow', 50000]], ...empty(300), [['borrow', 100], ['pay', 100, E.NOON]], ...empty(5)]);
// Grace period (same as scenario.ml)
const graceScript = [[['borrow', 50000]], ...empty(9), [['borrow', 5000]], ...empty(7), [['borrow', 3000]], ...empty(8), [['pay', 55000, E.NOON]],
  ...empty(18), [['borrow', 20000]], ...empty(8), [['pay', 2000, E.NOON]], ...empty(30), [['pay', 100000, E.NOON]], ...empty(60)];
run('grace period (back after 1)', E.makeTerms({ limit: 100000, rate: 29.99, dueDay: 20 }).terms, graceScript, 0);
run('grace period (back after 2)', E.makeTerms({ limit: 100000, rate: 29.99, dueDay: 20, grace: 2 }).terms, graceScript, 0);
run('no grace period', E.makeTerms({ limit: 100000, rate: 29.99, dueDay: 20, grace: 0 }).terms, graceScript, 0);
// Two balances (same as scenario.ml)
const twoScript = [[['borrow', 40000], ['borrowIn', 20000, 1]], ...empty(9), [['borrowIn', 40000, 1]], ...empty(20), [['pay', 2000, E.NOON]],
  ...empty(10), [['pay', 15000, E.NOON], ['borrow', 10000]], ...empty(30), [['pay', 60000, E.NOON]], ...empty(40), [['pay', 100000, E.NOON]], ...empty(30)];
for (const [label, grace] of [['two balances, grace period', 1], ['two balances, no grace period', 0]])
  run(label, E.makeTerms({ limit: 100000, rate: 18, dueDay: 20, grace, annualFee: 5000, moreBalances: [{ name: 'B', rate: 28, grace: false, cap: 50000, fee: { flat: 1000, percentOf: 5 } }] }).terms, twoScript, 0);
run("a credit pays the statement's interest, highest rate first", E.makeTerms({ limit: 200000, rate: 20, dueDay: 20, grace: 0, moreBalances: [{ name: 'B', rate: 30, grace: false }] }).terms,
  [[['borrow', 50000], ['borrowIn', 50000, 1]], ...empty(9), [['pay', 100500, E.NOON]], ...empty(40)], 0);
// Settings (same as scenario.ml)
for (const [label, minimumTo, judgedOn] of [['settings: minimum in proportion, statement first, offer', 'proportion', 'statement'], ['settings: minimum to the highest rate', 'highest', 'payment']])
  run(label, E.makeTerms({ limit: 100000, rate: 18, dueDay: 20, minimumTo, judgedOn, firstOffer: { rate: 0, months: 6 }, annualFee: 5000,
    moreBalances: [{ name: 'B', rate: 28, grace: false, cap: 50000, fee: { flat: 1000, percentOf: 5, intoFirst: true }, penalty: false }] }).terms, twoScript, 0);
// Percents per balance and equal rates (same as scenario.ml)
const threeScript = [[['borrow', 30000], ['borrowIn', 30000, 1], ['borrowIn', 30000, 2]], ...empty(30), [['pay', 5000, E.NOON]], ...empty(30),
  [['pay', 20000, E.NOON]], ...empty(30), [['pay', 40000, E.NOON]], ...empty(120), [['pay', 3000, E.NOON]], ...empty(90)];
for (const [label, equalRates] of [['percents per balance, equal rates in proportion', 'proportion'], ['percents per balance, soonest end date first', 'soonest']])
  run(label, E.makeTerms({ limit: 200000, rate: 18, dueDay: 20, equalRates, firstOffer: { rate: 0, months: 6 },
    moreBalances: [{ name: 'B', rate: 18, grace: true, cap: null, minPercent: 3.5, offer: { rate: 0, months: 12 } }, { name: 'C', rate: 18, grace: true, cap: null, minPercent: 2 }] }).terms, threeScript, 0);
// Deferred interest (same as scenario.ml)
const monthly = (x, n) => Array.from({ length: n }, () => [...empty(29), [['pay', x, E.NOON]]]).flat();
const defScript = (x) => [[['borrowDeferred', 60000], ['borrow', 20000]], ...empty(40), [['borrowDeferred', 30000]], ...monthly(x, 9), ...empty(40)];
const plan = (months, minPercent, o = {}) => ({ months, minPercent, rate: 24, penalty: true, ...o });
for (const [label, x, rank, d, out, ord] of [['deferred, $100 a month', 10000, 'zero', plan(6, 1), true, true], ['deferred, $200 a month, included in grace, floor on the whole', 20000, 'zero', plan(6, 1), false, false],
  ['deferred, $100 a month, minimum part at its rate, plan at 18% without the penalty', 10000, 'rate', plan(6, 1, { rate: 18, penalty: false }), true, true]])
  run(label, E.makeTerms({ limit: 200000, rate: 24, dueDay: 20, deferred: d, deferredRank: rank, plansLeftOutOfGrace: out, floorOrdinaryOnly: ord }).terms, defScript(x), 0);
run('deferred, late then paid', E.makeTerms({ limit: 200000, rate: 24, dueDay: 20, deferred: plan(18, 3.5) }).terms,
  [[['borrowDeferred', 80000], ['borrow', 10000]], ...empty(150), ...monthly(20000, 12), ...empty(30)], 0);
const pp = { months: 6, rate: 0, afterRate: 24, minPercent: 2, penalty: true };
run('promotional and deferred purchases, $80 a month', E.makeTerms({ limit: 200000, rate: 24, dueDay: 20, promo: pp, deferred: plan(9, 1) }).terms,
  [[['borrowPromo', 50000], ['borrowDeferred', 30000], ['borrow', 20000]], ...monthly(8000, 11)], 0);
run('promotional purchase, late then paid', E.makeTerms({ limit: 200000, rate: 24, dueDay: 20, promo: { ...pp, months: 12, rate: 5 } }).terms,
  [[['borrowPromo', 50000], ['borrow', 5000]], ...empty(150), ...monthly(15000, 10)], 0);
run('several plans of each kind', E.makeTerms({ limit: 500000, rate: 24, dueDay: 20, deferred: [plan(6, 1), plan(12, 3.5)],
  promo: [{ months: 6, rate: 0, afterRate: 24, minPercent: 1, penalty: true }, { months: 18, rate: 9.99, afterRate: 24, minPercent: 2, penalty: false }] }).terms,
  [[['borrowDeferred', 60000, 1], ['borrowDeferred', 30000, 0], ['borrowPromo', 50000, 1], ['borrow', 20000]], ...empty(30), [['borrowPromo', 40000, 0], ['borrowPromo', 100, 3]], ...monthly(15000, 14)], 0);
const tf = { months: 6, rate: 0, afterRate: 24, minPercent: 1, penalty: true, fee: { flat: 500, percentOf: 5, intoFirst: false } };
for (const [label, x] of [['transfer offer, fee into the transfer', tf], ['transfer offer, fee into A', { ...tf, fee: { ...tf.fee, intoFirst: true } }], ['transfer with no offer, at 26.99 %', { ...tf, months: null, rate: 0, afterRate: 26.99 }]])
  run(label, E.makeTerms({ limit: 300000, rate: 24, dueDay: 20, transferOffer: x }).terms, [[['borrow', 20000]], ...empty(40), [['transferOffer', 100000]], ...monthly(9000, 9), [['transferOffer', 50000]], ...monthly(9000, 2)], 0);
run('no deferred plan', E.makeTerms({ limit: 200000, rate: 24, dueDay: 20 }).terms, [[['borrowDeferred', 1000]]], 0);
// Deadlines: every 1st-28th day of every month 2026-2030, printed where it moves (weekends and holidays).
for (let y = 2026; y <= 2030; y++) for (let m = 1; m <= 12; m++) for (let d = 1; d <= 28; d++) {
  const due = E.dayNum(y, m, d), dl = E.deadlineFor(due);
  if (dl !== due) console.log(`deadline ${E.iso(due)} -> ${E.iso(dl)}`);
}
