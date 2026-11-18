const F = require('./forecaster.js'), PR = require('./forecaster_export.json'), cases = require('./parity_cases.json');
console.log(JSON.stringify(cases.map(c => { const r = F.forecast(PR, c[0], c[1], c[2], c[3], {P: 40000, seed: 11}); return [r.onPaceRaw, r.byRaw]; })));
