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

  // Same refusals as Card.Terms.make; fixed-day cards are checked in every month of a leap and a common year.
  function fixedGap(y, m, sDay, dDay) {
    const s = dayIn(y, m, sDay), dSame = dayIn(y, m, dDay);
    if (dSame > s) return dSame - s;
    const [y2, m2] = nextMonth(y, m); return daysIn(y, m) - s + dayIn(y2, m2, dDay);
  }
  // Minimum payment rule (card.ml): base 'without' = without this statement's interest; 'whole' = the closing balance.
  const DEFAULT_MINIMUM = { floor: 3500, percent: 1, base: 'without', addInterest: true, rounding: 'up', addOverLimit: false };
  // Times of day are minutes after midnight in the issuer's time zone; the cut-off may not be earlier than 5 p.m.
  // Time maker (Card.Clock): a time of day is whole minutes from 0:00 to 23:59; anything else is refused.
  const clockProblems = (m) => Number.isInteger(m) && m >= 0 && m < 24 * 60 ? [] : ['time_outside_the_day'];
  const makeClock = (hour, minute) => { const m = hour * 60 + minute;
    return Number.isInteger(hour) && Number.isInteger(minute) && hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59 ? { minutes: m } : { problems: ['time_outside_the_day'] }; };
  const FIVE_PM = 17 * 60, NOON = 12 * 60;
  function makeTerms({ limit, rate, dueDay, dayBasis = 360, compounding = 'daily', statementRule = { kind: 'before', days: 25 }, minimumInterest = 0, creditCap = null, minimum = DEFAULT_MINIMUM, cutoff = FIVE_PM }) {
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
    return problems.length ? { problems } : { terms: { limit, rate, dueDay, dayBasis, compounding, statementRule, minimumInterest, creditCap, minimum, cutoff } };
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
    if (f.unpaidInterest < 0 || f.unpaidInterest > Math.max(0, f.balance)) ps.push('unpaid_interest_outside_balance');
    if (f.accrued < 0) ps.push('built_up_interest_below_zero');
    if (f.periodPurchases < 0 || f.periodPayments < 0 || f.interestSoFar < 0) ps.push('period_totals_below_zero');
    if (f.periodFrom > f.nextClose || f.today > f.nextClose) ps.push('next_statement_not_ahead');
    if (t.creditCap !== null && f.balance < -t.creditCap) ps.push('credit_over_cap');
    if (f.dues.reduce((a, d) => a + d.left, 0) > Math.max(0, f.balance)) ps.push('amounts_due_above_balance');
    if (f.dues.some((d, i) => i > 0 && f.dues[i - 1].dueOn > d.dueOn)) ps.push('amounts_due_out_of_order');
    if (f.pending.some((a) => a <= 0)) ps.push('pending_payment_not_above_zero');
    return ps;
  }
  function statementProblems(f) {
    const ps = [];
    if (f.closedOn < f.from) ps.push('period_ends_before_it_starts');
    if (f.purchases < 0 || f.payments < 0 || f.interest < 0) ps.push('amount_below_zero');
    if (f.closing !== f.opening + f.purchases - f.payments + f.interest) ps.push('closing_does_not_add_up');
    if (f.due - f.closedOn < 21) ps.push('due_under_21_days_after_close');
    if (f.minimum < 0 || f.minimum > Math.max(0, f.closing)) ps.push('minimum_outside_0_to_closing');
    if (f.pastDue < 0 || f.pastDue > f.minimum) ps.push('past_due_above_minimum');
    return ps;
  }
  const must = (what, ps, v) => { if (ps.length) throw new Error(`engine bug: ${what} ${ps.join(', ')}`); return v; };
  const state = (t, f) => must('state', stateProblems(t, f), f);
  const row = (f) => must('row', f.amount > 0 ? [] : ['row_amount_not_above_zero'], f);
  const due = (f) => must('due', [...(f.left > 0 ? [] : ['due_amount_not_above_zero']), ...(f.dueOn > f.statementClosed ? [] : ['due_not_after_statement']),
    ...(f.deadline === nextBusinessDay(f.dueOn) ? [] : ['deadline_not_next_business_day'])], f);
  function openCard(t, on, balance) {
    const f = { today: on, balance, unpaidInterest: 0, accrued: 0, periodFrom: on, periodOpening: balance,
      periodPurchases: 0, periodPayments: 0, nextClose: nextCloseAfter(t, on), statements: [], interestSoFar: 0, dues: [], pending: [] };
    const ps = stateProblems(t, f); return ps.length ? { problems: ps } : { state: f };
  }

  // ---------- money ----------
  const available = (t, s) => Math.max(0, t.limit - s.balance);
  const payable = (t, s) => t.creditCap === null ? null : Math.max(0, s.balance - s.pending.reduce((a, x) => a + x, 0) + t.creditCap);
  const countsToday = (t, at) => at < t.cutoff;
  const dailyRate = (t) => t.rate / 100 / t.dayBasis;
  const interestBase = (t, s) => Math.max(0, t.compounding === 'daily' ? s.balance + s.accrued : s.balance - s.unpaidInterest);

  // ---------- minimum payment ----------
  function countTowardDues(dues, a) {
    const out = [];
    for (const d of dues) { if (a >= d.left) { a -= d.left; continue; } out.push(due({ ...d, left: d.left - a })); a = 0; }
    return out;
  }
  const pastDueOn = (s, d) => s.dues.reduce((a, x) => a + (x.deadline < d ? x.left : 0), 0);
  const roundCents = (r, x) => r === 'up' ? 100 * Math.ceil(x / 100 - 1e-9) : r === 'down' ? 100 * Math.floor(x / 100 + 1e-9) : Math.round(x);
  function newMinimum(t, closing, interest) {
    const m = t.minimum, base = Math.max(0, m.base === 'whole' ? closing : closing - interest);
    const pct = roundCents(m.rounding, m.percent / 100 * base + (m.addInterest ? interest : 0));
    return Math.max(m.floor, pct) + (m.addOverLimit ? Math.max(0, closing - t.limit) : 0);
  }

  function borrow(t, s, a) {
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > available(t, s)) return { refused: 'over_available', limit: available(t, s) };
    const n = state(t, { ...s, balance: s.balance + a, periodPurchases: s.periodPurchases + a });
    return { state: n, row: row({ on: s.today, what: 'borrowed', amount: a, balanceAfter: n.balance }) };
  }
  function post(t, s, a) {
    const n = state(t, { ...s, balance: s.balance - a, unpaidInterest: Math.max(0, s.unpaidInterest - a), periodPayments: s.periodPayments + a, dues: countTowardDues(s.dues, a) });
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
  const act = (t, s, [kind, a, at]) => kind === 'borrow' ? borrow(t, s, a) : pay(t, s, a, at);
  function postPending(t, s, pending, rows, statement) {
    for (const a of pending) { const r = post(t, s, a); s = r.state; rows.push(r.row); }
    return { state: s, rows, statement };
  }
  const interestCharge = (t, accrued) => { const c = Math.round(accrued); return c > 0 ? Math.max(c, t.minimumInterest) : 0; };

  function endOfDay(t, s) {
    const accrued = s.accrued + interestBase(t, s) * dailyRate(t);
    if (s.today !== s.nextClose) return postPending(t, state(t, { ...s, accrued, today: s.today + 1, pending: [] }), s.pending, [], null);
    const interest = interestCharge(t, accrued), balance = s.balance + interest, dueOn = dueAfterClose(t, s.today);
    const pastDue = pastDueOn(s, s.today + 1), already = s.dues.reduce((a, x) => a + x.left, 0);
    const fresh = balance <= 0 ? 0 : Math.min(newMinimum(t, balance, interest), Math.max(0, balance - already));
    const dues = fresh > 0 ? [...s.dues, due({ statementClosed: s.today, dueOn, deadline: deadlineFor(dueOn), left: fresh })] : s.dues;
    const st = { from: s.periodFrom, closedOn: s.today, opening: s.periodOpening, purchases: s.periodPurchases,
      payments: s.periodPayments, interest, closing: balance, due: dueOn, pastDue, minimum: pastDue + fresh };
    must('statement', statementProblems(st), st);
    const n = state(t, { today: s.today + 1, balance, unpaidInterest: Math.min(s.unpaidInterest + interest, Math.max(0, balance)), accrued: 0,
      periodFrom: s.today + 1, periodOpening: balance, periodPurchases: 0, periodPayments: 0, nextClose: nextCloseAfter(t, s.today),
      statements: [st, ...s.statements], interestSoFar: s.interestSoFar + interest, dues, pending: [] });
    return postPending(t, n, s.pending, interest > 0 ? [row({ on: s.today, what: 'interest', amount: interest, balanceAfter: balance })] : [], st);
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

  const api = { makeClock, FIVE_PM, NOON, isBusinessDay, deadlineFor, countsToday, DEFAULT_MINIMUM, newMinimum, pastDueOn, makeTerms, openCard, available, payable, borrow, pay, endOfDay, runDay, dailyRate, nextCloseAfter, dueAfterClose, dayNum, ymd, iso };
  if (typeof module !== 'undefined') module.exports = api; else root.CardEngine = api;
})(this);
