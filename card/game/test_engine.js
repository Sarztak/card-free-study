// Checks of the game engine's makers that the shared scenario can't reach (the model's makers are tested in OCaml).
const E = require('./engine.js');
let passed = 0, failed = 0;
const check = (name, ok) => { if (ok) passed++; else { failed++; console.log('FAIL  ' + name); } };
const t = E.makeTerms({ limit: 100000, rate: 24, dueDay: 20 }).terms;
const s = E.borrow(t, E.openCard(t, E.dayNum(2026, 1, 1), 0).state, 50000).state;
check('time 24:00 refused', E.makeClock(24, 0).problems !== undefined);
check('time 12:60 refused', E.makeClock(12, 60).problems !== undefined);
check('time 23:59 allowed', E.makeClock(23, 59).minutes === 1439);
check('payment at 2000 minutes refused', E.pay(t, s, 100, 2000).refused === 'time_outside_the_day');
check('payment at -1 refused', E.pay(t, s, 100, -1).refused === 'time_outside_the_day');
check('payment at 12.5 minutes refused', E.pay(t, s, 100, 12.5).refused === 'time_outside_the_day');
check('payment at 16:59 counts today', E.pay(t, s, 100, 16 * 60 + 59).row !== null);
check('payment at 17:00 counts tomorrow', E.pay(t, s, 100, 17 * 60).pendingUntil === s.today + 1);
check('cut-off 16:59 refused', E.makeTerms({ limit: 1, rate: 1, dueDay: 20, cutoff: 16 * 60 + 59 }).problems[0].kind === 'cutoff_before_5pm');
check('cut-off 24:00 refused', E.makeTerms({ limit: 1, rate: 1, dueDay: 20, cutoff: 24 * 60 }).problems[0].kind === 'time_outside_the_day');
check('late fee $30.01 refused', E.makeTerms({ limit: 100000, rate: 1, dueDay: 20, lateFeeFirst: 3001 }).problems[0].kind === 'late_fee_above_safe_harbor');
check('repeat late fee $41.01 refused', E.makeTerms({ limit: 100000, rate: 1, dueDay: 20, lateFeeRepeat: 4101 }).problems[0].kind === 'late_fee_above_safe_harbor');
check('annual fee above 25% of the limit refused', E.makeTerms({ limit: 100000, rate: 1, dueDay: 20, annualFee: 25001 }).problems[0].kind === 'annual_fee_above_quarter_of_limit');
check('negative fee refused', E.makeTerms({ limit: 100000, rate: 1, dueDay: 20, annualFee: -1 }).problems[0].kind === 'fee_below_zero');
check('penalty rate below the rate refused', E.makeTerms({ limit: 1, rate: 24, dueDay: 20, penaltyRate: 20 }).problems[0].kind === 'penalty_rate_below_rate');
check('default penalty 29.99, none when the rate is higher', E.makeTerms({ limit: 1, rate: 24, dueDay: 20 }).terms.penaltyRate === 29.99 && E.makeTerms({ limit: 1, rate: 31, dueDay: 20 }).terms.penaltyRate === null);
check('review return 46 days refused', E.makeTerms({ limit: 1, rate: 24, dueDay: 20, reviewReturn: 46 }).problems[0].kind === 'review_return_outside_0_to_45_days');
check('review return 0 and 45 allowed, default next period', !!E.makeTerms({ limit: 1, rate: 24, dueDay: 20, reviewReturn: 0 }).terms && !!E.makeTerms({ limit: 1, rate: 24, dueDay: 20, reviewReturn: 45 }).terms && E.makeTerms({ limit: 1, rate: 24, dueDay: 20 }).terms.reviewReturn === 'next');
// review path: Aug 20 paid 10 days late (six-in-a-row closes), the Dec 6 review is clean -> normal from Dec 27 (next period) or Jan 20 (45 days)
for (const [rr, back] of [['next', '2026-12-27'], [45, '2027-01-20']]) {
  const tt = E.makeTerms({ limit: 100000, rate: 24, dueDay: 20, reviewReturn: rr }).terms;
  let s2 = E.borrow(tt, E.openCard(tt, E.dayNum(2026, 1, 1), 0).state, 50000).state;
  while (s2.today < E.dayNum(2026, 6, 6)) s2 = E.endOfDay(tt, s2).state;
  s2 = E.pay(tt, s2, s2.dues.reduce((a, d) => a + d.left, 0), E.NOON).state;
  let normalOn = null;
  while (s2.today < E.dayNum(2027, 2, 1)) {
    for (const d of s2.dues) if (d.deadline + (E.iso(d.dueOn) === '2026-08-20' ? 10 : 0) === s2.today) s2 = E.pay(tt, s2, d.left, E.NOON).state;
    s2 = E.endOfDay(tt, s2).state;
    if (normalOn === null && s2.stage.kind === 'normal') normalOn = E.iso(s2.today);
  }
  check(`clean review, return ${rr}: normal from ${back}`, normalOn === back);
}
{ // paid off on Jun 6: $0 minimums count as on time, normal from Nov 26
  const tt = E.makeTerms({ limit: 100000, rate: 24, dueDay: 20 }).terms;
  let s2 = E.borrow(tt, E.openCard(tt, E.dayNum(2026, 1, 1), 0).state, 50000).state;
  while (s2.today < E.dayNum(2026, 6, 6)) s2 = E.endOfDay(tt, s2).state;
  s2 = E.pay(tt, s2, s2.balance + 1000, E.NOON).state;
  let normalOn = null;
  while (s2.today < E.dayNum(2026, 12, 31)) { s2 = E.endOfDay(tt, s2).state; if (normalOn === null && s2.stage.kind === 'normal') normalOn = E.iso(s2.today); }
  check('paid off during the penalty: normal from 2026-11-26', normalOn === '2026-11-26');
}
// same story as the model's test: never pay until Jun 6, 2026, then pay each amount due on its deadline -> back to normal on Nov 26
{
  const tt = E.makeTerms({ limit: 100000, rate: 24, dueDay: 20 }).terms;
  let s2 = E.borrow(tt, E.openCard(tt, E.dayNum(2026, 1, 1), 0).state, 50000).state;
  const stageOn = {};
  while (s2.today < E.dayNum(2026, 6, 6)) { s2 = E.endOfDay(tt, s2).state; stageOn[E.iso(s2.today)] = s2.stage; }
  check('Apr 22: notice, penalty from Jun 6', stageOn['2026-04-22'].kind === 'notice' && E.iso(stageOn['2026-04-22'].start) === '2026-06-06');
  check('Jun 6: penalty at 29.99%', s2.stage.kind === 'penalty' && E.rateNow(tt, s2) === 29.99);
  s2 = E.pay(tt, s2, s2.dues.reduce((a, d) => a + d.left, 0), E.NOON).state;
  while (s2.today < E.dayNum(2026, 11, 26)) {
    for (const d of s2.dues) if (d.deadline === s2.today) s2 = E.pay(tt, s2, d.left, E.NOON).state;
    s2 = E.endOfDay(tt, s2).state;
  }
  check('six on-time minimums: back to normal on Nov 26', s2.stage.kind === 'normal' && E.rateNow(tt, s2) === 24 && E.iso(s2.today) === '2026-11-26');
}
console.log(`game engine makers: ${passed} passed, ${failed} failed`);
if (failed) process.exit(1);
