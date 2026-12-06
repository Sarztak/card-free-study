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
  const DEFAULT_MINIMUM = { floor: 3500, percent: 1, base: 'without', addInterest: true, addLateFees: true, addAnnualFee: true, rounding: 'up', addOverLimit: false };
  // Fees (card.ml): late fee safe harbor $30 first / $41 repeat (last confirmed; 12 CFR 1026.52(b)); annual fee at most 25% of the limit (1026.52(a)).
  const SAFE_HARBOR_FIRST = 3000, SAFE_HARBOR_REPEAT = 4100;
  // Times of day are minutes after midnight in the issuer's time zone; the cut-off may not be earlier than 5 p.m.
  // Time maker (Card.Clock): a time of day is whole minutes from 0:00 to 23:59; anything else is refused.
  const clockProblems = (m) => Number.isInteger(m) && m >= 0 && m < 24 * 60 ? [] : ['time_outside_the_day'];
  const makeClock = (hour, minute) => { const m = hour * 60 + minute;
    return Number.isInteger(hour) && Number.isInteger(minute) && hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59 ? { minutes: m } : { problems: ['time_outside_the_day'] }; };
  const FIVE_PM = 17 * 60, NOON = 12 * 60;
  function makeTerms({ limit, rate, dueDay, dayBasis = 360, compounding = 'daily', statementRule = { kind: 'before', days: 25 }, minimumInterest = 0, creditCap = null, minimum = DEFAULT_MINIMUM, cutoff = FIVE_PM, lateFeeFirst = SAFE_HARBOR_FIRST, lateFeeRepeat = SAFE_HARBOR_REPEAT, annualFee = 0, penaltyRate, reviewReturn = 'next', grace = 1 }) {
    // Penalty rate (card.ml): default 29.99%, none when the card's rate is already that high; null = no penalty rate.
    if (penaltyRate === undefined) penaltyRate = rate < 29.99 ? 29.99 : null;
    const problems = [];
    if (!(limit > 0)) problems.push({ kind: 'limit_not_above_zero' });
    if (!(rate >= 0)) problems.push({ kind: 'rate_below_zero' });
    if (statementRule.kind === 'before') { if (!(statementRule.days >= 21)) problems.push({ kind: 'gap_under_21', days: statementRule.days }); }
    else for (const y of [2024, 2025]) for (let m = 1; m <= 12; m++) {
      const g = fixedGap(y, m, statementRule.day, dueDay);
      if (g < 21 && !problems.some((p) => p.kind === 'due_under_21' && p.month === m)) problems.push({ kind: 'due_under_21', month: m, days: g });
    }
    if (!(minimumInterest >= 0)) problems.push({ kind: 'minimum_interest_below_zero' });
    if (creditCap !== null && !(creditCap >= 0)) problems.push({ kind: 'credit_cap_below_zero' });
    if (!(minimum.floor >= 0)) problems.push({ kind: 'minimum_floor_below_zero' });
    if (!(minimum.percent >= 0 && minimum.percent <= 100)) problems.push({ kind: 'minimum_percent_outside_0_to_100' });
    if (clockProblems(cutoff).length) problems.push({ kind: 'time_outside_the_day' });
    else if (cutoff < FIVE_PM) problems.push({ kind: 'cutoff_before_5pm' });
    if (!(lateFeeFirst >= 0 && lateFeeRepeat >= 0 && annualFee >= 0)) problems.push({ kind: 'fee_below_zero' });
    if (lateFeeFirst > SAFE_HARBOR_FIRST || lateFeeRepeat > SAFE_HARBOR_REPEAT) problems.push({ kind: 'late_fee_above_safe_harbor' });
    if (4 * annualFee > limit) problems.push({ kind: 'annual_fee_above_quarter_of_limit' });
    if (penaltyRate !== null && penaltyRate < rate) problems.push({ kind: 'penalty_rate_below_rate' });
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
    return problems.length ? { problems } : { terms: { limit, rate, dueDay, dayBasis, compounding, statementRule, minimumInterest, creditCap, minimum, cutoff, lateFeeFirst, lateFeeRepeat, annualFee, penaltyRate, reviewReturn, grace } };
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
    if (f.periodPurchases < 0 || f.periodPayments < 0 || f.periodLateFees < 0 || f.periodAnnualFees < 0 || f.interestSoFar < 0 || f.cycles < 0) ps.push('period_totals_below_zero');
    if (f.periodFrom > f.nextClose || f.today > f.nextClose) ps.push('next_statement_not_ahead');
    if (t.creditCap !== null && f.balance < -t.creditCap) ps.push('credit_over_cap');
    if (f.dues.reduce((a, d) => a + d.left, 0) > Math.max(0, f.balance)) ps.push('amounts_due_above_balance');
    if (f.dues.some((d, i) => i > 0 && f.dues[i - 1].dueOn > d.dueOn)) ps.push('amounts_due_out_of_order');
    if (f.pending.some((a) => a <= 0)) ps.push('pending_payment_not_above_zero');
    if ((f.stage.kind !== 'normal' && t.penaltyRate === null) || (f.stage.kind === 'penalty' && (f.stage.onTime < 0 || f.stage.onTime > 5))) ps.push('penalty_stage_invalid');
    if (f.chargedOff !== null && f.chargedOff !== undefined && f.chargedOff > f.today) ps.push('charged_off_after_today');
    if (f.paidInARow < 0 || f.paidInARow > 2 || (f.window && (f.window.paid < 0 || f.window.perDollar < 0 || f.window.heldNew < 0))) ps.push('grace_values_invalid');
    return ps;
  }
  function statementProblems(f) {
    const ps = [];
    if (f.closedOn < f.from) ps.push('period_ends_before_it_starts');
    if (f.purchases < 0 || f.payments < 0 || f.interest < 0 || f.lateFees < 0 || f.annualFees < 0) ps.push('amount_below_zero');
    if (f.closing !== f.opening + f.purchases - f.payments + f.interest + f.lateFees + f.annualFees) ps.push('closing_does_not_add_up');
    if (f.due - f.closedOn < 21) ps.push('due_under_21_days_after_close');
    if (f.minimum < 0 || f.minimum > Math.max(0, f.closing)) ps.push('minimum_outside_0_to_closing');
    if (f.pastDue < 0 || f.pastDue > f.minimum) ps.push('past_due_above_minimum');
    return ps;
  }
  const must = (what, ps, v) => { if (ps.length) throw new Error(`engine bug: ${what} ${ps.join(', ')}`); return v; };
  const state = (t, f) => must('state', stateProblems(t, f), f);
  const row = (f) => must('row', f.amount > 0 ? [] : ['row_amount_not_above_zero'], f);
  const due = (f) => must('due', [...(f.left > 0 ? [] : ['due_amount_not_above_zero']), ...(f.dueOn > f.statementClosed ? [] : ['due_not_after_statement']),
    ...(f.deadline === nextBusinessDay(f.dueOn) ? [] : ['deadline_not_next_business_day']), ...(f.left <= f.statementMinimum ? [] : ['due_above_statement_minimum'])], f);
  function openCard(t, on, balance) {
    const f = { openedOn: on, today: on, balance, unpaidFees: 0, unpaidInterest: 0, accrued: 0, periodFrom: on, periodOpening: balance,
      periodPurchases: 0, periodPayments: 0, periodLateFees: 0, periodAnnualFees: 0, nextClose: nextCloseAfter(t, on), statements: [],
      interestSoFar: 0, dues: [], pending: [], cycles: 0, lastLateCycle: null, stage: { kind: 'normal' }, chargedOff: null,
      paidInARow: balance <= 0 ? 2 : 0, inGrace: balance <= 0, window: null };
    const ps = stateProblems(t, f); return ps.length ? { problems: ps } : { state: f };
  }

  // ---------- money ----------
  const available = (t, s) => Math.max(0, t.limit - s.balance);
  const payable = (t, s) => t.creditCap === null ? null : Math.max(0, s.balance - s.pending.reduce((a, x) => a + x, 0) + t.creditCap);
  const countsToday = (t, at) => at < t.cutoff;
  // Stages: { kind: 'normal' } | { kind: 'notice', start } | { kind: 'penalty', since, onTime, returnOwed }
  const rateNow = (t, s) => s && s.stage.kind === 'penalty' && t.penaltyRate !== null ? t.penaltyRate : t.rate;
  const dailyRate = (t, s) => rateNow(t, s) / 100 / t.dayBasis;
  const interestBase = (t, s) => Math.max(0, t.compounding === 'daily' ? s.balance + s.accrued : s.balance - s.unpaidInterest - s.unpaidFees);

  // ---------- minimum payment ----------
  function countTowardDues(dues, a) {
    const out = [];
    for (const d of dues) { if (a >= d.left) { a -= d.left; continue; } out.push(due({ ...d, left: d.left - a })); a = 0; }
    return out;
  }
  const pastDueOn = (s, d) => s.dues.reduce((a, x) => a + (x.deadline < d ? x.left : 0), 0);
  const roundCents = (r, x) => r === 'up' ? 100 * Math.ceil(x / 100 - 1e-9) : r === 'down' ? 100 * Math.floor(x / 100 + 1e-9) : Math.round(x);
  function newMinimum(t, closing, interest, lateFees = 0, annualFees = 0) {
    const m = t.minimum, base = Math.max(0, m.base === 'whole' ? closing : closing - interest - lateFees - annualFees);
    const added = (m.addInterest ? interest : 0) + (m.addLateFees ? lateFees : 0) + (m.addAnnualFee ? annualFees : 0);
    const pct = roundCents(m.rounding, m.percent / 100 * base + added);
    return Math.max(m.floor, pct) + (m.addOverLimit ? Math.max(0, closing - t.limit) : 0);
  }

  function borrow(t, s, a) {
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > available(t, s)) return { refused: 'over_available', limit: available(t, s) };
    const n = state(t, { ...s, balance: s.balance + a, periodPurchases: s.periodPurchases + a });
    return { state: n, row: row({ on: s.today, what: 'borrowed', amount: a, balanceAfter: n.balance }) };
  }
  function post(t, s, a) {
    const f = Math.min(a, s.unpaidFees), i = Math.min(a - f, s.unpaidInterest);
    const n = state(t, { ...s, balance: s.balance - a, unpaidFees: s.unpaidFees - f, unpaidInterest: s.unpaidInterest - i, periodPayments: s.periodPayments + a, dues: countTowardDues(s.dues, a),
      window: s.window ? { ...s.window, paid: s.window.paid + a } : null });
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
  const act = (t, s, [kind, a, at]) => s.chargedOff !== null ? { refused: 'charged_off' } : kind === 'borrow' ? borrow(t, s, a) : pay(t, s, a, at);
  // Charge-off (rules.ml): on the last day of a month, if the oldest unpaid amount is 180 or more days past its due date.
  const chargedOffToday = (s, ended) => ymd(ended + 1)[2] === 1 && s.dues.some((d) => d.left > 0 && ended - d.dueOn >= 180);
  const interestCharge = (t, accrued) => { const c = Math.round(accrued); return c > 0 ? Math.max(c, t.minimumInterest) : 0; };

  // ---------- fees ----------
  function chargeFee(t, s, what, amount) {
    const balance = s.balance + amount, unpaidFees = Math.min(s.unpaidFees + amount, Math.max(0, balance - s.unpaidInterest));
    const n = state(t, what === 'late fee' ? { ...s, balance, unpaidFees, periodLateFees: s.periodLateFees + amount } : { ...s, balance, unpaidFees, periodAnnualFees: s.periodAnnualFees + amount });
    return { state: n, row: row({ on: s.today, what, amount, balanceAfter: n.balance }) };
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
    return state(t, { ...s, stage });
  }

  // End of a day (rules.ml): interest builds up; annual fee on the opening day and anniversaries; the statement closes on its
  // day; then the next day starts: late fees for deadlines that just passed unpaid, then payments made after the cut-off.
  // Grace period (rules.ml): the day's interest; held between a statement's close and its deadline, settled on the deadline.
  function accrue(t, s) {
    const r = dailyRate(t, s), base = interestBase(t, s), w = s.window;
    if (t.grace === 0) return state(t, { ...s, accrued: s.accrued + base * r });
    if (!w) return s.inGrace ? s : state(t, { ...s, accrued: s.accrued + base * r });
    let owed = Math.max(0, w.statement - w.paid);
    if (t.compounding !== 'daily') owed = Math.max(0, owed - s.unpaidInterest - s.unpaidFees);
    const part = Math.min(base, owed), added = base - part + (t.compounding === 'daily' ? w.heldNew : 0);
    const accrued = s.accrued + (w.holdsStatement ? 0 : part * r) + (w.holdsNew ? 0 : added * r);
    const perDollar = w.holdsStatement ? w.perDollar + (t.compounding === 'daily' ? (1 + w.perDollar) * r : r) : w.perDollar;
    const heldNew = w.holdsNew ? w.heldNew + added * r : w.heldNew;
    return state(t, { ...s, accrued, window: { ...w, perDollar, heldNew } });
  }
  function settle(t, s) {
    const w = s.window;
    if (t.grace === 0 || !w || w.deadline !== s.today) return s;
    if (w.paid >= w.statement) { const n = Math.min(2, s.paidInARow + 1); return state(t, { ...s, paidInARow: n, inGrace: n >= t.grace, window: null }); }
    let left = w.statement - w.paid;
    if (t.compounding !== 'daily') left = Math.max(0, left - s.unpaidInterest - s.unpaidFees);
    const kept = w.heldNew + (w.holdsStatement ? left * w.perDollar : 0);
    return state(t, { ...s, accrued: s.accrued + kept, paidInARow: 0, inGrace: false, window: null });
  }
  const openWindow = (t, s, closing, deadline) => t.grace === 0 ? null
    : { statement: closing, deadline, paid: 0, holdsStatement: s.inGrace, perDollar: 0, holdsNew: s.paidInARow + 1 >= t.grace, heldNew: 0 };

  function endOfDay(t, s) {
    if (s.chargedOff !== null) return { state: s, rows: [], statement: null };
    s = accrue(t, s);
    s = settle(t, s);
    const rows = []; let statement = null;
    if (t.annualFee > 0 && anniversary(s.openedOn, s.today)) { const r = chargeFee(t, s, 'annual fee', t.annualFee); s = r.state; rows.push(r.row); }
    if (s.today === s.nextClose) {
      const interest = interestCharge(t, s.accrued), balance = s.balance + interest, dueOn = dueAfterClose(t, s.today);
      const pastDue = pastDueOn(s, s.today + 1), already = s.dues.reduce((a, x) => a + x.left, 0);
      const fresh = balance <= 0 ? 0 : Math.min(newMinimum(t, balance, interest, s.periodLateFees, s.periodAnnualFees), Math.max(0, balance - already));
      const minimum = pastDue + fresh;
      const dues = fresh > 0 ? [...s.dues, due({ statementClosed: s.today, dueOn, deadline: deadlineFor(dueOn), left: fresh, statementMinimum: minimum })] : s.dues;
      statement = { from: s.periodFrom, closedOn: s.today, opening: s.periodOpening, purchases: s.periodPurchases, payments: s.periodPayments,
        interest, lateFees: s.periodLateFees, annualFees: s.periodAnnualFees, closing: balance, due: dueOn, pastDue, minimum };
      must('statement', statementProblems(statement), statement);
      s = state(t, { ...s, balance, unpaidInterest: Math.min(s.unpaidInterest + interest, Math.max(0, balance - s.unpaidFees)), accrued: 0,
        periodFrom: s.today + 1, periodOpening: balance, periodPurchases: 0, periodPayments: 0, periodLateFees: 0, periodAnnualFees: 0,
        nextClose: nextCloseAfter(t, s.today), statements: [statement, ...s.statements], interestSoFar: s.interestSoFar + interest, dues, cycles: s.cycles + 1,
        window: openWindow(t, s, balance, deadlineFor(dueOn)) });
      if (interest > 0) rows.push(row({ on: s.today, what: 'interest', amount: interest, balanceAfter: balance }));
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
      if (r.refused) refused.push({ action: a, why: r.refused, limit: r.limit }); else { s = r.state; if (r.row) rows.push(r.row); }
    }
    const e = endOfDay(t, s);
    return { state: e.state, rows: rows.concat(e.rows), refused, statement: e.statement };
  }

  const api = { chargedOffToday, act, rateNow, SAFE_HARBOR_FIRST, SAFE_HARBOR_REPEAT, anniversary, makeClock, FIVE_PM, NOON, isBusinessDay, deadlineFor, countsToday, DEFAULT_MINIMUM, newMinimum, pastDueOn, makeTerms, openCard, available, payable, borrow, pay, endOfDay, runDay, dailyRate, nextCloseAfter, dueAfterClose, dayNum, ymd, iso };
  if (typeof module !== 'undefined') module.exports = api; else root.CardEngine = api;
})(this);
