// ================= Card-Free: working prototype =================
IC.card = '<rect width="20" height="14" x="2" y="5" rx="2" /><line x1="2" x2="22" y1="10" y2="10" />';
IC.doc = '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" /><path d="M14 2v4a2 2 0 0 0 2 2h4" /><path d="M16 13H8" /><path d="M16 17H8" />';
var MN = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
var MFULL = ['January','February','March','April','May','June','July','August','September','October','November','December'];
function pad2(n){ return String(n).padStart(2, '0'); }
var REAL_NOW = (function(){ var d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1); })();
var OFFSET = 0;
function T(){ return monthAdd(REAL_NOW, OFFSET); }
function monthAdd(ym, n){ var y = +ym.slice(0,4), m = +ym.slice(5,7) - 1 + n; y += Math.floor(m / 12); m = ((m % 12) + 12) % 12; return y + '-' + pad2(m + 1); }
function fmtM(ym){ return MN[+ym.slice(5,7) - 1] + ' ' + ym.slice(0,4); }
function monName(ym){ return MFULL[+ym.slice(5,7) - 1]; }
function dueText(ym, day){ return MN[+ym.slice(5,7) - 1] + ' ' + day; }
function fmt(n){ var neg = n < 0; n = Math.round(Math.abs(n)); return (neg ? '−' : '') + '$' + n.toLocaleString('en-US'); }
function num(v){ var n = parseFloat(v); return isNaN(n) || n < 0 ? 0 : n; }
function sum(a, f){ return a.reduce(function(t, x){ return t + (f ? f(x) : x); }, 0); }
function clone(o){ return JSON.parse(JSON.stringify(o)); }
function esc(x){ return String(x).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function $(id){ return document.getElementById(id); }
function svg(n, cls){ return '<svg class="' + (cls || 'i') + '" viewBox="0 0 24 24" aria-hidden="true">' + (IC[n] || IC.generic) + '</svg>'; }
function tile(icon){ return '<span class="tile" style="background:var(--accent-soft);color:var(--accent)">' + svg(icon) + '</span>'; }
function pctText(a){ return (Math.round(a * 100) / 100) + '%'; }

// ================= ENGINE =================
// A card: latest statement balance, payments since it, minimum and due day from that statement, rate.
function fresh(){ return {started:false, monthly:0, cards:[], hist:[], obs:[], carried:{}, extra:{}, short:null, seq:0, seed:1 + Math.floor(Math.random() * 1e6), startMonth:null}; }
function owing(c){ return Math.max(0, c.bal - c.paid); }
function openCards(s){ return s.cards.filter(function(c){ return !c.off; }); }
function totalOwing(s){ return sum(openCards(s), owing); }
function totalMins(s){ return sum(openCards(s), function(c){ return owing(c) > 0 ? Math.min(c.min, c.bal) : 0; }); }
function monthlyNow(s){ return s.monthly + (s.extra[T()] || 0); }
// Plan for this month. The order is the app's (cards by rate, highest first: the study's search lands there in 93% of cases).
// Every card gets its minimum; the first card in the order gets the rest of the monthly amount; overflow moves down the order.
function planFor(s){
  var cs = openCards(s).filter(function(c){ return c.bal > 0.005; }), plan = {};
  cs.forEach(function(c){ plan[c.id] = Math.min(c.min, c.bal); });
  var left = monthlyNow(s) - sum(cs, function(c){ return plan[c.id]; });
  cs.slice().sort(function(a, b){ return b.apr - a.apr || a.bal - b.bal; }).forEach(function(c){
    var add = Math.max(0, Math.min(left, c.bal - plan[c.id])); plan[c.id] += add; left -= add; });
  return plan;
}
function dueLeft(s, c){ var p = planFor(s)[c.id] || 0; return Math.max(0, Math.round((p - c.paid) * 100) / 100); }
function weightedRate(s){ var cs = openCards(s), o = sum(cs, owing); return o > 0 ? sum(cs, function(c){ return c.apr * owing(c); }) / o / 1200 : 0; }
// Months until each card is paid off at this plan (used only to order the Cards list).
function payoffOrder(s){
  var cs = openCards(s).filter(function(c){ return c.bal > 0.005; }).map(function(c){ return {id:c.id, b:owing(c), apr:c.apr, min:c.min}; }), when = {};
  for (var m = 1; m <= 360 && cs.some(function(c){ return c.b > 0.005; }); m++){
    var live = cs.filter(function(c){ return c.b > 0.005; }), left = s.monthly;
    live.forEach(function(c){ c.b *= 1 + c.apr / 1200; var p = Math.min(c.min, c.b); c.b -= p; left -= p; });
    live.slice().sort(function(a, b){ return b.apr - a.apr || a.b - b.b; }).forEach(function(c){ var p = Math.max(0, Math.min(left, c.b)); c.b -= p; left -= p; });
    live.forEach(function(c){ if (c.b <= 0.005 && !when[c.id]) when[c.id] = m; });
  }
  return when;
}
// The forecast: the study's forecaster C (forecaster.js), with this plan's own fixed random draws so the date never jumps by chance.
var FC_CACHE = {};
function forecastOf(s){
  var cur = totalOwing(s), key = [Math.round(cur), s.monthly, s.obs.join(','), T(), weightedRate(s).toFixed(6)].join('|');
  if (FC_CACHE[key]) return FC_CACHE[key];
  var r = cur <= 0.005 ? {done:true} : CardForecast.forecast(FORECASTER, cur, weightedRate(s), s.monthly, s.obs, {P:4000, seed:s.seed});
  if (!r.done){ r.byM = monthAdd(T(), r.by); r.paceM = monthAdd(T(), r.onPace); r.never = r.onPace > CardForecast.H; r.wide = r.beyond; }
  return (FC_CACHE[key] = r);
}
function paidSoFar(s){ return sum(s.hist, function(h){ return h.kind === 'pay' ? h.amount : 0; }); }
function dateLine(r){ return r.done ? 'Card-free' : r.never ? 'Not in sight at this amount' : r.wide ? 'On pace for ' + fmtM(r.paceM) : 'Card-free by ' + fmtM(r.byM); }
function dateShort(r){ return r.done ? 'card-free' : r.never ? 'not in sight' : fmtM(r.wide ? r.paceM : r.byM); }
// Up next: statements, then check-ins, in date order (a statement closes about 3 weeks before its due date).
function queue(s){
  var t = T(), q = [];
  openCards(s).forEach(function(c){
    if (c.stmtM < t) q.push({kind:'stmt', card:c, day:Math.max(1, c.due - 21), t:t});
    else if (c.bal > 0.005 && dueLeft(s, c) > 0.005) q.push({kind:'pay', card:c, day:c.due, t:t});
  });
  return q.sort(function(a, b){ return a.day - b.day; });
}
function problem(s){
  if (openCards(s).length && s.monthly + 0.005 < totalMins(s)) return {kind:'mins', need:totalMins(s)};
  if (s.short && s.short.m === monthAdd(T(), -1) && !s.short.done) return {kind:'short', amt:s.short.amt, m:s.short.m};
  return null;
}
function addHist(s, e){ s.seq++; e.seq = s.seq; s.hist.push(e); }
function enterStatement(s, c, v){
  var t = T(), prev = owing(c), interest = prev * c.apr / 1200, newCh = c.stmtM ? Math.max(0, v.bal - prev - interest) : 0;
  c.bal = v.bal; c.paid = 0; c.min = v.min; c.due = v.due; c.apr = v.apr; c.stmtM = t;
  addHist(s, {kind:'stmt', m:t, card:c.id, amount:v.bal, newCh:Math.round(newCh), why:v.why || null});
  if (v.bal <= 0.005) markOff(s, c);
  return newCh;
}
function payCard(s, c, amt, note){
  var t = T(); c.paid += amt; addHist(s, {kind:'pay', m:t, day:c.due, card:c.id, amount:amt, note:note || null});
  if (owing(c) <= 0.005) markOff(s, c);
}
function markOff(s, c){ c.off = true; c.offM = T(); }
// Closing a month: record a shortfall, and the observed paydown u = (carried before × (1 + rate) − carried now) ÷ monthly amount.
function closeMonth(s){
  var t = T(), plan = planFor(s), short = 0;
  openCards(s).forEach(function(c){ if (c.stmtM === t) short += Math.max(0, (plan[c.id] || 0) - c.paid); });
  s.short = short > 0.5 ? {m:t, amt:Math.round(short)} : null;
  var now = sum(s.cards, function(c){ return c.off ? 0 : owing(c); }), prev = s.carried[monthAdd(t, -1)];
  var allIn = openCards(s).every(function(c){ return c.stmtM === t; });
  if (prev != null && allIn && s.monthly > 0) s.obs.push(Math.round(((prev * (1 + s.lastRate) - now) / s.monthly) * 1000) / 1000);
  s.carried[t] = now; s.lastRate = weightedRate(s);
}

// ================= UI SHELL =================
var S = fresh(), PREV = null, U = {scr:'start', tab:'plan', stack:[], step:1};
var ROOTS = ['plan', 'cards'];
function stackTop(){ return U.stack.length ? U.stack[U.stack.length - 1] : null; }
function goTab(t){ U.tab = t; U.stack = []; U.scr = t; closeAll(); renderAll(); $('scr-' + t).scrollTop = 0; }
function push(e){ U.stack.push(e); U.scr = e.scr; renderAll(); $('scr-' + e.scr).scrollTop = 0; }
function back(){ U.stack.pop(); var t = stackTop(); U.scr = t ? t.scr : U.tab; renderAll(); }
function renderAll(){
  ['start','setup','plan','cards','card','fixes','hist','queue'].forEach(function(n){ $('scr-' + n).classList.toggle('on', n === U.scr); });
  var tabbed = U.scr !== 'start' && U.scr !== 'setup';
  $('tabbar').classList.toggle('hide', !tabbed); $('toast').classList.toggle('notab', !tabbed);
  ({start:rStart, setup:rSetup, plan:rPlan, cards:rCards, card:rCard, fixes:rFixes, hist:rHist, queue:rQueue})[U.scr]();
  if (tabbed) rTabbar();
  if (SHEET_R) SHEET_R(true);
  $('demo-now').textContent = 'Today in this demo: ' + monName(T()) + ' ' + T().slice(0,4);
  var el = $('scr-' + U.scr), nav = el.querySelector('.nav'); if (nav) nav.classList.toggle('scrolled', el.scrollTop > 24);
}
function rTabbar(){
  $('tabbar').innerHTML = [['plan','Plan','plan'],['cards','Cards','card']].map(function(t){
    var on = U.tab === t[0];
    return '<button type="button" class="tab' + (on ? ' on' : '') + '" aria-current="' + (on ? 'page' : 'false') + '" onclick="goTab(\'' + t[0] + '\')">' + svg(t[2]) + '<span>' + t[1] + '</span></button>'; }).join('');
}
function navHtml(o){
  var lead = o.lead === 'back' ? '<div class="glass"><button type="button" class="nb" aria-label="Back" onclick="' + (o.backFn || 'back()') + '">' + svg('back') + '</button></div>'
           : o.lead === 'close' ? '<div class="glass"><button type="button" class="nb" aria-label="Close" onclick="closeSheet()">' + svg('x') + '</button></div>' : '';
  if (o.root) return '<div class="nav root over"><h1 class="title1" style="margin:0 0 0 4px">' + esc(o.title) + '</h1><div class="trail">' + (o.trail || '') + '</div></div>';
  return '<div class="nav' + (o.push ? ' push' : '') + '"><div class="lead">' + lead + '</div><div class="ctr">' + (o.step ? '<span class="footnote c2">' + esc(o.step) + '</span>' : '<span class="headline">' + esc(o.title || '') + '</span>') + '</div><div class="trail">' + (o.trail || '') + '</div></div>';
}
function glassBtn(id, icon, label, act){ return '<div class="glass"><button type="button" class="nb" id="' + id + '" aria-label="' + esc(label) + '" onclick="' + act + '">' + svg(icon) + '</button></div>'; }
function titleBlock(t, sub){ return '<div class="titleblock"><h1 class="large-title" style="margin:0">' + esc(t) + '</h1>' + (sub ? '<span class="subhead c2">' + sub + '</span>' : '') + '</div>'; }
document.addEventListener('scroll', function(e){ var el = e.target; if (!el.classList || !el.classList.contains('screen')) return; var nav = el.querySelector('.nav'); if (nav) nav.classList.toggle('scrolled', el.scrollTop > 24); }, true);
var toastTimer = null;
function commit(fn, msg){ PREV = clone(S); fn(S); FC_CACHE = {}; renderAll(); if (msg) toast(msg); }
function undo(){ if (!PREV) return; S = PREV; PREV = null; FC_CACHE = {}; $('toast').classList.remove('on'); closeAll(); var t = stackTop(); if (t && t.scr === 'card' && !cardById(t.id)) back(); else renderAll(); }
function toast(msg){ $('toast-text').textContent = msg; $('toast').classList.add('on'); clearTimeout(toastTimer); toastTimer = setTimeout(function(){ $('toast').classList.remove('on'); }, 4500); }
var SH = null, SHEET_R = null;
function openSheet(fn, st, tall){ SH = st || {}; SHEET_R = fn; $('sheet').classList.toggle('tall', !!tall); fn(); $('sheet').classList.add('on'); $('dim').classList.add('on'); $('sheet').scrollTop = 0; }
function sheetHtml(h){ var y = $('sheet').scrollTop; $('sheet').innerHTML = '<div class="grabber" aria-hidden="true"></div>' + h; $('sheet').scrollTop = y; }
function closeSheet(){ SH = null; SHEET_R = null; $('sheet').classList.remove('on'); $('dim').classList.remove('on'); }
function closeAll(){ closeSheet(); }
function sheetNav(title, ok, fn, dis){ return navHtml({lead:'close', title:title, trail:'<button type="button" class="nb prom" id="sh-ok" onclick="' + fn + '"' + (dis ? ' disabled' : '') + '>' + esc(ok) + '</button>'}); }
var ALERT_ACTS = [];
function showAlert(title, msg, btns){
  ALERT_ACTS = [null].concat(btns.map(function(b){ return b.act; }));
  $('alert').innerHTML = '<div class="txt"><span class="headline">' + esc(title) + '</span><span class="footnote">' + esc(msg) + '</span></div><div class="btns"><button type="button" onclick="alertAct(0)">Cancel</button>' +
    btns.map(function(b, i){ return '<button type="button"' + (b.red ? ' class="red"' : '') + ' onclick="alertAct(' + (i + 1) + ')">' + esc(b.label) + '</button>'; }).join('') + '</div>';
  $('alert').classList.add('on'); $('adim').classList.add('on');
}
function alertAct(i){ $('alert').classList.remove('on'); $('adim').classList.remove('on'); if (ALERT_ACTS[i]) ALERT_ACTS[i](); }
function cardById(id){ return S.cards.filter(function(c){ return c.id === id; })[0]; }
function chRow(on, title, sub, act, id, dis){
  return '<button type="button" class="chrow" role="radio" aria-checked="' + on + '" id="' + id + '" onclick="' + act + '"' + (dis ? ' disabled' : '') + '><span class="body">' + title + (sub ? '<small class="c2">' + sub + '</small>' : '') + '</span><i class="rad' + (on ? ' on' : '') + '">' + (on ? svg('check') : '') + '</i></button>';
}
function lrow(label, id, val, unitBefore, unitAfter, o){
  o = o || {};
  return '<label class="lrow" for="' + id + '"><span class="body">' + label + (o.opt ? '<small>(optional)</small>' : '') + '</span><span class="u">' + (unitBefore || '') + '</span><input id="' + id + '" type="' + (o.text ? 'text' : 'number') + '"' + (o.text ? '' : ' inputmode="decimal" min="0"') + (o.wide ? ' class="wide"' : '') + ' value="' + (val === '' || val == null ? '' : esc(val)) + '" aria-label="' + esc(label) + '"><span class="u">' + (unitAfter || '') + '</span></label>';
}

// ================= SCREENS =================
function rStart(){
  $('scr-start').innerHTML = '<div class="start"><span class="tile big" style="background:var(--accent-soft);color:var(--accent)">' + svg('card') + '</span>' +
    '<h1 class="large-title" style="margin:8px 0 0">Card-Free</h1><p class="body c2" style="margin:0">See when you’ll be free of your cards, and what to pay on each one this month.</p>' +
    '<button type="button" class="btn" id="get-started" style="margin-top:20px" onclick="U.scr=\'setup\';U.step=1;renderAll()">Get Started</button></div>';
}
function rSetup(){
  var h = navHtml({lead:'back', backFn:U.step === 1 ? "U.scr='start';renderAll()" : 'U.step=1;renderAll()', step:'Set Up Your Plan · Step ' + U.step + ' of 2'}) + '<div class="content" style="padding-top:8px;flex:1">';
  if (U.step === 1){
    h += '<div class="titleblock"><h1 class="title1" style="margin:0">Your cards</h1><span class="subhead c2">Add your regular credit cards. Cards on a 0% or no-interest offer aren’t supported yet.</span></div>';
    h += S.cards.length ? '<div class="cardrows" id="setup-cards">' + S.cards.map(function(c){ return '<button type="button" class="crow" onclick="openCardEditor(\'' + c.id + '\')">' + tile('card') + '<span class="mid"><span class="headline">' + esc(c.name) + '</span><span class="footnote c2">' + pctText(c.apr) + ' · ' + fmt(c.min) + ' minimum · due on the ' + ord(c.due) + '</span></span><span class="amt">' + fmt(c.bal) + '</span></button>'; }).join('') + '</div>' : '';
    h += '<button type="button" class="tlink" id="add-card-setup" style="align-self:flex-start" onclick="openCardEditor()">' + svg('plus') + 'Add a Card</button>';
    h += '</div><div class="bottom"><button type="button" class="btn" id="setup-next" onclick="U.step=2;renderAll()"' + (S.cards.length ? '' : ' disabled') + '>Continue</button></div>';
  } else {
    var mins = totalMins(S), v = S.monthly || '';
    h += '<div class="titleblock"><h1 class="title1" style="margin:0">Each month</h1><span class="subhead c2">How much can you put toward your cards each month?</span></div>' +
      '<div class="bigamt"><label><span>$</span><input id="setup-monthly" type="number" inputmode="numeric" min="0" value="' + v + '" aria-label="Each month"></label></div>' +
      '<span class="fb" id="setup-line" style="text-align:center"></span>';
    h += '</div><div class="bottom"><button type="button" class="btn" id="setup-done" onclick="finishSetup()" disabled>Continue</button></div>';
  }
  $('scr-setup').innerHTML = h;
  if (U.step === 2){
    var inp = $('setup-monthly'), upd = function(){ var m = num(inp.value), mins = totalMins(S), ok = m >= mins - 0.005 && m > 0;
      $('setup-line').textContent = 'At least ' + fmt(mins) + ', the total of your minimums'; $('setup-line').className = 'fb' + (m > 0 && !ok ? ' cbad' : ''); $('setup-done').disabled = !ok; S.monthly = m; };
    inp.addEventListener('input', upd); upd();
  }
}
function ord(d){ var s = d % 100 >= 11 && d % 100 <= 13 ? 'th' : ({1:'st',2:'nd',3:'rd'})[d % 10] || 'th'; return d + s; }
function finishSetup(){ commit(function(s){ s.started = true; s.startMonth = T(); s.carried[T()] = null; }); U.scr = 'plan'; U.tab = 'plan'; U.stack = []; renderAll(); }

function rPlan(){
  var r = forecastOf(S), pb = problem(S), paid = paidSoFar(S), left = totalOwing(S), q = queue(S), allOff = S.cards.length && !openCards(S).length;
  var h = navHtml({root:true, title:'Plan', trail:glassBtn('plan-settings', 'sliders', 'Plan settings', 'openSettings()')});
  var label, big, sub = '';
  if (allOff || r.done){ label = 'You’re'; big = 'Card-free'; sub = 'Every card is paid off'; }
  else if (r.never){ label = 'Card-free by'; big = 'Not in sight yet'; sub = 'At ' + fmt(S.monthly) + ' a month the balance isn’t falling'; }
  else if (r.wide){ label = 'On pace for'; big = fmtM(r.paceM); sub = ''; }
  else { label = 'Card-free by'; big = fmtM(r.byM); sub = 'On pace for ' + fmtM(r.paceM); }
  var share = paid + left > 0 ? paid / (paid + left) : 1;
  var fix = pb ? (pb.kind === 'mins' ? 'Each month doesn’t cover your ' + fmt(pb.need) + ' in minimums' : fmt(pb.amt) + ' short in ' + monName(pb.m))
          : r.done || allOff ? '' : r.never ? '' : r.wide ? 'Hard months could push this past 10 years' : S.obs.length < 3 ? 'Early estimate · firms up after a few check-ins' : '';
  h += '<div class="bleed cf" id="answer"><span class="flag">' + label + '</span><span class="large-title" style="font-size:40px;line-height:46px" id="answer-main">' + big + '</span>' +
    '<span class="subhead" id="answer-sub" style="min-height:20px">' + sub + '</span>' +
    '<span class="subhead" style="margin-top:6px" id="answer-paid"><b>' + fmt(paid) + '</b> paid of ' + fmt(paid + left) + '</span><div class="pbar" role="img" aria-label="' + Math.round(share * 100) + '% paid"><i style="width:' + Math.max(share > 0 ? 2 : 0, share * 100) + '%"></i></div>' +
    '<div class="lr"><span class="fixline" id="answer-line"' + (pb ? ' style="color:var(--label);font-weight:600"' : '') + '>' + fix + '</span>' + (pb ? '<button type="button" class="corner" id="see-fixes" onclick="push({scr:\'fixes\'})">See Fixes</button>' : '') + '</div></div>';
  h += '<div class="content">';
  if (q.length) h += '<div class="sect"><div class="sh">' + (q.length > 1 ? '<button type="button" class="shlink" id="upnext-link" onclick="push({scr:\'queue\'})">Up Next' + svg('next') + '</button>' : '<span class="t">Up next</span>') + '</div>' + upnextCard(q[0], true) + '</div>';
  var mins = totalMins(S), low = S.monthly + 0.005 < mins;
  h += '<div class="sect"><div class="sh"><span class="t">Your plan</span></div><button type="button" class="pcard tap" id="row-monthly" onclick="openSettings()"><span class="plab">Each month</span><span class="pval">' + fmt(S.monthly) + '</span>' +
    '<span class="footnote ' + (low ? 'cbad' : 'c2') + '">' + (low ? 'doesn’t cover ' + fmt(mins) + ' in minimums' : 'covers ' + fmt(mins) + ' in minimums') + (S.extra[T()] ? ' · +' + fmt(S.extra[T()]) + ' this month' : '') + '</span></button></div>';
  var pays = S.hist.filter(function(e){ return e.kind === 'pay'; }).slice().reverse();
  h += pays.length ? '<div class="sect"><div class="sh"><button type="button" class="shlink" id="hist-link" onclick="push({scr:\'hist\'})">Payment History' + svg('next') + '</button></div><div class="list noicon">' + pays.slice(0, 2).map(payRow).join('') + '</div></div>'
    : '<div class="sect"><div class="sh"><span class="t">Payment history</span></div><div class="empty"><span class="body c2">Your check-ins will show here.</span></div></div>';
  $('scr-plan').innerHTML = h + '</div>';
}
function upnextCard(x, first){
  var c = x.card, ov, title, line, act, btn;
  if (x.kind === 'stmt'){ ov = 'Statement'; title = c.name; line = monName(x.t) + ' balance'; act = "openStatement('" + c.id + "')"; btn = 'Add Statement'; }
  else { var d = dueLeft(S, c); ov = 'Payment due ' + dueText(x.t, c.due); title = (c.paid > 0 ? fmt(d) + ' left for ' : fmt(d) + ' for ') + c.name; line = ''; act = "openCheckin('" + c.id + "')"; btn = 'Check In'; }
  if (first) return '<div class="upnext" id="upnext-' + x.kind + '-' + c.id + '">' + tile(x.kind === 'stmt' ? 'doc' : 'cal') + '<span class="mid"><span class="ov">' + ov + '</span><span class="headline one">' + esc(title) + '</span>' + (line ? '<span class="footnote c2 one">' + line + '</span>' : '') + '</span><button type="button" class="sbtn" onclick="' + act + '">' + btn + '</button></div>';
  return '<div class="crow" style="cursor:default" id="upnext-' + x.kind + '-' + c.id + '"><span class="mid"><span class="ov">' + ov + '</span><span class="body one">' + esc(title) + '</span></span><button type="button" class="sbtn plain" onclick="' + act + '">' + btn + '</button></div>';
}
function rQueue(){
  var q = queue(S); if (!q.length){ back(); return; }
  $('scr-queue').innerHTML = navHtml({lead:'back', push:true, title:'Up Next'}) + '<div class="content" style="padding-top:4px">' + titleBlock('Up Next', '') +
    '<div class="sect"><div class="sh"><span class="t">Now</span></div>' + upnextCard(q[0], true) + '</div>' +
    (q.length > 1 ? '<div class="sect"><div class="sh"><span class="t">After that</span></div><div class="cardrows">' + q.slice(1).map(function(x){ return upnextCard(x, false); }).join('') + '</div></div>' : '') + '</div>';
}
function payRow(e){ var c = cardById(e.card) || {name:'Card'}; return '<div class="row static"><span class="mid"><span class="body">' + esc(c.name) + '</span><span class="footnote c2">' + dueText(e.m, e.day || 1) + (e.note ? ' · ' + esc(e.note) : '') + '</span></span><span class="amt">' + fmt(e.amount) + '</span></div>'; }
function rHist(){
  var top = stackTop(), c = top && top.card ? cardById(top.card) : null;
  var pays = S.hist.filter(function(e){ return c ? e.card === c.id : e.kind === 'pay'; }).slice().reverse(), groups = {}, order = [], title = c ? c.name : 'Payment History';
  pays.forEach(function(e){ if (!groups[e.m]){ groups[e.m] = []; order.push(e.m); } groups[e.m].push(e); });
  $('scr-hist').innerHTML = navHtml({lead:'back', push:true, title:title}) + '<div class="content" style="padding-top:4px">' + titleBlock(title, c ? 'Statements and payments' : '') +
    order.map(function(m){ return '<div class="monthhead">' + fmtM(m) + '</div><div class="list noicon">' + groups[m].map(function(e){ return c ? cardEntryRow(e, c) : payRow(e); }).join('') + '</div>'; }).join('') + '</div>';
}
function rCards(){
  var when = payoffOrder(S), open = openCards(S).slice().sort(function(a, b){ return (when[a.id] || 999) - (when[b.id] || 999); }), off = S.cards.filter(function(c){ return c.off; }), plan = planFor(S);
  var h = navHtml({root:true, title:'Cards', trail:glassBtn('add-card', 'plus', 'Add a card', 'openCardEditor()')}) + '<div class="content" style="padding-top:8px">';
  h += '<div class="sect"><div class="sh"><span class="t">Your cards</span></div><div class="cardrows" id="card-list">' + (open.length ? open.map(function(c){
      var d = dueLeft(S, c), note = c.stmtM < T() ? 'Statement to add' : c.bal <= 0.005 ? 'Nothing due' : d > 0.005 ? fmt(d) + ' by ' + dueText(T(), c.due) : 'Paid for ' + monName(T());
      return '<button type="button" class="crow" id="card-' + c.id + '" onclick="push({scr:\'card\',id:\'' + c.id + '\'})">' + tile('card') + '<span class="mid"><span class="headline">' + esc(c.name) + '<span class="c2" style="font-weight:400"> · ' + pctText(c.apr) + '</span></span><span class="footnote c2">' + note + '</span></span><span class="amt">' + fmt(owing(c)) + '</span>' + svg('next', 'i chev') + '</button>'; }).join('')
    : '<div class="empty"><span class="body c2">Every card is paid off.</span></div>') + '</div></div>';
  if (off.length) h += '<div class="sect"><div class="sh"><span class="t">Paid off</span></div><div class="cardrows">' + off.map(function(c){ return '<div class="crow off">' + tile('check') + '<span class="mid"><span class="body">' + esc(c.name) + '</span><span class="footnote c2">Paid off ' + fmtM(c.offM) + '</span></span></div>'; }).join('') + '</div></div>';
  $('scr-cards').innerHTML = h + '</div>';
}
function rCard(){
  var c = cardById(stackTop().id); if (!c){ back(); return; }
  var d = dueLeft(S, c), q = queue(S).filter(function(x){ return x.card.id === c.id; });
  var h = navHtml({lead:'back', push:true, title:c.name, trail:glassBtn('card-edit', 'pencil', 'Edit card', "openCardEditor('" + c.id + "')")}) + '<div class="content" style="padding-top:4px">' +
    titleBlock(c.name, pctText(c.apr) + ' · due on the ' + ord(c.due));
  h += '<div class="tiles"><div class="pcard"><span class="plab">Balance</span><span class="pval">' + fmt(owing(c)) + '</span><span class="footnote c2">' + (c.paid > 0 ? fmt(c.paid) + ' paid since the ' + monName(c.stmtM) + ' statement' : monName(c.stmtM) + ' statement') + '</span></div>' +
    '<div class="pcard"><span class="plab">This month</span><span class="pval">' + fmt(c.stmtM < T() ? 0 : d) + '</span><span class="footnote c2">' + (c.stmtM < T() ? 'after the statement' : d > 0.005 ? 'by ' + dueText(T(), c.due) : 'paid') + '</span></div></div>';
  if (q.length) h += '<div class="sect"><div class="sh"><span class="t">Up next</span></div>' + upnextCard(q[0], true) + '</div>';
  if (owing(c) > 0.005) h += '<div class="remind" id="debit-tip">New purchases on this card cost interest right away. Use debit when your account can cover it.</div>';
  var es = S.hist.filter(function(e){ return e.card === c.id; }).slice().reverse();
  h += '<div class="sect"><div class="sh"><button type="button" class="shlink" id="card-hist" onclick="push({scr:\'hist\',card:\'' + c.id + '\'})">Statements and Payments' + svg('next') + '</button></div><div class="list noicon">' + es.slice(0, 2).map(function(e){ return cardEntryRow(e, c); }).join('') + '</div></div>';
  $('scr-card').innerHTML = h + '</div>';
}
function cardEntryRow(e, c){
      return '<div class="row static"><span class="mid"><span class="body">' + (e.kind === 'stmt' ? monName(e.m) + ' statement' : 'Payment') + '</span><span class="footnote c2">' + (e.kind === 'stmt' ? (e.newCh ? fmt(e.newCh) + ' new charges' : 'Balance') : dueText(e.m, e.day || c.due)) + '</span></span><span class="amt">' + fmt(e.amount) + '</span></div>';
}
// ---- Fixes (wedding precedent: quiet choice rows, nothing preselected, Apply top right, result in a fixed line) ----
var FX = null;
function rFixes(){
  var pb = problem(S); if (!pb){ back(); return; }
  if (!FX || FX.kind !== pb.kind) FX = {kind:pb.kind, pick:null};
  var rows = '', head = '';
  if (pb.kind === 'short'){
    head = fmt(pb.amt) + ' short in ' + monName(pb.m);
    rows = chRow(FX.pick === 'catch', 'Add ' + fmt(pb.amt) + ' to this month', 'Each month is ' + fmt(S.monthly + pb.amt) + ' for ' + monName(T()) + ' only', "FX.pick='catch';rFixes()", 'fx-catch') +
           chRow(FX.pick === 'keep', 'Keep the plan as it is', 'Your date includes the short month', "FX.pick='keep';rFixes()", 'fx-keep');
  } else {
    head = 'Each month doesn’t cover your minimums';
    rows = chRow(FX.pick === 'raise', 'Raise each month to ' + fmt(pb.need), 'The total of your minimums', "FX.pick='raise';rFixes()", 'fx-raise');
  }
  var line = FX.pick ? fixResult(pb) : 'Pick a fix to see your date';
  $('scr-fixes').innerHTML = navHtml({lead:'back', push:true, title:'Fixes', trail:'<button type="button" class="nb prom" id="fx-apply" onclick="applyFix()"' + (FX.pick ? '' : ' disabled') + '>Apply</button>'}) +
    '<div class="content" style="padding-top:4px">' + titleBlock('Fixes', esc(head)) + '<div class="ltab quietchoices">' + rows + '</div><span class="fb2" id="fx-line">' + line + '</span>' +
    '<button type="button" class="tlink" style="align-self:flex-start" onclick="openSettings()">Make Your Own Changes</button></div>';
}
function fixState(pb){ var s = clone(S); if (FX.pick === 'catch'){ s.short.done = true; s.extra[T()] = (s.extra[T()] || 0) + pb.amt; } if (FX.pick === 'keep') s.short.done = true; if (FX.pick === 'raise') s.monthly = pb.need; return s; }
function fixResult(pb){ var r = forecastOf(fixState(pb)); return dateLine(r); }
function applyFix(){ var pb = problem(S); if (!pb || !FX.pick) return; var ns = fixState(pb); commit(function(s){ s.monthly = ns.monthly; s.extra = ns.extra; s.short = ns.short; }, 'Plan updated'); FX = null; back(); }

// ================= SHEETS =================
function openSettings(){
  openSheet(function(){
    var v = SH.v, mins = totalMins(S), m = num(v), ok = m >= mins - 0.005 && m > 0 && m !== S.monthly;
    sheetHtml(sheetNav('Plan Settings', 'Save', 'saveSettings()', !ok) + '<div class="content"><div class="ltab">' + lrow('Each month', 'set-monthly', v, '$', '') + '</div><span class="fb" id="set-line"></span></div>');
    var inp = $('set-monthly'), upd = function(){ SH.v = inp.value; var m = num(inp.value), ok = m >= mins - 0.005 && m > 0, l = $('set-line');
      if (!ok){ l.className = 'fb2 cbad'; l.textContent = 'At least ' + fmt(mins) + ', the total of your minimums'; }
      else { var s = clone(S); s.monthly = m; l.className = 'fb2'; l.textContent = 'Covers ' + fmt(mins) + ' in minimums · ' + dateLine(forecastOf(s)); }
      $('sh-ok').disabled = !ok || m === S.monthly; };
    inp.addEventListener('input', upd); upd();
  }, {v:S.monthly});
}
function saveSettings(){ var m = num(SH.v); closeSheet(); commit(function(s){ s.monthly = m; }, 'Plan saved'); }

function openCardEditor(id){
  var c = id ? cardById(id) : null;
  openSheet(function(){
    var v = SH;
    sheetHtml(sheetNav(c ? 'Edit Card' : 'Add Card', c ? 'Save' : 'Add', 'saveCard()', true) + '<div class="content"><div class="ltab">' +
      lrow('Name', 'c-name', v.name, '', '', {text:true, wide:true}) + '<div class="ldiv"></div>' +
      lrow(c ? 'Balance' : 'Statement balance', 'c-bal', v.bal, '$', '') + lrow('Minimum payment', 'c-min', v.min, '$', '') + lrow('Interest rate', 'c-apr', v.apr, '', '%') + lrow('Due day', 'c-due', v.due, '', '') +
      '</div><span class="fb" id="c-line">' + (c ? '' : 'All four are on your latest statement.') + '</span>' +
      (c ? '<div style="margin-top:24px"><button type="button" class="redlink" id="c-delete" style="width:100%" onclick="askDelete(\'' + c.id + '\')">Delete Card</button></div>' : '') + '</div>');
    var ids = ['c-name','c-bal','c-min','c-apr','c-due'], upd = function(){
      var nm = $('c-name').value.trim(), b = num($('c-bal').value), mi = num($('c-min').value), a = num($('c-apr').value), d = Math.round(num($('c-due').value)), l = $('c-line'), err = '';
      v.name = $('c-name').value; v.bal = $('c-bal').value; v.min = $('c-min').value; v.apr = $('c-apr').value; v.due = $('c-due').value;
      if ($('c-apr').value !== '' && a === 0) err = 'Cards on a 0% offer aren’t supported yet';
      else if (a > 40) err = 'A rate above 40% doesn’t look right';
      else if ($('c-due').value !== '' && (d < 1 || d > 28)) err = 'Pick a day from 1 to 28';
      else if (mi > b && b > 0) err = 'The minimum can’t be more than the balance';
      $('c-apr').classList.toggle('err', /0%|40%/.test(err)); $('c-due').classList.toggle('err', /day/.test(err));
      l.className = 'fb' + (err ? ' cbad' : ''); l.textContent = err || (c ? '' : 'All four are on your latest statement.');
      $('sh-ok').disabled = !!err || !nm || !(b > 0) || !(mi > 0) || !(a > 0) || !(d >= 1);
    };
    ids.forEach(function(i){ $(i).addEventListener('input', upd); }); upd();
    if (!c && !v.name) setTimeout(function(){ var n = $('c-name'); if (n) n.focus({preventScroll:true}); }, 50);
  }, c ? {id:c.id, name:c.name, bal:c.bal, min:c.min, apr:c.apr, due:c.due} : {name:'', bal:'', min:'', apr:'', due:''}, true);
}
function saveCard(){
  var v = SH, nv = {name:v.name.trim(), bal:num(v.bal), min:num(v.min), apr:num(v.apr), due:Math.round(num(v.due))}; closeSheet();
  if (v.id){ commit(function(s){ var c = s.cards.filter(function(x){ return x.id === v.id; })[0]; var shift = nv.bal - owing(c); c.name = nv.name; c.bal += shift; c.min = nv.min; c.apr = nv.apr; c.due = nv.due; }, 'Card saved'); return; }
  var before = S.started ? forecastOf(S) : null;
  commit(function(s){ s.seq++; s.cards.push({id:'k' + s.seq, name:nv.name, bal:nv.bal, paid:0, min:nv.min, apr:nv.apr, due:nv.due, stmtM:T(), off:false}); });
  if (before){ var after = forecastOf(S); toast(dateShort(after) === dateShort(before) ? nv.name + ' added' : nv.name + ' moved your date to ' + dateShort(after)); }
}
function askDelete(id){
  var c = cardById(id);
  showAlert('Delete ' + c.name + '?', 'Its statements and payments will be removed from your plan.', [{label:'Delete', red:true, act:function(){
    closeSheet(); commit(function(s){ s.cards = s.cards.filter(function(x){ return x.id !== id; }); s.hist = s.hist.filter(function(e){ return e.card !== id; }); }, c.name + ' deleted');
    if (U.scr === 'card') back(); }}]);
}
var WHY_STMT = {everyday:['Everyday spending', 'New purchases on this card cost interest right away. Use debit when your account can cover it.'],
  unexpected:['Something unexpected', 'That happens. Your date has moved to include it.'],
  planned:['A planned purchase', 'Planned costs are easier on debit or saved for ahead, so your plan stays on track.']};
function openStatement(id){
  var c = cardById(id);
  openSheet(function(){
    var v = SH, prev = owing(c), interest = prev * c.apr / 1200, b = num(v.bal), newCh = v.bal !== '' ? Math.max(0, b - prev - interest) : 0, hasNew = newCh >= 1;
    var rows = Object.keys(WHY_STMT).map(function(k){ return chRow(v.why === k, WHY_STMT[k][0], '', "SH.why='" + k + "';SHEET_R()", 'why-' + k, !hasNew); }).join('');
    sheetHtml(sheetNav(c.name + ' Statement', 'Save', 'saveStatement()', !(v.bal !== '' && num(v.min) > 0 && num(v.apr) > 0)) + '<div class="content"><div class="ltab">' +
      lrow('New balance', 's-bal', v.bal, '$', '') + '<div class="ldiv"></div>' + lrow('Minimum payment', 's-min', v.min, '$', '') + lrow('Interest rate', 's-apr', v.apr, '', '%') + lrow('Due day', 's-due', v.due, '', '') + '</div>' +
      '<span class="fb2" id="s-line"></span>' +
      '<div class="sect"><div class="sh"><span class="t">What were the new charges for? (optional)</span></div><div class="ltab">' + rows + '</div><span class="fb2" id="s-why">' + (hasNew && v.why ? WHY_STMT[v.why][1] : '') + '</span></div></div>');
    var upd = function(){
      v.bal = $('s-bal').value; v.min = $('s-min').value; v.apr = $('s-apr').value; v.due = $('s-due').value;
      var b = num(v.bal), nc = v.bal !== '' ? Math.max(0, b - prev - interest) : 0, l = $('s-line');
      if (v.bal === ''){ l.textContent = 'From your ' + monName(T()) + ' statement'; l.className = 'fb2 c2'; }
      else {
        var s0 = forecastOf(S), s = clone(S), cc = s.cards.filter(function(x){ return x.id === c.id; })[0]; enterStatement(s, cc, {bal:b, min:num(v.min), apr:num(v.apr), due:Math.round(num(v.due))});
        var r = forecastOf(s), moved = dateLine(r) !== dateLine(s0);
        l.className = 'fb2'; l.textContent = (nc >= 1 ? 'New charges of ' + fmt(nc) + ' · ' : 'No new charges · ') + (b <= 0.005 ? 'Paid off' : moved ? 'moves to ' + dateShort(r) : (r.wide ? 'On pace for stays ' : 'Card-free by stays ') + dateShort(r));
      }
      var dis = !(nc >= 1); Array.prototype.forEach.call(document.querySelectorAll('[id^="why-"]'), function(el){ el.disabled = dis; });
      $('sh-ok').disabled = !(v.bal !== '' && num(v.min) > 0 && num(v.apr) > 0 && num(v.due) >= 1);
    };
    ['s-bal','s-min','s-apr','s-due'].forEach(function(i){ $(i).addEventListener('input', upd); }); upd();
  }, {id:id, bal:'', min:c.min, apr:c.apr, due:c.due, why:null}, true);
}
function saveStatement(){
  var v = SH, c = cardById(v.id), name = c.name; closeSheet();
  var nc = 0; commit(function(s){ var cc = s.cards.filter(function(x){ return x.id === v.id; })[0]; nc = enterStatement(s, cc, {bal:num(v.bal), min:num(v.min), apr:num(v.apr), due:Math.round(num(v.due)), why:v.why}); });
  toast(nc >= 1 ? fmt(nc) + ' new charges on ' + name : name + ' statement saved');
}
var WHY_PAY = {short:'The month ran short', unexpected:'Something unexpected', later:'I’ll pay the rest before the due date'};
function openCheckin(id){
  var c = cardById(id), due = dueLeft(S, c);
  openSheet(function(){
    var v = SH, a = num(v.v), less = v.v !== '' && a < due - 0.005;
    var rows = Object.keys(WHY_PAY).map(function(k){ return chRow(v.why === k, WHY_PAY[k], '', "SH.why='" + k + "';SHEET_R()", 'pw-' + k, !less); }).join('');
    sheetHtml(sheetNav('Check In', 'Save', 'saveCheckin()', !(a > 0)) + '<div class="content"><div class="titleblock" style="align-items:center"><span class="headline">' + esc(c.name) + '</span><span class="subhead c2">' + fmt(due) + ' due ' + dueText(T(), c.due) + '</span></div>' +
      '<div class="bigamt"><label><span>$</span><input id="ci-amt" type="number" inputmode="decimal" min="0" value="' + esc(v.v) + '" aria-label="Amount paid"></label></div><span class="fb" id="ci-line" style="text-align:center"></span>' +
      '<div class="sect"><div class="sh"><span class="t">What happened? (optional)</span></div><div class="ltab">' + rows + '</div></div></div>');
    var inp = $('ci-amt'), upd = function(){
      v.v = inp.value; var a = num(v.v), l = $('ci-line'), lessNow = v.v !== '' && a < due - 0.005, minLeft = Math.max(0, Math.min(c.min, c.bal) - c.paid);
      if (!(a > 0)) { l.textContent = ''; l.className = 'fb'; }
      else if (a >= owing(c) - 0.005){ l.textContent = 'Pays off ' + c.name; l.className = 'fb'; }
      else if (!lessNow){ l.textContent = a > due + 0.5 ? fmt(a - due) + ' more than planned' : 'Paid as planned'; l.className = 'fb'; }
      else if (a < minLeft - 0.005 && v.why !== 'later'){ l.textContent = 'Below the ' + fmt(minLeft) + ' minimum · a late fee can follow'; l.className = 'fb cwarn'; }
      else { l.textContent = v.why === 'later' ? fmt(due - a) + ' left · stays in Up next' : fmt(due - a) + ' less than planned'; l.className = 'fb'; }
      Array.prototype.forEach.call(document.querySelectorAll('[id^="pw-"]'), function(el){ el.disabled = !lessNow; });
      $('sh-ok').disabled = !(a > 0);
    };
    inp.addEventListener('input', upd); upd();
  }, {id:id, v:String(Math.round(due * 100) / 100), why:null});
}
function saveCheckin(){
  var v = SH, c = cardById(v.id), a = num(v.v), name = c.name, before = owing(c); closeSheet();
  commit(function(s){ var cc = s.cards.filter(function(x){ return x.id === v.id; })[0]; payCard(s, cc, a, v.why === 'later' ? 'part payment' : null); });
  var cc = cardById(v.id);
  if (cc.off){ var next = openCards(S).filter(function(x){ return x.bal > 0.005; }).sort(function(x, y){ return y.apr - x.apr; })[0]; toast(name + ' is paid off'); }
  else toast(fmt(a) + ' for ' + name + ' saved');
}

// ================= DEMO =================
function startOver(){ S = fresh(); PREV = null; FC_CACHE = {}; OFFSET = 0; U = {scr:'start', tab:'plan', stack:[], step:1}; closeAll(); $('toast').classList.remove('on'); renderAll(); }
function loadSample(){
  startOver();
  S.cards = [{id:'k1', name:'Store card', bal:1800, paid:0, min:45, apr:29.99, due:5, stmtM:T(), off:false},
             {id:'k2', name:'Visa', bal:4200, paid:0, min:90, apr:24.24, due:22, stmtM:T(), off:false},
             {id:'k3', name:'Mastercard', bal:5000, paid:0, min:60, apr:19.99, due:28, stmtM:T(), off:false}];
  S.seq = 3; S.monthly = 600; S.started = true; S.startMonth = T(); S.carried[T()] = null; U.scr = 'plan'; renderAll();
}
var DEMO_R = 7;
function demoRand(){ DEMO_R = (DEMO_R * 16807) % 2147483647; return DEMO_R / 2147483647; }
// Fill this month: statements with typical new charges, then each card paid as planned (one month in four comes up short).
function fillMonth(){
  if (!S.started) return;
  commit(function(s){
    var t = T(), shortMonth = demoRand() < 0.25;
    openCards(s).forEach(function(c){
      if (c.stmtM < t){ var o = owing(c), ch = demoRand() < 0.7 ? Math.round(40 + demoRand() * 180) : 0; enterStatement(s, c, {bal:Math.round((o * (1 + c.apr / 1200) + ch) * 100) / 100, min:Math.max(25, Math.round(o * 0.01 + o * c.apr / 1200)), apr:c.apr, due:c.due}); }
    });
    var plan = planFor(s);
    openCards(s).forEach(function(c){ var d = Math.max(0, (plan[c.id] || 0) - c.paid); if (shortMonth && d > c.min) d = Math.max(c.min, d - 150); if (d > 0.005) payCard(s, c, Math.round(d * 100) / 100); });
  }, monName(T()) + ' filled in');
}
function jumpMonth(){
  if (!S.started){ OFFSET++; renderAll(); return; }
  PREV = clone(S); closeMonth(S); OFFSET++; FC_CACHE = {}; closeAll(); renderAll(); toast('Now ' + monName(T()) + ' ' + T().slice(0,4));
}
$('phone').addEventListener('scroll', function(){ $('phone').scrollTop = 0; });
renderAll();
