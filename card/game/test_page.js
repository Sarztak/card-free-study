// Page checks: plays random games in the built game page (index.html) and checks what the screen shows, day by day:
// no NaN, undefined or Infinity anywhere; the last statement's figure is that statement's closing balance (a credit says so);
// the minimum's workings end at that statement's minimum. Run: node test_page.js [games]
const path = require('path'), fs = require('fs'), os = require('os');
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.route(/fonts\.googleapis|fonts\.gstatic/, r => r.abort());
  const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8').replace('const E = CardEngine;', 'const E = CardEngine; window.__T = { E, getG: () => G, setG: (v) => { G = v; }, play: () => play(), endDays: (n) => endDays(n) };');
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'page-')), 'page.html'); fs.writeFileSync(file, html);
  await p.goto('file://' + file);
  const out = await p.evaluate((runs) => {
    const { E } = __T; const problems = []; let seed = 7; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
    const money = (c) => '$' + (c / 100).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const configs = [
      () => E.makeTerms({ limit: 100000, rate: 24, dueDay: 20 }).terms,
      () => E.makeTerms({ limit: 100000, rate: 24, dueDay: 20, annualFee: 9500 }).terms,
      () => E.makeTerms({ limit: 100000, rate: 24, dueDay: 20, deferred: [{ months: 6, minPercent: 1, rate: 24, penalty: true }] }).terms,
      () => E.makeTerms({ limit: 100000, rate: 24, dueDay: 20, minimum: { floor: 3500, percent: 1, base: 'whole', addOverLimit: false } }).terms,
      () => E.makeTerms({ limit: 300000, rate: 18, dueDay: 20, annualFee: 5000, moreBalances: [{ name: 'B', rate: 28, grace: false, cap: 50000, fee: { flat: 1000, percentOf: 5 } }],
        promo: [{ months: 6, rate: 0, afterRate: 24, minPercent: 1, penalty: true }], transferOffer: [{ months: 12, rate: 0, afterRate: 24 }, { months: null, afterRate: 26.99 }],
        deferred: [{ months: 6, minPercent: 1, rate: 24, penalty: true }] }).terms,
      () => E.makeTerms({ limit: 200000, rate: 20, dueDay: 'last', grace: 0, moreBalances: [{ name: 'B', rate: 30, grace: false, cap: null }], minimum: { floor: 3500, percent: 2, base: 'without', addOverLimit: true } }).terms,
    ];
    for (let r = 0; r < runs; r++) {
      const t = configs[r % configs.length]();
      let st = E.openCard(t, E.dayNum(2026, 12, 1), 0).state;
      __T.setG({ setup: {}, terms: t, state: st, rows: [], path: [{ day: st.today, balance: st.balance }], history: [] });
      for (let d = 0; d < 300; d++) {
        const G = __T.getG(); let s = G.state; if (s.chargedOff !== null) break;
        const x = rnd();
        if (x < 0.08) { const o = E.borrow(t, s, 1000 + Math.floor(rnd() * 8000)); if (o.state) G.state = o.state; }
        else if (x < 0.11 && t.deferred.length) { const o = E.borrowDeferred(t, s, 5000 + Math.floor(rnd() * 10000)); if (o.state) G.state = o.state; }
        else if (x < 0.13 && t.promo.length) { const o = E.borrowPromo(t, s, 3000 + Math.floor(rnd() * 9000)); if (o.state) G.state = o.state; }
        else if (x < 0.145 && t.transferOffer.length) { const o = E.transferUnderOffer(t, s, 5000 + Math.floor(rnd() * 20000), Math.floor(rnd() * t.transferOffer.length)); if (o.state) G.state = o.state; }
        else if (x < 0.155 && t.balances.length > 1) { const o = E.borrowIn(t, s, 1, 2000 + Math.floor(rnd() * 5000)); if (o.state) G.state = o.state; }
        else if (x < 0.165 && s.balance > 0) { const o = E.pay(t, s, Math.max(1, Math.floor(rnd() * s.balance * 1.3)), 17 * 60 + 30); if (o.state) { G.state = o.state; } }
        else if (x < 0.2 && s.balance > 0) { const o = E.pay(t, s, Math.max(1, Math.floor(rnd() * s.balance)), E.NOON); if (o.state) G.state = o.state; }
        __T.endDays(1); __T.play();
        const g = __T.getG(), S = g.state, txt = document.getElementById('app').innerText, day = E.iso(S.today);
        if (/NaN|undefined|Infinity/.test(txt)) problems.push(`${r} ${day} bad text: ${txt.match(/.{0,50}(NaN|undefined|Infinity).{0,30}/)[0]}`);
        const last = S.statements[0];
        if (last) {
          const m = txt.match(/closed at: ([^\n]{0,30})/); if (last.closing < 0) { if (!m || !m[1].startsWith("a credit of " + money(-last.closing))) problems.push(`${r} ${day} credit shown as ${m && m[1]}`); continue; }
          if (!m || Math.round(Number(m[1].replace(/[$,]/g, "").split(" ")[0].replace(/[^0-9.]/g, "")) * 100) !== last.closing) problems.push(`${r} ${day} last statement shows ${m && m[1]} not ${last.closing}`); if (false && Math.round(Number(m[1].replace(/,/g, '')) * 100) !== last.closing) problems.push(`${r} ${day} last statement shows ${m && m[1]} not ${last.closing}`);
          const w = txt.match(/minimum was worked out[^\n]*/);
          if (w) { const ww = w[0].replace(/\(\$[\d,.]+ of held[^)]*\)/, ""); const nums = [...ww.matchAll(/\$([\d,]+\.\d\d)/g)].map((q) => Math.round(Number(q[1].replace(/,/g, '')) * 100));
            if (nums[nums.length - 1] !== last.minimum) problems.push(`${r} ${day} workings end at ${nums[nums.length - 1]} not minimum ${last.minimum}: ${w[0]}`); }
        }
      }
    }
    return problems;
  }, Number(process.argv[2] || 24));
  const uniq = [...new Set(out.map((x) => x.replace(/^\d+ \S+ /, '').replace(/\$[\d,.]+|\d+/g, '#')))];
  console.log(`page: ${Number(process.argv[2] || 24)} games, ${out.length} problems`); for (const u of uniq) console.log('-', out.find((x) => x.replace(/^\d+ \S+ /, '').replace(/\$[\d,.]+|\d+/g, '#') === u));
  for (const e of errs.slice(0, 3)) console.log('page error: ' + e); await b.close(); if (out.length || errs.length) process.exit(1);
})();
