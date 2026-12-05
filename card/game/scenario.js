// The shared scenario (same as card/model/tests/scenario.ml), printed in the same format.
const E = require('./engine.js');
const money = (c) => (c < 0 ? '-' : '') + Math.floor(Math.abs(c) / 100) + '.' + String(Math.abs(c) % 100).padStart(2, '0');
const pad = (s, n) => String(s).padStart(n), padR = (s, n) => String(s).padEnd(n);
const why = (r) => r.why === 'amount_not_above_zero' ? 'amount not above zero'
  : r.why === 'over_available' ? 'over available ' + money(r.limit) : 'over owed ' + money(r.limit);

const empty = (n) => Array.from({ length: n }, () => []);
const script = [[['borrow', 50000]], ...empty(9), [['pay', 20000], ['borrow', 60000]], ...empty(19),
  [['borrow', 5000], ['pay', 100000]], ...empty(5), [['pay', 0]]];

function run(label, terms) {
  console.log('== ' + label);
  let s = E.start(12345).state;
  for (const acts of script) {
    const d = E.runDay(terms, s, acts);
    for (const r of d.rows) console.log(`day ${pad(r.day, 3)}  ${padR(r.what, 9)} ${pad(money(r.amount), 10)}  balance ${pad(money(r.balanceAfter), 10)}`);
    for (const r of d.refused) console.log(`day ${pad(s.day, 3)}  refused   ${why(r)}`);
    s = d.state;
  }
}
run('default terms (360, compounded)', E.makeTerms({ limit: 100000, rate: 29.99 }).terms);
run('365, not compounded', E.makeTerms({ limit: 100000, rate: 29.99, dayBasis: 365, compounding: 'none' }).terms);
