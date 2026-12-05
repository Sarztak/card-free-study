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
console.log(`game engine makers: ${passed} passed, ${failed} failed`);
if (failed) process.exit(1);
