// Card engine for the game: a line-by-line port of card/model (calendar.ml, card.ml, rules.ml); the model is the source
// of truth. Money is in cents; dates are day numbers (days since 1970-01-01). card/model/tests/run_tests.sh checks this
// file prints the same rows and statements as the model.
(function (root) {
  // ---------- calendar ----------
  const dayNum = (y, m, d) => Math.round(Date.UTC(y, m - 1, d) / 86400000);
  const ymd = (n) => { const x = new Date(n * 86400000); return [x.getUTCFullYear(), x.getUTCMonth() + 1, x.getUTCDate()]; };
  const iso = (n) => { const [y, m, d] = ymd(n); return `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`; };
  const daysIn = (y, m) => new Date(Date.UTC(y, m, 0)).getUTCDate();
  const dayIn = (y, m, dom) => dom === 'last' ? daysIn(y, m) : dom;          // a day of month: 1..28 or 'last'
  const nextMonth = (y, m) => m === 12 ? [y + 1, 1] : [y, m + 1];
  // Bank holidays and business days (calendar.ml, from the world model): the 11 days the Federal Reserve is closed; a
  // Sunday holiday closes the Monday after, a Saturday one closes nothing extra; Juneteenth from 2021.
  const weekday = (n) => ((n % 7) + 7 + 4) % 7;                       // 0 = Sunday (1970-01-01 was a Thursday)
  function nthWeekday(y, m, w, k) {                                     // k = 1..4, or 0 for the last
    if (k > 0) { let d = dayNum(y, m, 1); while (weekday(d) !== w) d++; return d + 7 * (k - 1); }
    let d = dayNum(y, m, daysIn(y, m)); while (weekday(d) !== w) d--; return d;
  }
  const HOLIDAY_CACHE = {};
  function closedDays(y) {
    if (HOLIDAY_CACHE[y]) return HOLIDAY_CACHE[y];
    const fixed = [[1, 1], [7, 4], [11, 11], [12, 25]].concat(y >= 2021 ? [[6, 19]] : []);
    const out = [];
    for (const [m, d] of fixed) { const n = dayNum(y, m, d), w = weekday(n); if (w === 0) out.push(n + 1); else if (w !== 6) out.push(n); }
    out.push(nthWeekday(y, 1, 1, 3), nthWeekday(y, 2, 1, 3), nthWeekday(y, 5, 1, 0), nthWeekday(y, 9, 1, 1), nthWeekday(y, 10, 1, 2), nthWeekday(y, 11, 4, 4));
    return (HOLIDAY_CACHE[y] = out);
  }
  const isBusinessDay = (n) => { const w = weekday(n); return w !== 0 && w !== 6 && !closedDays(ymd(n)[0]).includes(n); };
  const nextBusinessDay = (n) => { while (!isBusinessDay(n)) n++; return n; };
  const deadlineFor = (dueOn) => nextBusinessDay(dueOn);
  // Months later, same day (the last day if the month is shorter): six-monthly reviews.
  function addMonths(n, k) { const [y, m, d] = ymd(n); const total = y * 12 + (m - 1) + k, y2 = Math.floor(total / 12), m2 = total % 12 + 1;
    return dayNum(y2, m2, Math.min(d, daysIn(y2, m2))); }

  // Same refusals as Card.Terms.make; fixed-day cards are checked in every month of a leap and a common year.
  function fixedGap(y, m, sDay, dDay) {
    const s = dayIn(y, m, sDay), dSame = dayIn(y, m, dDay);
    if (dSame > s) return dSame - s;
    const [y2, m2] = nextMonth(y, m); return daysIn(y, m) - s + dayIn(y2, m2, dDay);
  }
  // Minimum payment rule (card.ml): base 'without' = without this statement's interest; 'whole' = the closing balance.
  const DEFAULT_MINIMUM = { floor: 3500, percent: 1, base: 'without', addOverLimit: false };
  // Fees (card.ml): late fee safe harbor $30 first / $41 repeat (last confirmed; 12 CFR 1026.52(b)); annual fee at most 25% of the limit (1026.52(a)).
  const SAFE_HARBOR_FIRST = 3000, SAFE_HARBOR_REPEAT = 4100;
  // Times of day are minutes after midnight in the issuer's time zone; the cut-off may not be earlier than 5 p.m.
  // Time maker (Card.Clock): a time of day is whole minutes from 0:00 to 23:59; anything else is refused.
  const clockProblems = (m) => Number.isInteger(m) && m >= 0 && m < 24 * 60 ? [] : ['time_outside_the_day'];
  const makeClock = (hour, minute) => { const m = hour * 60 + minute;
    return Number.isInteger(hour) && Number.isInteger(minute) && hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59 ? { minutes: m } : { problems: ['time_outside_the_day'] }; };
  const FIVE_PM = 17 * 60, NOON = 12 * 60;
  function makeTerms({ limit, rate, dueDay, dayBasis = 360, compounding = 'daily', statementRule = { kind: 'before', days: 25 }, minimumInterest = 0, creditCap = null, minimum = DEFAULT_MINIMUM, cutoff = FIVE_PM, lateFeeFirst = SAFE_HARBOR_FIRST, lateFeeRepeat = SAFE_HARBOR_REPEAT, annualFee = 0, penaltyRate, reviewReturn = 'next', grace = 1, moreBalances = [], minimumTo = 'lowest', judgedOn = 'payment', equalRates = 'proportion', deferred = null, deferredRank = 'zero', promo = null, transferOffer = null, plansLeftOutOfGrace = true, floorOrdinaryOnly = true, firstOffer = null }) {
    // Balances (card.ml, level 3): the first from rate (grace, no cap), then moreBalances [{ name, rate, grace, cap }].
    const balances = [{ name: 'A', rate, grace: true, cap: null, fee: null, penalty: true, offer: firstOffer, minPercent: minimum.percent }, ...moreBalances.map((b) => ({ fee: null, penalty: true, offer: null, minPercent: 1, ...b }))]
      .map((b) => ({ ...b, fee: b.fee ? { intoFirst: false, ...b.fee } : null }));
    const lowest = Math.min(...balances.map((b) => b.rate));
    const highest = Math.max(...balances.map((b) => b.rate));
    // Penalty rate (card.ml): default 29.99%, none when the card's rate is already that high; null = no penalty rate.
    if (penaltyRate === undefined) penaltyRate = highest < 29.99 ? 29.99 : null;
    const problems = [];
    if (!(limit > 0)) problems.push({ kind: 'limit_not_above_zero' });
    if (!balances.every((b) => b.rate >= 0)) problems.push({ kind: 'rate_below_zero' });
    if (balances.some((b) => b.cap !== null && b.cap < 0)) problems.push({ kind: 'balance_cap_below_zero' });
    // A fee on each transaction into a balance (card.ml): the greater of flat and percentOf % of it, added on top, into that balance.
    if (balances.some((b) => b.fee && (b.fee.flat < 0 || b.fee.percentOf < 0))) problems.push({ kind: 'transaction_fee_below_zero' });
    // Offers (card.ml, level 4): a rate for at least 6 months from opening (12 CFR 1026.55(b)(1)).
    if (balances.some((b) => b.offer && b.offer.months < 6)) problems.push({ kind: 'offer_shorter_than_6_months' });
    if (balances.some((b) => b.offer && b.offer.rate < 0)) problems.push({ kind: 'offer_rate_below_zero' });
    // Plans (card.ml, level 4): each kind may hold several side by side; a single object or a list is accepted.
    // Deferred { months (at least 6), rate, minPercent, penalty }; promotional { months, rate, afterRate, minPercent, penalty };
    // transfer offer { the same, fee: { flat, percentOf, intoFirst } }. Each purchase or transfer names its plan (0 = the first).
    const list = (x) => x == null ? [] : Array.isArray(x) ? x : [x];
    deferred = list(deferred).map((d) => ({ rate, penalty: true, minPercent: 1, ...d }));
    promo = list(promo).map((p) => ({ afterRate: rate, penalty: true, minPercent: 1, ...p }));
    transferOffer = list(transferOffer).map((x) => ({ afterRate: rate, penalty: true, minPercent: 1, ...x, fee: { flat: 500, percentOf: 5, intoFirst: false, ...(x.fee || {}) } }))
      // months null: no offer (card.ml): each transfer its own balance at afterRate, no end date; rate is not used.
      .map((x) => x.months == null ? { ...x, months: null, rate: x.rate ?? x.afterRate } : x);
    if (deferred.some((d) => d.months < 6)) problems.push({ kind: 'deferred_shorter_than_6_months' });
    if ([...promo, ...transferOffer].some((p) => p.months !== null && p.months < 6)) problems.push({ kind: 'promo_shorter_than_6_months' });
    if ([...deferred, ...promo, ...transferOffer].some((p) => !(p.rate >= 0) || (p.afterRate !== undefined && !(p.afterRate >= 0))) && !problems.some((p) => p.kind === 'rate_below_zero')) problems.push({ kind: 'rate_below_zero' });
    if (transferOffer.some((x) => x.fee.flat < 0 || x.fee.percentOf < 0) && !problems.some((p) => p.kind === 'transaction_fee_below_zero')) problems.push({ kind: 'transaction_fee_below_zero' });
    if (statementRule.kind === 'before') { if (!(statementRule.days >= 21)) problems.push({ kind: 'gap_under_21', days: statementRule.days }); }
    else for (const y of [2024, 2025]) for (let m = 1; m <= 12; m++) {
      const g = fixedGap(y, m, statementRule.day, dueDay);
      if (g < 21 && !problems.some((p) => p.kind === 'due_under_21' && p.month === m)) problems.push({ kind: 'due_under_21', month: m, days: g });
    }
    if (!(minimumInterest >= 0)) problems.push({ kind: 'minimum_interest_below_zero' });
    if (creditCap !== null && !(creditCap >= 0)) problems.push({ kind: 'credit_cap_below_zero' });
    if (!(minimum.floor >= 0)) problems.push({ kind: 'minimum_floor_below_zero' });
    if (!balances.every((b) => b.minPercent >= 0 && b.minPercent <= 100) || [...deferred, ...promo, ...transferOffer].some((p) => !(p.minPercent > 0 && p.minPercent <= 100))) problems.push({ kind: 'minimum_percent_outside_0_to_100' });
    if (clockProblems(cutoff).length) problems.push({ kind: 'time_outside_the_day' });
    else if (cutoff < FIVE_PM) problems.push({ kind: 'cutoff_before_5pm' });
    if (!(lateFeeFirst >= 0 && lateFeeRepeat >= 0 && annualFee >= 0)) problems.push({ kind: 'fee_below_zero' });
    if (lateFeeFirst > SAFE_HARBOR_FIRST || lateFeeRepeat > SAFE_HARBOR_REPEAT) problems.push({ kind: 'late_fee_above_safe_harbor' });
    if (4 * annualFee > limit) problems.push({ kind: 'annual_fee_above_quarter_of_limit' });
    if (penaltyRate !== null && penaltyRate < lowest) problems.push({ kind: 'penalty_rate_below_rate' });
    // When the rate comes down after a clean review (card.ml): 'next' = from the next statement period, or 0-45 days after.
    if (reviewReturn !== 'next' && !(Number.isInteger(reviewReturn) && reviewReturn >= 0 && reviewReturn <= 45)) problems.push({ kind: 'review_return_outside_0_to_45_days' });
    // Grace period (card.ml): 0 = none, or the statements paid in full in a row to get it back (1 or 2). Each due date's
    // deadline must come on or before the next statement day (checked 2024-2035).
    if (grace !== 0 && grace !== 1 && grace !== 2) problems.push({ kind: 'grace_regain_not_1_or_2' });
    else if (grace !== 0) {
      const tt = { statementRule, dueDay };
      for (let y = 2024; y <= 2035; y++) for (let m = 1; m <= 12; m++) {
        const c = closeIn(tt, y, m), [y2, m2] = nextMonth(y, m), c2 = closeIn(tt, y2, m2), due = dueAfterClose(tt, c);
        if (nextBusinessDay(due) > c2) problems.push({ kind: 'grace_deadline_after_next_statement', due });
      }
    }
    return problems.length ? { problems } : { terms: { limit, rate, dueDay, dayBasis, compounding, statementRule, minimumInterest, creditCap, minimum, cutoff, lateFeeFirst, lateFeeRepeat, annualFee, penaltyRate, reviewReturn, grace, balances, equalRates, deferred, deferredRank, promo, transferOffer, plansLeftOutOfGrace, floorOrdinaryOnly, minimumTo, judgedOn } };
  }

  // ---------- dates (rules.ml) ----------
  const dueIn = (t, y, m) => dayNum(y, m, dayIn(y, m, t.dueDay));
  const closeIn = (t, y, m) => t.statementRule.kind === 'before' ? dueIn(t, y, m) - t.statementRule.days : dayNum(y, m, dayIn(y, m, t.statementRule.day));
  function nextCloseAfter(t, d) {
    let [y, m] = ymd(d);
    for (;;) { const c = closeIn(t, y, m); if (c > d) return c; [y, m] = nextMonth(y, m); }
  }
  function dueAfterClose(t, close) {
    if (t.statementRule.kind === 'before') return close + t.statementRule.days;
    let d = close + 1; for (;;) { const [y, m, dd] = ymd(d); if (dd === dayIn(y, m, t.dueDay)) return d; d++; }
  }
  // ---------- makers (card.ml): every value is checked when made; a refusal inside the rules is an engine bug ----------
  function stateProblems(t, f) {
    const ps = [];
    if (f.unpaidInterest < 0 || f.unpaidFees < 0 || f.unpaidFees + f.unpaidInterest > Math.max(0, f.balance)) ps.push('unpaid_interest_outside_balance');
    if (f.accrued < 0) ps.push('built_up_interest_below_zero');
    if (f.periodPurchases < 0 || f.periodPayments < 0 || f.periodLateFees < 0 || f.periodAnnualFees < 0 || f.periodTransactionFees < 0 || f.interestSoFar < 0 || f.cycles < 0) ps.push('period_totals_below_zero');
    if (f.periodFrom > f.nextClose || f.today > f.nextClose) ps.push('next_statement_not_ahead');
    if (t.creditCap !== null && f.balance < -t.creditCap) ps.push('credit_over_cap');
    if (f.dues.reduce((a, d) => a + d.left, 0) > Math.max(0, f.balance)) ps.push('amounts_due_above_balance');
    if (f.dues.some((d, i) => i > 0 && f.dues[i - 1].dueOn > d.dueOn)) ps.push('amounts_due_out_of_order');
    if (f.pending.some((a) => a <= 0)) ps.push('pending_payment_not_above_zero');
    if ((f.stage.kind !== 'normal' && t.penaltyRate === null) || (f.stage.kind === 'penalty' && (f.stage.onTime < 0 || f.stage.onTime > 5))) ps.push('penalty_stage_invalid');
    if (f.chargedOff !== null && f.chargedOff !== undefined && f.chargedOff > f.today) ps.push('charged_off_after_today');
    if (f.paidInARow < 0 || f.paidInARow > 2 || (f.window && f.window.paid < 0) || f.parts.some((p) => p.paid < 0 || p.perDollar < 0 || p.heldNew < 0)) ps.push('grace_values_invalid');
    const sum = (g) => f.parts.reduce((a, p) => a + g(p), 0);
    const n = t.balances.length;
    if (f.parts.length < n || f.parts.some((p, j) => (p.lot !== null) !== (j >= n) || (p.lot && p.lot.built < 0)) || (!t.deferred.length && !t.promo.length && !t.transferOffer.length && f.parts.length > n)
      || f.parts.some((p) => p.lot && !(p.lot.deferred ? t.deferred : p.lot.transfer ? t.transferOffer : t.promo)[p.lot.plan]) || f.parts.some((p) => p.amount < 0 || p.unpaidFees < 0 || p.unpaidInterest < 0 || p.unpaidFees + p.unpaidInterest > p.amount || p.accrued < 0 || p.purchases < 0)
      || sum((p) => p.amount) !== Math.max(0, f.balance) || sum((p) => p.unpaidFees) !== f.unpaidFees || sum((p) => p.unpaidInterest) !== f.unpaidInterest
      || Math.abs(sum((p) => p.accrued) - f.accrued) > 1e-6) ps.push('balances_do_not_match_the_card');
    return ps;
  }
  function statementProblems(f) {
    const ps = [];
    if (f.closedOn < f.from) ps.push('period_ends_before_it_starts');
    if (f.purchases < 0 || f.payments < 0 || f.interest < 0 || f.lateFees < 0 || f.annualFees < 0 || f.transactionFees < 0) ps.push('amount_below_zero');
    if (f.closing !== f.opening + f.purchases - f.payments + f.interest + f.lateFees + f.annualFees + f.transactionFees) ps.push('closing_does_not_add_up');
    if (f.due - f.closedOn < 21) ps.push('due_under_21_days_after_close');
    if (f.minimum < 0 || f.minimum > Math.max(0, f.closing)) ps.push('minimum_outside_0_to_closing');
    if (f.pastDue < 0 || f.pastDue > f.minimum) ps.push('past_due_above_minimum');
    const sum = (g) => f.parts.reduce((a, p) => a + g(p), 0);
    if (sum((p) => p.purchases) !== f.purchases || sum((p) => p.interest) !== f.interest || sum((p) => p.closing) !== Math.max(0, f.closing) || f.parts.some((p) => p.closing < 0)) ps.push('balances_do_not_add_up');
    if (f.interestYear < f.interest || f.feesYear < f.lateFees + f.annualFees + f.transactionFees) ps.push('year_total_below_period');
    return ps;
  }
  const must = (what, ps, v) => { if (ps.length) throw new Error(`engine bug: ${what} ${ps.join(', ')}`); return v; };
  const state = (t, f) => must('state', stateProblems(t, f), f);
  const row = (f) => must('row', f.amount > 0 ? [] : ['row_amount_not_above_zero'], f);
  const due = (f) => must('due', [...(f.left > 0 ? [] : ['due_amount_not_above_zero']), ...(f.dueOn > f.statementClosed ? [] : ['due_not_after_statement']),
    ...(f.deadline === nextBusinessDay(f.dueOn) ? [] : ['deadline_not_next_business_day']), ...(f.left <= f.statementMinimum ? [] : ['due_above_statement_minimum'])], f);
  function openCard(t, on, balance) {
    const f = { openedOn: on, today: on, balance, unpaidFees: 0, unpaidInterest: 0, accrued: 0, periodFrom: on, periodOpening: balance,
      periodPurchases: 0, periodPayments: 0, periodLateFees: 0, periodAnnualFees: 0, periodTransactionFees: 0, nextClose: nextCloseAfter(t, on), statements: [],
      interestSoFar: 0, dues: [], pending: [], cycles: 0, lastLateCycle: null, stage: { kind: 'normal' }, chargedOff: null,
      paidInARow: balance <= 0 ? 2 : 0, inGrace: balance <= 0, window: null,
      parts: t.balances.map((_, i) => ({ ...EMPTY_PART, amount: i === 0 && balance > 0 ? balance : 0 })) };
    const ps = stateProblems(t, f); return ps.length ? { problems: ps } : { state: f };
  }

  // ---------- balances (rules.ml, level 3) ----------
  const EMPTY_PART = { amount: 0, unpaidFees: 0, unpaidInterest: 0, accrued: 0, purchases: 0, onStmt: 0, stmt: 0, paid: 0, perDollar: 0, heldNew: 0, cardFees: 0, lot: null, oldHeld: 0, subject: [], graceHeld: [], stmtDays: [] };
  function put(t, s, parts, credit = Math.max(0, -s.balance)) {
    const owed = parts.reduce((a, p) => a + p.amount, 0);
    return state(t, { ...s, parts, balance: owed > 0 ? owed : -credit, unpaidFees: parts.reduce((a, p) => a + p.unpaidFees, 0),
      unpaidInterest: parts.reduce((a, p) => a + p.unpaidInterest, 0), accrued: parts.reduce((a, p) => a + p.accrued, 0) });
  }
  const useCredit = (credit, amount) => { const c = Math.min(credit, amount); return [amount - c, credit - c]; };

  // ---------- money ----------
  const available = (t, s) => Math.max(0, t.limit - s.balance);
  // A balance's rules (rules.ml rule): the terms' own, or for a deferred purchase D1, D2, ... (A's own rate; grace only after its end).
  function ruleOf(t, s, i) {
    if (i < t.balances.length) return t.balances[i];
    const l = s.parts[i].lot, k = 1 + s.parts.filter((p, j) => j >= t.balances.length && j < i && p.lot && p.lot.deferred === l.deferred && !!p.lot.transfer === !!l.transfer).length;
    const plan = (l.deferred ? t.deferred : l.transfer ? t.transferOffer : t.promo)[l.plan];
    if (l.deferred) return { name: 'D' + k, rate: plan.rate, grace: false, cap: null, fee: null, penalty: plan.penalty, offer: null, minPercent: plan.minPercent };
    if (l.transfer) return { name: 'T' + k, rate: l.ended ? plan.afterRate : plan.rate, grace: false, cap: null, fee: null, penalty: plan.penalty, offer: null, minPercent: plan.minPercent };
    return { name: 'P' + k, rate: l.ended ? plan.afterRate : plan.rate, grace: false, cap: null, fee: null, penalty: plan.penalty, offer: null, minPercent: plan.minPercent };
  }
  const running = (s, i) => { const l = s.parts[i].lot; return !!l && l.deferred && l.holding && !l.ended; };
  const availableIn = (t, s, i) => ruleOf(t, s, i).cap === null ? available(t, s) : Math.min(available(t, s), Math.max(0, ruleOf(t, s, i).cap - s.parts[i].amount) + Math.max(0, -s.balance));
  const payable = (t, s) => t.creditCap === null ? null : Math.max(0, s.balance - s.pending.reduce((a, x) => a + x, 0) + t.creditCap);
  const countsToday = (t, at) => at < t.cutoff;
  // Stages: { kind: 'normal' } | { kind: 'notice', start } | { kind: 'penalty', since, onTime, returnOwed }
  // Each balance's rate today (rules.ml): the penalty rate on every balance in the penalty stage (never below any balance's rate: terms).
  // ... (rules.ml) unless the balance isn't subject to it or its own rate is higher; otherwise its offer's rate while it runs.
  const offerRate = (t, s, i) => { const o = ruleOf(t, s, i).offer; return o && s && s.today < addMonths(s.openedOn, o.months) ? o.rate : null; };
  const rateOf = (t, s, i) => { const b = ruleOf(t, s, i);
    if (s && s.stage.kind === 'penalty' && t.penaltyRate !== null && b.penalty) return Math.max(b.rate, t.penaltyRate);
    const o = offerRate(t, s, i); return o !== null ? o : b.rate; };
  const rateNow = (t, s) => rateOf(t, s, 0);
  const dailyRateOf = (t, s, i) => rateOf(t, s, i) / 100 / t.dayBasis;
  const dailyRate = (t, s) => dailyRateOf(t, s, 0);
  // Card fees go into the lowest-rate balance today; equal rates, the first listed.
  const feePart = () => 0;  // card fees: always A, the purchase balance (rules.ml fee_part)
  // Each balance's daily base (rules.ml part_bases): a credit on the card belongs to the account and offsets no balance's interest.
  const partBases = (t, s) => s.parts.map((p) => t.compounding === 'daily' ? p.amount + p.accrued : Math.max(0, p.amount - p.unpaidInterest - p.unpaidFees));
  const interestBase = (t, s) => partBases(t, s).reduce((a, b) => a + b, 0);

  // ---------- minimum payment ----------
  function countTowardDues(dues, a) {
    const out = [];
    for (const d of dues) { if (a >= d.left) { a -= d.left; continue; } out.push(due({ ...d, left: d.left - a })); a = 0; }
    return out;
  }
  const pastDueOn = (s, d) => s.dues.reduce((a, x) => a + (x.deadline < d ? x.left : 0), 0);
  const roundCents = (x) => Math.round(x);  // every amount to the cent (rules.ml)
  // bases: [[percent, base]] per balance (default: A's percent on the whole); summed, rounded once (rules.ml new_minimum).
  // This statement's interest and late fee added in full; other fees count through the percent (rules.ml).
  function newMinimum(t, closing, interest, lateFees = 0, bases = null) {
    const m = t.minimum;
    if (!bases) bases = [[m.percent, Math.max(0, m.base === 'whole' ? closing : closing - interest - lateFees)]];
    const added = interest + lateFees;
    const pct = roundCents(bases.reduce((a, [p, b]) => a + p / 100 * b, 0) + added);
    return Math.max(m.floor, pct) + (m.addOverLimit ? Math.max(0, closing - t.limit) : 0);
  }

  function borrowIn(t, s, i, a) {
    if (!(i >= 0 && i < t.balances.length)) return { refused: 'no_such_balance' };
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > availableIn(t, s, i)) return { refused: 'over_available', limit: availableIn(t, s, i) };
    const [added, credit] = useCredit(Math.max(0, -s.balance), a);
    let n = put(t, s, s.parts.map((p, j) => j === i ? { ...p, amount: p.amount + added, purchases: p.purchases + a } : p), credit);
    n = state(t, { ...n, periodPurchases: s.periodPurchases + a });
    const rows = [row({ on: s.today, what: 'borrowed', amount: a, balanceAfter: n.balance, part: i })];
    const f = t.balances[i].fee, fee = f ? Math.max(f.flat, Math.round(f.percentOf / 100 * a)) : 0;
    if (fee > 0) { i = f.intoFirst ? 0 : i;
      const [add2, credit2] = useCredit(Math.max(0, -n.balance), fee);
      n = put(t, n, n.parts.map((p, j) => { if (j !== i) return p; const am = p.amount + add2; return { ...p, amount: am, unpaidFees: Math.min(p.unpaidFees + fee, am - p.unpaidInterest) }; }), credit2);
      n = state(t, { ...n, periodTransactionFees: n.periodTransactionFees + fee });
      rows.push(row({ on: s.today, what: 'fee', amount: fee, balanceAfter: n.balance, part: i }));
    }
    return { state: n, rows, row: rows[0] };
  }
  const borrow = (t, s, a) => borrowIn(t, s, 0, a);
  // Where a payment goes (rules.ml, allocate): what meets the minimum still due to the lowest rate first, the rest to the
  // highest first; equal rates in proportion (whole cents, a leftover cent to the first listed); what no balance takes is a credit.
  function split(amounts, order, x) {
    const give = amounts.map(() => 0);
    for (const group of order) {
      const room = (j) => amounts[j] - give[j], total = group.reduce((a, j) => a + room(j), 0);
      if (x <= 0 || total === 0) continue;
      if (x >= total) { for (const j of group) give[j] = amounts[j]; x -= total; continue; }
      const shares = group.map((j) => [j, Math.floor(x * room(j) / total)]);
      for (const [j, sh] of shares) give[j] += sh;
      let left = x - shares.reduce((a, [, sh]) => a + sh, 0);
      for (const j of group) if (left > 0 && room(j) > 0) { const c = Math.min(left, room(j)); give[j] += c; left -= c; }
      x = 0;
    }
    return [give, x];
  }
  // Payment order ranks (rules.ml rank_excess, rank_min): a running deferred balance is 0% for the excess, first in its last
  // two statement periods; for the minimum part 0% or its rate (setting).
  const rankExcess = (t, s, i) => running(s, i) ? (s.today > s.parts[i].lot.lastTwoFrom ? Infinity : 0) : rateOf(t, s, i);
  const rankMin = (t, s, i) => running(s, i) && t.deferredRank === 'zero' ? 0 : rateOf(t, s, i);
  function rateGroups(t, s, lowestFirst, rank) {
    const idx = s.parts.map((_, i) => i);
    let rates = [...new Set(idx.map((i) => rank(i)))].sort((a, b) => a - b);
    if (!lowestFirst) rates = rates.reverse();
    return rates.flatMap((r) => byEnd(t, s, idx.filter((j) => rank(j) === r)));
  }
  // A balance's running end date (its offer's end), and equal rates split by it when set (rules.ml by_end).
  const endOf = (t, s, i) => { const l = s.parts[i].lot; if (l) return l.ended ? null : l.endsOn; const o = ruleOf(t, s, i).offer; if (!o) return null; const e = addMonths(s.openedOn, o.months); return s.today < e ? e : null; };
  function byEnd(t, s, group) {
    if (t.equalRates !== 'soonest') return [group];
    const ends = [...new Set(group.map((j) => endOf(t, s, j)).filter((e) => e !== null))].sort((a, b) => a - b);
    return [...ends.map((e) => group.filter((j) => endOf(t, s, j) === e)), group.filter((j) => endOf(t, s, j) === null)].filter((g) => g.length);
  }
  function allocate(t, s, a) {
    const amounts = s.parts.map((p) => p.amount), dueTotal = s.dues.reduce((x, d) => x + d.left, 0), toMin = Math.min(a, dueTotal);
    const rm = (i) => rankMin(t, s, i), re = (i) => rankExcess(t, s, i);
    const minOrder = t.minimumTo === 'highest' ? rateGroups(t, s, false, rm) : t.minimumTo === 'proportion' ? [amounts.map((_, i) => i)] : rateGroups(t, s, true, rm);
    const high = rateGroups(t, s, false, re), add = (x, y) => x.map((v, j) => v + y[j]), less = (x, y) => x.map((v, j) => v - y[j]);
    if (t.judgedOn !== 'statement') {
      const [g1, left1] = split(amounts, minOrder, toMin);
      const [g2, left2] = split(less(amounts, g1), high, a - toMin + left1);
      return [add(g1, g2), left2];
    }
    const onStmt = s.parts.map((p) => Math.min(p.onStmt, p.amount));
    const [g1, left1] = split(onStmt, minOrder, toMin);
    const [g2, left2] = split(less(onStmt, g1), high, a - toMin + left1);
    const g12 = add(g1, g2), [g3, left3] = split(less(amounts, g12), high, left2);
    return [add(g12, g3), left3];
  }
  function post(t, s, a) {
    const [given, extra] = allocate(t, s, a);
    const parts = s.parts.map((p, j) => { const x = given[j], f = Math.min(x, p.unpaidFees), i = Math.min(x - f, p.unpaidInterest);
      return { ...p, amount: p.amount - x, unpaidFees: p.unpaidFees - f, unpaidInterest: p.unpaidInterest - i, paid: p.paid + x, onStmt: Math.max(0, p.onStmt - x) }; });
    let n = state(t, { ...s, periodPayments: s.periodPayments + a, dues: countTowardDues(s.dues, a), window: s.window ? { ...s.window, paid: s.window.paid + a } : null });
    n = put(t, n, parts, Math.max(0, -s.balance) + extra);
    return { state: n, row: row({ on: s.today, what: 'paid', amount: a, balanceAfter: n.balance }) };
  }
  function pay(t, s, a, at = NOON) {
    if (clockProblems(at).length) return { refused: 'time_outside_the_day' };   // the model can't even make such a time
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    const most = payable(t, s);
    if (most !== null && a > most) return { refused: 'over_credit_cap', limit: most };
    if (countsToday(t, at)) return post(t, s, a);
    return { state: state(t, { ...s, pending: [...s.pending, a] }), row: null, pendingUntil: s.today + 1 };
  }
  // Actions: ['borrow', amount] (first balance), ['borrowIn', amount, i], ['pay', amount, time].
  // The start of a deferred purchase's last two statement periods (rules.ml last_two_from).
  function lastTwoFrom(t, endsOn, from) {
    const cs = []; let c = nextCloseAfter(t, from - 70);
    while (dueAfterClose(t, c) <= endsOn) { cs.push(c); c = nextCloseAfter(t, c); }
    return cs.length >= 2 ? cs[cs.length - 2] : from - 1;
  }
  // A purchase under the deferred plan (rules.ml borrow_deferred): its own new balance.
  function borrowDeferred(t, s, a, plan = 0) {
    const d = t.deferred[plan];
    if (!d) return { refused: 'no_deferred_plan' };
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > available(t, s)) return { refused: 'over_available', limit: available(t, s) };
    const endsOn = addMonths(s.today, d.months);
    const lot = { deferred: true, transfer: false, plan, boughtOn: s.today, endsOn, lastTwoFrom: lastTwoFrom(t, endsOn, s.today), built: 0, holding: s.stage.kind !== 'penalty', ended: false, builtAtClose: 0, subjectHeld: [] };
    const [added, credit] = useCredit(Math.max(0, -s.balance), a);
    let n = put(t, s, [...s.parts, { ...EMPTY_PART, amount: added, purchases: a, lot }], credit);
    n = state(t, { ...n, periodPurchases: s.periodPurchases + a });
    const r = row({ on: s.today, what: 'borrowed', amount: a, balanceAfter: n.balance, part: s.parts.length });
    return { state: n, rows: [r], row: r };
  }
  // A purchase under the promotional plan (rules.ml borrow_promo).
  function borrowPromo(t, s, a, plan = 0) {
    const q = t.promo[plan];
    if (!q) return { refused: 'no_promo_plan' };
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > available(t, s)) return { refused: 'over_available', limit: available(t, s) };
    const endsOn = addMonths(s.today, q.months);
    const lot = { deferred: false, transfer: false, plan, boughtOn: s.today, endsOn, lastTwoFrom: endsOn, built: 0, holding: false, ended: false, builtAtClose: 0, subjectHeld: [] };
    const [added, credit] = useCredit(Math.max(0, -s.balance), a);
    let n = put(t, s, [...s.parts, { ...EMPTY_PART, amount: added, purchases: a, lot }], credit);
    n = state(t, { ...n, periodPurchases: s.periodPurchases + a });
    const r = row({ on: s.today, what: 'borrowed', amount: a, balanceAfter: n.balance, part: s.parts.length });
    return { state: n, rows: [r], row: r };
  }
  // A transfer under the transfer offer (rules.ml transfer_offer): its own balance, its fee on top into it (or A).
  function transferUnderOffer(t, s, a, plan = 0) {
    const x = t.transferOffer[plan];
    if (!x) return { refused: 'no_transfer_offer' };
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > available(t, s)) return { refused: 'over_available', limit: available(t, s) };
    // No offer: the balance starts out as an offer balance does once its offer ends (ordinary, at the rate after).
    const endsOn = x.months === null ? s.today : addMonths(s.today, x.months), i = s.parts.length;
    const lot = { deferred: false, transfer: true, plan, boughtOn: s.today, endsOn, lastTwoFrom: endsOn, built: 0, holding: false, ended: x.months === null, builtAtClose: 0, subjectHeld: [] };
    const [added, credit] = useCredit(Math.max(0, -s.balance), a);
    let n = put(t, s, [...s.parts, { ...EMPTY_PART, amount: added, purchases: a, lot }], credit);
    n = state(t, { ...n, periodPurchases: s.periodPurchases + a });
    const rows = [row({ on: s.today, what: 'borrowed', amount: a, balanceAfter: n.balance, part: i })];
    const fee = Math.max(x.fee.flat, Math.round(x.fee.percentOf / 100 * a));
    if (fee > 0) {
      const j = x.fee.intoFirst ? 0 : i, [add2, credit2] = useCredit(Math.max(0, -n.balance), fee);
      n = put(t, n, n.parts.map((p, k) => { if (k !== j) return p; const am = p.amount + add2; return { ...p, amount: am, unpaidFees: Math.min(p.unpaidFees + fee, am - p.unpaidInterest) }; }), credit2);
      n = state(t, { ...n, periodTransactionFees: n.periodTransactionFees + fee });
      rows.push(row({ on: s.today, what: 'fee', amount: fee, balanceAfter: n.balance, part: j }));
    }
    return { state: n, rows, row: rows[0] };
  }
  const act = (t, s, [kind, a, x]) => s.chargedOff !== null ? { refused: 'charged_off' } : kind === 'borrow' ? borrow(t, s, a) : kind === 'borrowIn' ? borrowIn(t, s, x, a) : kind === 'borrowDeferred' ? borrowDeferred(t, s, a, x || 0) : kind === 'borrowPromo' ? borrowPromo(t, s, a, x || 0) : kind === 'transferOffer' ? transferUnderOffer(t, s, a, x || 0) : pay(t, s, a, x);
  // Charge-off (rules.ml): on the last day of a month, if the oldest unpaid amount is 180 or more days past its due date.
  const chargedOffToday = (s, ended) => ymd(ended + 1)[2] === 1 && s.dues.some((d) => d.left > 0 && ended - d.dueOn >= 180);
  function splitInterest(t, s, exact) {
    const total = Math.round(exact.reduce((a, x) => a + x, 0)), floors = exact.map((x) => Math.floor(x + 1e-9));
    const missing = total - floors.reduce((a, x) => a + x, 0);
    const order = exact.map((x, i) => [i, x - floors[i], x]).sort(([i, fi, xi], [j, fj, xj]) => {
      if (Math.abs(fi - fj) > 1e-9) return fj - fi;
      const ri = rateOf(t, s, i), rj = rateOf(t, s, j);
      return ri !== rj ? rj - ri : Math.abs(xi - xj) > 1e-9 ? xj - xi : i - j; });
    const win = new Set(order.slice(0, Math.max(0, missing)).map(([i]) => i));
    return floors.map((c, i) => win.has(i) ? c + 1 : c);
  }
  const interestCharge = (t, accrued) => { const c = Math.round(accrued); return c > 0 ? Math.max(c, t.minimumInterest) : 0; };

  // ---------- fees ----------
  function chargeFee(t, s, what, amount) {
    const i = feePart(t, s), [added, credit] = useCredit(Math.max(0, -s.balance), amount);
    let n = put(t, s, s.parts.map((p, j) => { if (j !== i) return p; const am = p.amount + added; return { ...p, amount: am, unpaidFees: Math.min(p.unpaidFees + amount, am - p.unpaidInterest), cardFees: p.cardFees + (what === 'late fee' ? amount : 0) }; }), credit);
    n = state(t, what === 'late fee' ? { ...n, periodLateFees: s.periodLateFees + amount } : { ...n, periodAnnualFees: s.periodAnnualFees + amount });
    return { state: n, row: row({ on: s.today, what, amount, balanceAfter: n.balance, part: i }) };
  }
  function anniversary(opened, d) {
    const [oy, om, od] = ymd(opened), [y, m, dd] = ymd(d);
    return m === om && y >= oy && (dd === od || (od === 29 && om === 2 && dd === 28 && daysIn(y, 2) === 28));
  }
  function lateFeeFor(t, s, d) {
    const repeat = s.lastLateCycle !== null && s.cycles - s.lastLateCycle <= 6;
    return Math.min(repeat ? t.lateFeeRepeat : t.lateFeeFirst, d.statementMinimum);
  }
  // Penalty rate stage (rules.ml, update_stage): checked as each day starts, after late fees.
  // { kind: 'normal' } | { kind: 'notice', start } | { kind: 'penalty', since, onTime, streakAlive, nextReview, clean, lowerOn }
  function updateStage(t, s, ended) {
    const today = s.today, st = s.stage;
    const over60 = s.dues.some((d) => d.left > 0 && today - d.dueOn > 60);
    const earliest = (a, b) => (a !== null && a <= b ? a : b);
    let stage = st;
    if (st.kind === 'normal') { if (t.penaltyRate !== null && over60) stage = { kind: 'notice', start: today + 45 }; }
    else if (st.kind === 'notice') { if (st.start <= today) stage = { kind: 'penalty', since: st.start, onTime: 0, streakAlive: true, nextReview: addMonths(st.start, 6), clean: true, lowerOn: null }; }
    else {
      let p = { ...st };
      // Each statement due on or after the increase counts, including a $0 minimum (rules.ml); missed if anything required by its deadline is unpaid.
      const missedNow = s.dues.some((d) => d.deadline <= ended && d.left > 0);
      const counted = s.statements.some((x) => nextBusinessDay(x.due) === ended && x.due >= p.since);
      if (counted && p.streakAlive) {
        if (missedNow) p.streakAlive = false;
        else if (p.onTime + 1 >= 6) { p.onTime = 5; p.lowerOn = earliest(p.lowerOn, s.nextClose + 1); }
        else p.onTime += 1;
      }
      if (over60) p.clean = false;
      if (p.nextReview === today) { if (p.clean) p.lowerOn = earliest(p.lowerOn, t.reviewReturn === 'next' ? s.nextClose + 1 : today + t.reviewReturn); p.nextReview = addMonths(p.nextReview, 6); p.clean = true; }
      stage = p.lowerOn !== null && p.lowerOn <= today ? { kind: 'normal' } : p;
    }
    // Deferred purchases (rules.ml): the penalty starting charges the held interest; its end holds interest again.
    const lots = (f) => put(t, s, s.parts.map((p) => p.lot && p.lot.deferred && !p.lot.ended ? f(p, p.lot) : p));
    if (st.kind === 'notice' && stage.kind === 'penalty') s = lots((p, l) => l.holding ? { ...p, accrued: p.accrued + l.built, oldHeld: p.oldHeld + l.builtAtClose, subject: join(p.subject, l.subjectHeld), lot: { ...l, built: 0, builtAtClose: 0, holding: false, subjectHeld: [] } } : p);
    else if (st.kind === 'penalty' && stage.kind === 'normal') s = lots((p, l) => ({ ...p, lot: { ...l, holding: true } }));
    return state(t, { ...s, stage });
  }
  // A deferred purchase's end date (rules.ml end_lots): paid to $0, the held interest is dropped; otherwise it is all charged.
  function endLots(t, s) {
    const due = (p) => p.lot && !p.lot.ended && p.lot.endsOn === s.today;
    if (!s.parts.some(due)) return s;
    return put(t, s, s.parts.map((p) => due(p) && !p.lot.deferred ? { ...p, lot: { ...p.lot, ended: true } } : due(p) ? { ...p, accrued: p.accrued + (p.amount > 0 ? p.lot.built : 0), oldHeld: p.oldHeld + (p.amount > 0 ? p.lot.builtAtClose : 0), subject: p.amount > 0 ? join(p.subject, p.lot.subjectHeld) : p.subject, lot: { ...p.lot, built: 0, builtAtClose: 0, holding: false, ended: true, subjectHeld: [] } } : p));
  }

  // End of a day (rules.ml): interest builds up; annual fee on the opening day and anniversaries; the statement closes on its
  // day; then the next day starts: late fees for deadlines that just passed unpaid, then payments made after the cut-off.
  // Grace period (rules.ml): the day's interest; held between a statement's close and its deadline, settled on the deadline.
  // By-rate lists [[annual rate, amount]] in order of first use (rules.ml bump, join).
  const bump = (l, r, x) => l.some(([k]) => k === r) ? l.map(([k, v]) => k === r ? [k, v + x] : [k, v]) : [...l, [r, x]];
  const join = (l, m) => m.reduce((a, [r, x]) => bump(a, r, x), l);
  function accrue(t, s) {
    const bases = partBases(t, s), w = s.window;
    const parts = s.parts.map((p, i) => {
      const r = dailyRateOf(t, s, i), apr = rateOf(t, s, i), base = bases[i], l = p.lot;
      if (running(s, i)) { const b = Math.max(0, p.amount - p.unpaidInterest - p.unpaidFees); /* held interest earns none itself (rules.ml) */ return { ...p, lot: { ...l, built: l.built + b * r, subjectHeld: bump(l.subjectHeld, apr, b) } }; }
      if (!(ruleOf(t, s, i).grace && t.grace !== 0)) return { ...p, accrued: p.accrued + base * r, subject: bump(p.subject, apr, base) };
      if (!w) return s.inGrace ? p : { ...p, accrued: p.accrued + base * r, subject: bump(p.subject, apr, base) };
      let owed = Math.max(0, p.stmt - p.paid);
      if (t.compounding !== 'daily') owed = Math.max(0, owed - p.unpaidInterest - p.unpaidFees);
      const part = Math.min(base, owed), added = base - part + (t.compounding === 'daily' ? p.heldNew : 0);
      return { ...p, accrued: p.accrued + (w.holdsStatement ? 0 : part * r) + (w.holdsNew ? 0 : added * r),
        perDollar: w.holdsStatement ? p.perDollar + (t.compounding === 'daily' ? (1 + p.perDollar) * r : r) : p.perDollar,
        heldNew: w.holdsNew ? p.heldNew + added * r : p.heldNew,
        subject: (() => { const x = (w.holdsStatement ? 0 : part) + (w.holdsNew ? 0 : added); return x > 0 ? bump(p.subject, apr, x) : p.subject; })(),
        stmtDays: w.holdsStatement ? bump(p.stmtDays, apr, 1) : p.stmtDays,
        graceHeld: w.holdsNew && added > 0 ? bump(p.graceHeld, apr, added) : p.graceHeld };
    });
    return put(t, s, parts);
  }
  const clearWindow = (p) => ({ ...p, stmt: 0, paid: 0, perDollar: 0, heldNew: 0, graceHeld: [], stmtDays: [] });
  function settle(t, s) {
    const w = s.window;
    if (t.grace === 0 || !w || w.deadline !== s.today) return s;
    if (w.paid >= w.statement) { const n = Math.min(2, s.paidInARow + 1); s = put(t, s, s.parts.map(clearWindow)); return state(t, { ...s, paidInARow: n, inGrace: n >= t.grace, window: null }); }
    const parts = s.parts.map((p, i) => {
      if (!ruleOf(t, s, i).grace) return clearWindow(p);
      let left = Math.max(0, p.stmt - p.paid);
      if (t.compounding !== 'daily') left = Math.max(0, p.stmt - p.paid - p.unpaidInterest - p.unpaidFees);
      // the held days now count as charged (rules.ml settle)
      let subject = join(p.subject, p.graceHeld);
      if (w.holdsStatement) subject = join(subject, p.stmtDays.map(([r, n]) => [r, left * n]));
      return clearWindow({ ...p, accrued: p.accrued + p.heldNew + (w.holdsStatement ? left * p.perDollar : 0), subject });
    });
    s = put(t, s, parts);
    return state(t, { ...s, paidInARow: 0, inGrace: false, window: null });
  }
  const openWindow = (t, s, closing, deadline) => t.grace === 0 ? null
    : { statement: closing, deadline, paid: 0, holdsStatement: s.inGrace, holdsNew: s.paidInARow + 1 >= t.grace };

  function endOfDay(t, s) {
    if (s.chargedOff !== null) return { state: s, rows: [], statement: null };
    s = accrue(t, s);
    s = settle(t, s);
    s = endLots(t, s);
    const rows = []; let statement = null;
    if (t.annualFee > 0 && anniversary(s.openedOn, s.today)) { const r = chargeFee(t, s, 'annual fee', t.annualFee); s = r.state; rows.push(r.row); }
    if (s.today === s.nextClose) {
      // Each balance's interest rounded and charged to it (its own row); the minimum interest charge tops up the total in the fee balance.
      // Rounded once on the total, split by the largest dropped fractions (rules.ml split_interest).
      let charges = splitInterest(t, s, s.parts.map((p) => p.accrued));
      const total = charges.reduce((a, c) => a + c, 0), fp = feePart(t, s);
      if (total > 0 && total < t.minimumInterest) charges = charges.map((c, j) => j === fp ? c + t.minimumInterest - total : c);
      // A credit pays these charges as they post: highest rate on the statement day first, equal rates by the setting (rules.ml).
      const [covered, left] = split(charges, rateGroups(t, s, false, (i) => rateOf(t, s, i)), Math.max(0, -s.balance));
      let credit = left, running = s.balance;
      const interestRows = [];
      const charged = s.parts.map((p, j) => { const c = charges[j], added = c - covered[j]; running += c;
        if (c > 0) interestRows.push(row({ on: s.today, what: 'interest', amount: c, balanceAfter: running, part: j }));
        const amount = p.amount + added; return { ...p, amount, unpaidInterest: Math.min(p.unpaidInterest + added, amount - p.unpaidFees) }; });
      const interest = charges.reduce((a, c) => a + c, 0), balance = s.balance + interest, dueOn = dueAfterClose(t, s.today);
      const pastDue = pastDueOn(s, s.today + 1), already = s.dues.reduce((a, x) => a + x.left, 0);
      // Held interest from earlier periods counts as balance, not this statement's interest (rules.ml).
      // Only what is still unpaid comes out of the base and is added in full (rules.ml).
      const fresh_i = s.parts.map((p, j) => Math.max(0, charges[j] - Math.min(charges[j], Math.round(p.oldHeld)) - covered[j]));
      const lateLeft = charged.map((p) => Math.min(p.cardFees, p.unpaidFees));
      const bases = charged.map((p, j) => [ruleOf(t, s, j).minPercent, Math.max(0, t.minimum.base === 'whole' ? p.amount : p.amount - fresh_i[j] - lateLeft[j])]);
      const inPlan = (p) => !!p.lot && !p.lot.ended, m = t.minimum;
      const splitFloor = t.floorOrdinaryOnly && charged.some(inPlan);
      let formula, ordPart = null;
      if (balance <= 0) formula = 0;
      else if (!splitFloor) formula = newMinimum(t, balance, fresh_i.reduce((a, c) => a + c, 0), lateLeft.reduce((a, c) => a + c, 0), bases);
      else {
        const ord = charged.map((p, j) => j).filter((j) => !inPlan(charged[j])), dfr = charged.map((p, j) => j).filter((j) => inPlan(charged[j]));
        const owedOrd = ord.reduce((a, j) => a + charged[j].amount, 0), intOrd = ord.reduce((a, j) => a + fresh_i[j], 0), intDfr = dfr.reduce((a, j) => a + fresh_i[j], 0);
        const added = intOrd + ord.reduce((a, j) => a + lateLeft[j], 0);
        // worked out exactly and rounded once, on the total (rules.ml)
        const pct = ord.reduce((a, j) => a + bases[j][0] / 100 * bases[j][1], 0) + added;
        const ordMin = Math.min(Math.max(m.floor, pct), owedOrd);
        const dfrMin = dfr.reduce((a, j) => a + bases[j][0] / 100 * bases[j][1], 0) + intDfr;
        const together = roundCents(ordMin + dfrMin);
        formula = together + (m.addOverLimit ? Math.max(0, balance - t.limit) : 0);
        ordPart = { ord, dfr, owedOrd, pct, ordMin, dfrMin, together };
      }
      const fresh = balance <= 0 ? 0 : Math.min(formula, Math.max(0, balance - already));
      const minimum = pastDue + fresh;
      const days = s.today - s.periodFrom + 1;
      // earlier statements closed in this calendar year (rules.ml; 1026.7(b)(6))
      const thisYear = (f) => s.statements.reduce((a, x) => ymd(x.closedOn)[0] === ymd(s.today)[0] ? a + f(x) : a, 0);
      const dues = fresh > 0 ? [...s.dues, due({ statementClosed: s.today, dueOn, deadline: deadlineFor(dueOn), left: fresh, statementMinimum: minimum })] : s.dues;
      statement = { from: s.periodFrom, closedOn: s.today, opening: s.periodOpening, purchases: s.periodPurchases, payments: s.periodPayments,
        interest, lateFees: s.periodLateFees, annualFees: s.periodAnnualFees, transactionFees: s.periodTransactionFees, closing: balance, due: dueOn, pastDue, minimum,
        interestYear: interest + thisYear((x) => x.interest), feesYear: s.periodLateFees + s.periodAnnualFees + s.periodTransactionFees + thisYear((x) => x.lateFees + x.annualFees + x.transactionFees),
        parts: charged.map((p, j) => ({ purchases: p.purchases, interest: charges[j], closing: p.amount, rate: rateOf(t, s, j), subject: p.subject.map(([r, x]) => [r, roundCents(x / days)]).filter(([, a]) => a > 0), ...(p.lot && !p.lot.ended ? (p.lot.deferred ? { payBy: p.lot.endsOn } : { promoEnds: p.lot.endsOn }) : {}) })) };  // payBy: a running deferred balance's pay-in-full date (rules.ml part_pay_by; 12 CFR 1026.7(b)(14)); promoEnds: game only
      // How the minimum was worked out (the game shows it; not on a real statement, and not part of the model's statement).
      const workings = { bases, formula, fresh, cappedBy: balance - already, freshInterest: fresh_i, lateLeft: lateLeft.reduce((a, c) => a + c, 0), ordPart };
      must('statement', statementProblems(statement), statement);
      statement.workings = workings;
      // The amount to pay in full for the grace period (rules.ml to_pay).
      let toPay = balance;
      if (t.plansLeftOutOfGrace) {  // less each plan balance, plus its share rounded once with the others; never below the minimum (rules.ml)
        let owed = 0, shares = 0;
        charged.forEach((p, j) => { if (p.lot && !p.lot.ended && p.lot.endsOn >= dueOn) { owed += p.amount; shares += Math.min(p.amount, bases[j][0] / 100 * bases[j][1] + fresh_i[j]); } });
        toPay = Math.max(Math.min(minimum, balance), Math.max(0, balance - owed + roundCents(shares)));
      }
      statement.toPay = toPay;
      const window = openWindow(t, s, toPay, deadlineFor(dueOn));
      s = put(t, s, charged.map((p) => ({ ...clearWindow(p), accrued: 0, purchases: 0, onStmt: p.amount, cardFees: 0, oldHeld: 0, subject: [], lot: p.lot ? { ...p.lot, builtAtClose: p.lot.built, subjectHeld: [] } : null, stmt: window ? p.amount : 0 })), credit);
      s = state(t, { ...s,
        periodFrom: s.today + 1, periodOpening: balance, periodPurchases: 0, periodPayments: 0, periodLateFees: 0, periodAnnualFees: 0, periodTransactionFees: 0,
        nextClose: nextCloseAfter(t, s.today), statements: [statement, ...s.statements], interestSoFar: s.interestSoFar + interest, dues, cycles: s.cycles + 1,
        window });
      rows.push(...interestRows);
    }
    const ended = s.today, pending = s.pending;
    s = state(t, { ...s, today: ended + 1, pending: [] });
    for (const d of s.dues) if (d.deadline === ended && d.left > 0) {
      const amount = lateFeeFor(t, s, d);
      if (amount > 0) { const r = chargeFee(t, s, 'late fee', amount); s = state(t, { ...r.state, lastLateCycle: r.state.cycles }); rows.push(r.row); }
    }
    s = updateStage(t, s, ended);
    const off = chargedOffToday(s, ended);
    for (const a of pending) { const r = post(t, s, a); s = r.state; rows.push(r.row); }
    if (off) s = state(t, { ...s, chargedOff: ended });
    return { state: s, rows, statement };
  }

  function runDay(t, s, actions) {
    const rows = [], refused = [];
    for (const a of actions) {
      const r = act(t, s, a);
      if (r.refused) refused.push({ action: a, why: r.refused, limit: r.limit }); else { s = r.state; if (r.rows) rows.push(...r.rows); else if (r.row) rows.push(r.row); }
    }
    const e = endOfDay(t, s);
    return { state: e.state, rows: rows.concat(e.rows), refused, statement: e.statement };
  }

  // ---------- repayment disclosures (rules.ml pay_off, repayment; 12 CFR 1026.7(b)(12), Appendix M1) ----------
  // Runs the card forward from a statement's close: no new borrowing; on each statement's due date, at noon, one payment
  // (the minimum due, or a fixed amount but never less than it, never more than the balance), until a statement closes
  // owing nothing. null: never (for 12 payments in a row the balance did not fall from one payment to the next; or not paid off
  // within 100 years; or the limit was passed).
  function payOff(t, s, fixed, limit) {
    const lastDay = s.today + 100 * 366; let n = 0, total = 0, stuck = 0; const hist = [];
    for (;;) {
      if (s.today > lastDay || n > limit) return null;
      const x = s.statements[0], dueToday = !!x && x.due === s.today, owed = s.dues.reduce((a, d) => a + d.left, 0);
      const amount = dueToday && s.balance > 0 ? Math.min(s.balance, Math.max(fixed, owed)) : 0;
      if (amount > 0) { const r = pay(t, s, amount, NOON); if (!r.refused) { const up = hist.length > 0 && r.state.balance >= hist[0]; s = r.state; n++; total += amount; hist.unshift(s.balance); stuck = up ? stuck + 1 : 0; } }
      if (stuck >= 12) return null;
      const e = runDay(t, s, []); s = e.state;
      if (e.statement && e.statement.closing <= 0) return { n, total };
    }
  }
  const shownYears = (m) => Math.floor((m + 6) / 12);   // months under 2 years, else years to the nearest (1026.7(b)(12)(i)(B))
  // s: the state just after a statement closed. null: no box (1026.7(b)(12)(v)).
  function repayment(t, s) {
    if (!s.statements.length) return null;
    const [x, ...prev] = s.statements, full = (y) => y.payments >= y.opening;
    if (x.closing <= 0 || x.minimum >= x.closing || (prev.length >= 2 && full(prev[0]) && full(prev[1]))) return null;
    const mins = payOff(t, s, 0, Infinity);
    const threeYear = () => { let lo = 1, hi = 2 * x.closing;
      while (lo < hi) { const mid = Math.floor((lo + hi) / 2); if (payOff(t, s, mid, 36)) hi = mid; else lo = mid + 1; }
      const r = payOff(t, s, lo, 36); return r ? [lo, r.total] : null; };
    if (!mins) return { months: null, total: 0, three: threeYear() };
    let three = null;
    if (mins.n >= 24 && shownYears(mins.n) > 3) { const r = threeYear(); if (r && r[0] >= x.minimum) three = r; }
    return { months: mins.n, total: mins.total, three };
  }
  const api = { repayment, payOff, shownYears, addMonths, ruleOf, running, borrowDeferred, borrowPromo, transferUnderOffer, lastTwoFrom, chargedOffToday, act, rateNow, rateOf, availableIn, borrowIn, feePart, SAFE_HARBOR_FIRST, SAFE_HARBOR_REPEAT, anniversary, makeClock, FIVE_PM, NOON, isBusinessDay, deadlineFor, countsToday, DEFAULT_MINIMUM, newMinimum, pastDueOn, makeTerms, openCard, available, payable, borrow, pay, endOfDay, runDay, dailyRate, nextCloseAfter, dueAfterClose, dayNum, ymd, iso };
  if (typeof module !== 'undefined') module.exports = api; else root.CardEngine = api;
})(this);
