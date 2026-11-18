// Card-free forecaster C (port of cc/ref/layer4c.py, checked against it by parity_test).
// Learns the person's typical paydown ratio u = (c_prev*(1+i) - c) / S and its spread from their check-ins,
// draws P futures from the population library of standardized residuals, and projects the card-free month.
(function (root) {
  var H = 132;                                     // horizon cap (months), as in the study
  function median(a) { var b = a.slice().sort(function (x, y) { return x - y; }), n = b.length; return n % 2 ? b[(n - 1) / 2] : (b[n / 2 - 1] + b[n / 2]) / 2; }
  function mad(a) { var m = median(a); return 1.4826 * median(a.map(function (x) { return Math.abs(x - m); })); }
  function pct(sorted, p) { var h = (sorted.length - 1) * p / 100, lo = Math.floor(h), hi = Math.ceil(h); return sorted[lo] + (sorted[hi] - sorted[lo]) * (h - lo); }   // numpy 'linear'
  function rng(seed) { var s = seed >>> 0 || 1; return function () { s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }
  function normal(r) { var u = 0, v = 0; while (u === 0) u = r(); v = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  // calibrated one-sided level for the "by" date, by number of check-ins (interpolated between the study's check-in months)
  function byLevel(PR, n) {
    var ks = Object.keys(PR.by_level).map(Number).sort(function (a, b) { return a - b; });
    if (n <= ks[0]) return PR.by_level[ks[0]];
    for (var j = 1; j < ks.length; j++) if (n <= ks[j]) { var a = ks[j - 1], b = ks[j], f = (n - a) / (b - a); return PR.by_level[a] + f * (PR.by_level[b] - PR.by_level[a]); }
    return PR.by_level[ks[ks.length - 1]];
  }
  // cur: total carried balance now; i: monthly rate (balance-weighted APR / 12); S: monthly amount; obs: observed u's so far
  function forecast(PR, cur, i, S, obs, opt) {
    opt = opt || {}; var P = opt.P || 500, r = rng(opt.seed || 1), n = obs.length, s2, pm, pv;
    if (n >= 1) {
      var ob = n >= 3 ? median(obs) : obs.reduce(function (t, x) { return t + x; }, 0) / n;
      var sd = n >= 3 ? mad(obs) : PR.s0, d = PR.eff * Math.max(n - 1, 0);
      s2 = (PR.nu0 * PR.s0 * PR.s0 + d * sd * sd) / (PR.nu0 + d);
      var prec = 1 / PR.tau2 + n / s2; pm = (PR.m0 / PR.tau2 + n * ob / s2) / prec; pv = 1 / prec;
    } else { s2 = PR.s0 * PR.s0; pm = PR.m0; pv = PR.tau2; }
    var sc = Math.sqrt(s2), out = new Array(P);
    for (var p = 0; p < P; p++) {
      var mu = pm + Math.sqrt(pv) * normal(r), z = PR.z[Math.floor(r() * PR.z.length)], c = cur, m = 0, L = z.length;
      out[p] = H + 1;
      for (m = 0; m < H; m++) { c = c * (1 + i) - (z[m % L] * sc + mu) * S; if (c <= 0.005) { out[p] = m + 1; break; } }
    }
    out.sort(function (a, b) { return a - b; });
    var lv = byLevel(PR, n), onPace = pct(out, 50), by = pct(out, lv);
    return { onPace: Math.ceil(onPace), by: Math.ceil(by), byRaw: by, onPaceRaw: onPace, level: lv, beyond: by > H,
             wide: (by - onPace) > 24, early: n < 3, mean_u: pm, spread: sc };
  }
  root.CardForecast = { forecast: forecast, byLevel: byLevel, H: H };
  if (typeof module !== 'undefined') module.exports = root.CardForecast;
})(typeof window !== 'undefined' ? window : globalThis);
