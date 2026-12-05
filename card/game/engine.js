// Level 0 card engine for the game: a line-by-line port of card/model/rules.ml (the model is the source of truth).
// Money is in cents. card/model/tests/run_tests.sh checks this file prints the same rows as the model.
(function (root) {
  const DAYS = { 360: 360, 365: 365 };

  // Terms maker: same defaults and same refusals as Card.Terms.make.
  function makeTerms({ limit, rate, dayBasis = 360, compounding = 'daily' }) {
    const problems = [];
    if (!(limit > 0)) problems.push('limit_not_above_zero');
    if (!(rate >= 0)) problems.push('rate_below_zero');
    if (!DAYS[dayBasis]) problems.push('day_basis');
    return problems.length ? { problems } : { terms: { limit, rate, dayBasis, compounding } };
  }
  function start(balance) {
    return balance < 0 ? { problems: ['starting_balance_below_zero'] }
      : { state: { day: 0, balance, unpaidInterest: 0, carry: 0, interestSoFar: 0 } };
  }

  const available = (t, s) => Math.max(0, t.limit - s.balance);
  const payable = (s) => s.balance;
  const interestBase = (t, s) => t.compounding === 'daily' ? s.balance : s.balance - s.unpaidInterest;
  const dailyRate = (t) => t.rate / 100 / t.dayBasis;

  function borrow(t, s, a) {
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > available(t, s)) return { refused: 'over_available', limit: available(t, s) };
    const n = { ...s, balance: s.balance + a };
    return { state: n, row: { day: s.day, what: 'borrowed', amount: a, balanceAfter: n.balance } };
  }
  function pay(s, a) {
    if (!(a > 0)) return { refused: 'amount_not_above_zero' };
    if (a > payable(s)) return { refused: 'over_owed', limit: payable(s) };
    const n = { ...s, balance: s.balance - a, unpaidInterest: Math.max(0, s.unpaidInterest - a) };
    return { state: n, row: { day: s.day, what: 'paid', amount: a, balanceAfter: n.balance } };
  }
  const act = (t, s, [kind, a]) => kind === 'borrow' ? borrow(t, s, a) : pay(s, a);

  function endOfDay(t, s) {
    const exact = interestBase(t, s) * dailyRate(t) + s.carry;
    const cents = Math.trunc(exact);
    const n = { day: s.day + 1, balance: s.balance + cents, unpaidInterest: s.unpaidInterest + cents,
      carry: exact - cents, interestSoFar: s.interestSoFar + cents };
    return { state: n, row: cents > 0 ? { day: s.day, what: 'interest', amount: cents, balanceAfter: n.balance } : null };
  }

  function runDay(t, s, actions) {
    const rows = [], refused = [];
    for (const a of actions) {
      const r = act(t, s, a);
      if (r.refused) refused.push({ action: a, why: r.refused, limit: r.limit }); else { s = r.state; rows.push(r.row); }
    }
    const e = endOfDay(t, s);
    if (e.row) rows.push(e.row);
    return { state: e.state, rows, refused };
  }

  const api = { makeTerms, start, available, payable, borrow, pay, endOfDay, runDay, dailyRate };
  if (typeof module !== 'undefined') module.exports = api; else root.CardEngine = api;
})(this);
