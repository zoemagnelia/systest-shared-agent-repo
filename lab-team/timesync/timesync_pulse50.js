// timesync_pulse50.js - WaveForms Script tab (JavaScript, Qt6). v0.7 2026-10-07  Gattuso (lab-operator)  kata lab-team#0w8d
// ONE CLICK: arm Logic on a VNC1 RISING edge -> short 50 MHz (20 ns) buffer per ~1 Hz pulse (single shot, no streaming)
// -> rising-edge offset of every LRU vs VNC1 inside that buffer -> ONE CSV row per pulse -> summary at the end / on Stop.
// v0.3 = v0.2 (VERIFIED LIVE on the real DD, 10 pulses, events==samples) + QUIET switch + BufferSize probe dropped (Logic.BufferSize does not exist in this build)
//        + once the events path is validated the slow sample path is only a per-pulse fallback. Set PULSES ~500 for a ~8 min dataset.
// v0.2 = v0.1 + channels accessed BY NAME (live run: Logic.Channels[i] is EMPTY in this build; channels are named properties, e.g. Logic.Channels.VNC1)
//        + output path that probes candidate folders (absolute maint-scitl1 path first, then ~ fallbacks).
// v0.7 = v0.6 + HARDENED CSV APPEND. File API per script.html: .writeLine(text) REPLACES the file (header only!); .appendLine(text) and .append(text)
//        append. The flush now appends with whichever of appendLine/append exists, verifies with f.getSize() that the bytes landed (so a call that
//        writes and then throws is NOT retried -> no duplicate rows), never uses writeLine for rows, and prints each distinct failure text only a
//        few times (no console flood) with a failure count in the summary. The append method actually used is printed once at start.
// v0.6 = v0.5 + PER-PULSE PROCESSING DECOUPLED FROM CAPTURE + PHASE TIMERS (kills the skipped-pulse outliers): once the events path is validated, on each
//        trigger the script (a) reads the tiny edge-event arrays of REF + LRUs into plain JS arrays, (d) RE-ARMS the capture immediately, and only THEN
//        (b) computes the offsets and (c) buffers the CSV row; the file is written FLUSH_N rows at a time (one appendLine call) and at the end/Stop.
//        The ~1 s of slack per pulse absorbs a slow write or GC pause. Nothing reads the instrument while it is re-armed. Phase timers a/b/c/d (+flush)
//        are reported in the summary with mean/max and a list of outliers (pulse #, phase, ms). NOTE: wall_utc = when the script picked the capture
//        up; after a long stall it can lag the real trigger (offsets are unaffected - they come from inside the buffer). The first VERIFY_N pulses stay
//        sequential (events-vs-samples check needs the same buffer); the sample path is also sequential.
// v0.5 = v0.4 + DE-DUPLICATE rename ghosts by PHYSICAL PIN: renaming a channel in WaveForms ADDS the new label without removing the old one, so one
//        pin shows up under several names. Per pin only ONE name is kept - the LAST in Logic.Channels key order (the newest/clean name) - and any
//        channel on the REF pin is dropped (old alias of the ref, would read 0.000). Pins are printed next to every discovered LRU. If a channel's
//        .Pin cannot be read it is kept (no de-dup for it) and a warning says so. Also logs per-pulse processing time (mean/max) in the summary.
// v0.4 = v0.3 auto-discover + STALE-TRIGGER FIX: before arming, EVERY named channel (BLANK and the old ref included) is set to Trigger Ignore,
//        THEN REF is set to Rise, then all triggers are read back and any mismatch is warned. Changing REF no longer leaves the old ref on Rise.
// v0.3 AUTO-DISCOVER: the LRU set is no longer hard-coded. The first DISCOVER_N pulses are captured, every NAMED channel on Logic.Channels
//        (API-property keys, BLANK and the ref VNC1 skipped) is scanned via the events path, and a channel becomes an LRU only if it has
//        EXACTLY ONE rising edge in EVERY discovery capture. Flat (0 edges), clock/noise/bursty (many edges) and intermittent channels are
//        excluded; the kept + excluded sets (with edge counts) are printed. The CSV columns/summary rows are the discovered set; the
//        discovery pulses are written to the CSV (flag "disc") so no pulse is lost. Ref = REF below (BCDM1 since 2026-10-07, steadiest LRU in the v0.2 run; VNC1 is then just another discovered LRU).
// Prereq: real Digital Discovery enumerated (not Demo) + SCITL1_TimeSync workspace loaded (that is where the channel names live).
// Offsets are LRU edge minus VNC1 edge: positive = LRU later than VNC1. Resolution = 1/RATE (20 ns).

// ------------------------------- config -------------------------------
var REF       = "BCDM1";
var LRUS      = [];        // FILLED BY AUTO-DISCOVERY at run time (exact workspace channel names, exactly one rising edge per pulse)
var RATE_HZ   = 50e6;      // 50 MHz -> 20 ns/sample
var WINDOW_MS = 4;         // buffer span; VNC1 edge sits ~centre. Widen if you see MISS flags.
var PULSES    = 500;       // pulses to log: ~1 Hz => 500 pulses ~ 8.3 min. Use 10 for a quick check. The Stop button also ends cleanly with the summary.
var QUIET     = true;      // true = production (errors, key info, sample rows, summary only); false = verbose [diag] block
var TIMEOUT_S = 3;         // max wait per trigger (PPS is ~1 Hz)
var MAX_TIMEOUTS = 5;      // abort after this many consecutive timeouts
var DISCOVER_N = 3;        // pulses used to discover the LRU set (a channel must have exactly one rising edge in ALL of them)
var MAX_DISCOVER_TRIES = 10; // give up if this many captures pass without DISCOVER_N usable ones (e.g. VNC1 not exactly one edge)
var FLUSH_N   = 10;        // CSV rows kept in memory and written together every N pulses (and at the end / on Stop). 1 = write every row (v0.5 behaviour)
var LATE_MS   = 50;        // wait() returning faster than this on a pre-armed capture = the pulse arrived while we were still processing (late pickup, not a skip)
var OUTLIER_MS = 250;      // a phase slower than this is listed in the summary (pulse #, phase, ms)
var VERIFY_N  = 3;         // first N pulses: also measure via getEvents()/getEventStamps() and compare with the sample path
// Output folder: first candidate that accepts the file wins. "~" = the WaveForms user's home (documented), so no username is hard-coded.
// WaveForms File has NO mkdir: the folder must already exist. One-time per maint PC:  mkdir -p ~/timesync/results
var OUT_DIR   = "/home/itl.service/timesync/results/";                 // primary output folder (must exist)
var OUT_DIR_FALLBACKS = ["~/timesync/results/", "~/Documents/"];       // only used if OUT_DIR does not accept the file (other maint PCs); set to [] for strictly single-path

var gFallbacks = 0;   // pulses where the events path could not resolve and the sample path was used

// ------------------------------- helpers -------------------------------
function pad(n, w) { var s = "" + n; while (s.length < (w || 2)) s = "0" + s; return s; }
function isoUtc(d) {
  return d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate()) + "T" +
         pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes()) + ":" + pad(d.getUTCSeconds()) + "." + pad(d.getUTCMilliseconds(), 3) + "Z";
}
function stamp(d) {
  return d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + "_" + pad(d.getHours()) + pad(d.getMinutes()) + pad(d.getSeconds());
}
function dg(msg) { if (!QUIET) print("[diag] " + msg); }      // verbose-only
function note(msg) { print("[info] " + msg); }                 // always shown (key facts)
function tryDo(label, fn) { try { return fn(); } catch (e) { print("[warn] " + label + ": " + e); return undefined; } }   // failures are NEVER hidden by QUIET
function head(arr, n) { var o = []; for (var i = 0; i < arr.length && i < n; i++) o.push(arr[i]); return o.join(","); }
function mean(a) { var s = 0; for (var i = 0; i < a.length; i++) s += a[i]; return a.length ? s / a.length : NaN; }
function pstd(a) { if (a.length < 2) return 0; var m = mean(a), s = 0; for (var i = 0; i < a.length; i++) s += (a[i] - m) * (a[i] - m); return Math.sqrt(s / a.length); }
function mn(a) { var m = a[0]; for (var i = 1; i < a.length; i++) if (a[i] < m) m = a[i]; return m; }
function mx(a) { var m = a[0]; for (var i = 1; i < a.length; i++) if (a[i] > m) m = a[i]; return m; }
function tnow() { return new Date().getTime(); }
function us(ns) { return (ns / 1000).toFixed(3); }

// ------------------------------- channels -------------------------------
// In this WaveForms build Logic.Channels[i] is EMPTY: the channels are NAMED properties (Logic.Channels.VNC1).
function chanByName(name) {
  var c;
  try { c = Logic.Channels[name]; } catch (e) { c = undefined; }
  if (c !== undefined && c !== null && (typeof c === "object" || typeof c === "function")) return c;
  return null;
}
function channelKeys() { var ks = []; try { for (var k in Logic.Channels) ks.push(k); } catch (e) { dg("ERR for-in Logic.Channels: " + e); } return ks; }
// candidate LRU channels = every NAMED capture channel: has getData+getEvents (API-property keys such as Trigger/Polarity/Clock do not), not BLANK, not the ref
function candidateNames() {
  var out = [], ks = channelKeys();
  for (var i = 0; i < ks.length; i++) {
    var k = ks[i];
    if (k === REF || /^BLANK/i.test(k)) continue;
    var c = chanByName(k);
    if (c && typeof c.getData === "function" && typeof c.getEvents === "function" && typeof c.getEventStamps === "function") out.push(k);
  }
  return out;
}
// every named capture channel incl. the ref and BLANK (used to clear stale triggers)
function allNamedNames() {
  var out = [], ks = channelKeys();
  for (var i = 0; i < ks.length; i++) {
    var c = chanByName(ks[i]);
    if (c && typeof c.getData === "function" && typeof c.getEvents === "function" && c.Trigger && typeof c.Trigger === "object") out.push(ks[i]);
  }
  return out;
}
// physical pin of a channel (.Pin, e.g. DIN22). Shape not documented -> accept string/number, or an object with text/value/name. "" = unknown.
function pinOf(nm) {
  var c = chanByName(nm), p;
  try { p = c.Pin; } catch (e) { return ""; }
  if (p === undefined || p === null) return "";
  if (typeof p === "object" || typeof p === "function") {
    var q; try { q = (p.text !== undefined) ? p.text : (p.value !== undefined ? p.value : p.name); } catch (e2) { q = undefined; }
    if (q === undefined || q === null) return "";
    p = q;
  }
  p = ("" + p).replace(/^\s+|\s+$/g, "");
  return (p === "" || p === "undefined" || p === "[object Object]") ? "" : p;
}
// keep ONE name per pin (the last in key order = newest name); drop anything on the ref pin. returns {kept, dropped:[text]}
function dedupeByPin(names, refPin) {
  var lastOf = {}, i, pn, dropped = [], kept = [], unknown = [];
  for (i = 0; i < names.length; i++) { pn = pinOf(names[i]); if (pn) lastOf[pn] = names[i]; }
  for (i = 0; i < names.length; i++) {
    pn = pinOf(names[i]);
    if (!pn) { kept.push(names[i]); unknown.push(names[i]); continue; }
    if (refPin && pn === refPin) { dropped.push(names[i] + " (ref pin " + pn + ")"); continue; }
    if (lastOf[pn] !== names[i]) { dropped.push(names[i] + " (pin " + pn + " alias of " + lastOf[pn] + ")"); continue; }
    kept.push(names[i]);
  }
  return { kept: kept, dropped: dropped, unknown: unknown };
}
function apiShapeDiag(chs) {                 // runs BEFORE arming, so we learn the API shape even if the capture never triggers
  var c = chs[REF];
  dg("API shape of Logic.Channels." + REF + ": getData=" + (typeof c.getData) + " getEvents=" + (typeof c.getEvents) +
     " getEventStamps=" + (typeof c.getEventStamps) + " Trigger=" + (typeof c.Trigger) + " name='" + tryDo("name", function () { return c.name; }) + "'");
  tryDo("keys of " + REF, function () { var ks = []; for (var k in c) ks.push(k); dg(REF + " object keys: " + ks.join(",")); });
}

// ------------------------------- output file -------------------------------
function openOutput(name, hdr) {
  var dirs = [OUT_DIR].concat(OUT_DIR_FALLBACKS), tried = [];
  for (var i = 0; i < dirs.length; i++) {
    var p = dirs[i] + name, f = null;
    try {
      try { f = new File(p); } catch (e0) { f = File(p); }
      f.writeLine(hdr);
      var landed = true;
      try { landed = f.exists(); } catch (e1) {}          // exists() true => the write really created the file
      if (landed) {
        note("output file = " + tryDo("getPath", function () { return f.getPath(); }) + "  (candidate " + (i + 1) + "/" + dirs.length + ")");
        return { f: f, path: p, tried: tried };
      }
      tried.push(p + " (not created)");
    } catch (e) { tried.push(p + " (" + e + ")"); }
  }
  return { f: null, path: "", tried: tried };
}

// ------------------------------- setup -------------------------------
function setupInstrument(chs, cands) {
  Logic.stop();
  tryDo("Time.Mode", function () { Logic.Time.Mode.text = "Repeated"; });
  tryDo("Time.Rate", function () { Logic.Time.Rate.value = RATE_HZ; });
  tryDo("Time.Samples", function () { Logic.Time.Samples.value = Math.round(RATE_HZ * WINDOW_MS / 1000); });
  tryDo("Time.Position", function () { Logic.Time.Position.value = 0; });
  tryDo("Trigger.Trigger", function () { Logic.Trigger.Trigger.text = "Normal"; });
  tryDo("Trigger.Source", function () {
    var pre = [];
    try { pre = Logic.Trigger.Source.preset; } catch (e) {}
    dg("Trigger.Source.preset = [" + pre + "]  current = '" + Logic.Trigger.Source.text + "'");
    for (var i = 0; i < pre.length; i++) {
      if (/detector|analy[sz]er/i.test("" + pre[i])) { Logic.Trigger.Source.text = "" + pre[i]; break; }
    }
    dg("Trigger.Source now = '" + Logic.Trigger.Source.text + "'");
  });
  // per-channel trigger, history-proof: EVERY named channel -> Ignore first (clears a stale Rise left on a previous REF), THEN REF -> Rise
  var all = allNamedNames(), refPin = pinOf(REF);
  for (var ti = 0; ti < all.length; ti++) {
    (function (nm) { tryDo(nm + ".Trigger=Ignore", function () { chanByName(nm).Trigger.text = "Ignore"; }); })(all[ti]);
  }
  tryDo(REF + ".Trigger=Rise", function () { chs[REF].Trigger.text = "Rise"; });
  for (var ai = 0; ai < all.length; ai++) {            // rename ghosts of the ref sit on the SAME pin: keep them consistent with the ref (Rise)
    (function (nm) { if (nm !== REF && refPin && pinOf(nm) === refPin) tryDo(nm + ".Trigger=Rise (ref-pin alias)", function () { chanByName(nm).Trigger.text = "Rise"; }); })(all[ai]);
  }
  var bad = [];
  for (var vi = 0; vi < all.length; vi++) {            // read back: only REF may be Rise, everything else Ignore
    (function (nm) {
      var t = tryDo(nm + ".Trigger readback", function () { return "" + chanByName(nm).Trigger.text; });
      var want = (nm === REF || (refPin && pinOf(nm) === refPin)) ? "rise" : "ignore";
      if (("" + t).toLowerCase() !== want) bad.push(nm + "=" + t);
    })(all[vi]);
  }
  if (bad.length) print("[warn] trigger readback mismatch (expected only " + REF + "=Rise, rest Ignore): " + bad.join(" "));
  else note("triggers: " + REF + "=Rise (pin " + (refPin || "?") + "), " + (all.length - 1) + " other named channels=Ignore, ref-pin aliases=Rise like the ref (read back OK)");
  tryDo("config", function () { Logic.config(); });
  note("Time: rate.real=" + tryDo("rate", function () { return Logic.Time.Rate.real; }) +
     " samples.real=" + tryDo("samples", function () { return Logic.Time.Samples.real; }) +
     " base.real(s)=" + tryDo("base", function () { return Logic.Time.Base.real; }) +
     " position=" + tryDo("pos", function () { return Logic.Time.Position.value; }) +
     " mode='" + tryDo("mode", function () { return Logic.Time.Mode.text; }) + "'" +
     " trigger='" + tryDo("trig", function () { return Logic.Trigger.Trigger.text; }) + "'");
}

// ------------------------------- measurement -------------------------------
function bitsOf(ch) {                       // getData() -> array of 0/1
  var raw = ch.getData(), n = raw.length, a = new Array(n);
  for (var i = 0; i < n; i++) a[i] = (raw[i] > 0) ? 1 : 0;   // works for 0/1 numbers, "0"/"1" strings, booleans
  return a;
}
function risingIdx(a) {
  var r = [];
  for (var i = 1; i < a.length; i++) if (a[i] === 1 && a[i - 1] === 0) r.push(i);
  return r;
}
function nearest(list, target) {            // element of list closest to target (undefined if empty)
  var best, bd = 1e300;
  for (var i = 0; i < list.length; i++) { var d = Math.abs(list[i] - target); if (d < bd) { bd = d; best = list[i]; } }
  return best;
}
// sample path: offsets in ns, times from sample index / real rate
function measureSamples(chs, rate) {
  var ref = risingIdx(bitsOf(chs[REF])), n = 0;
  var res = { ok: false, refN: ref.length, off: {}, miss: [] };
  n = chs[REF].getData().length;
  if (!ref.length) return res;
  var refIdx = nearest(ref, n / 2);
  for (var k = 0; k < LRUS.length; k++) {
    var e = risingIdx(bitsOf(chs[LRUS[k]]));
    var b = nearest(e, refIdx);
    if (b === undefined) { res.miss.push(LRUS[k]); res.off[LRUS[k]] = null; }
    else res.off[LRUS[k]] = Math.round((b - refIdx) / rate * 1e9);
  }
  res.ok = true;
  return res;
}
// events path: stamps assumed to be seconds on one common time axis; only transitions 0->1 count as rising
function evRises(ch) { return evRisesRaw({ ev: ch.getEvents(), st: ch.getEventStamps() }); }
function copyArr(a) { var o = new Array(a.length); for (var i = 0; i < a.length; i++) o[i] = a[i]; return o; }
// (a) read the edge-event arrays of REF + every LRU into PLAIN JS arrays (safe to use after the instrument is re-armed)
function readRaw(chs) {
  var raw = {}, names = [REF].concat(LRUS);
  for (var i = 0; i < names.length; i++) raw[names[i]] = { ev: copyArr(chs[names[i]].getEvents()), st: copyArr(chs[names[i]].getEventStamps()) };
  return raw;
}
function evRisesRaw(r) {
  var ev = r.ev, st = r.st, out = [], prev = null;
  for (var i = 0; i < st.length; i++) {
    var v = ("" + ev[i]).toLowerCase();
    var cur = (v === "1" || v === "true" || v === "h" || v === "high" || v === "rise" || v === "rising") ? 1 :
              (v === "0" || v === "false" || v === "l" || v === "low" || v === "fall" || v === "falling") ? 0 : -1;
    if (cur < 0) continue;
    if (prev === 0 && cur === 1) out.push(Number(st[i]));
    prev = cur;
  }
  return out;
}
function measureEvents(chs) { return measureFromRaw(readRaw(chs)); }
// (b) offsets from already-read arrays - no instrument access
function measureFromRaw(raw) {
  var ref = evRisesRaw(raw[REF]);
  var res = { ok: false, refN: ref.length, off: {}, miss: [] };
  if (ref.length !== 1) return res;          // need exactly one reference edge to be unambiguous
  for (var k = 0; k < LRUS.length; k++) {
    var e = evRisesRaw(raw[LRUS[k]]);
    var b = nearest(e, ref[0]);
    if (b === undefined) { res.miss.push(LRUS[k]); res.off[LRUS[k]] = null; }
    else res.off[LRUS[k]] = Math.round((b - ref[0]) * 1e9);
  }
  res.ok = true;
  return res;
}
function agree(a, b, tolNs) {
  if (!a.ok || !b.ok) return false;
  for (var k = 0; k < LRUS.length; k++) {
    var x = a.off[LRUS[k]], y = b.off[LRUS[k]];
    if ((x === null) !== (y === null)) return false;
    if (x !== null && Math.abs(x - y) > tolNs) return false;
  }
  return true;
}

// first-capture diagnostics: tells us exactly which API variant works
function firstCaptureDiag(chs, rate) {
  dg("--- first capture diagnostics ---");
  dg("Logic.State.text = '" + tryDo("State", function () { return Logic.State.text; }) + "'");
  dg("Time.taken = " + tryDo("taken", function () { return Logic.Time.taken; }));
  dg("Time.taken3 = " + tryDo("taken3", function () { var t = Logic.Time.taken3; return "(" + (typeof t) + ") " + t; }));
  dg("Time.samples.real = " + tryDo("s", function () { return Logic.Time.Samples.real; }) + "  rate.real = " + tryDo("r", function () { return Logic.Time.Rate.real; }) +
     "  position = " + tryDo("p", function () { return Logic.Time.Position.value; }));
  var names = [REF].concat(LRUS.slice(0, 1));
  for (var i = 0; i < names.length; i++) {
    var c = chs[names[i]], nm = names[i];
    tryDo(nm + ".getData", function () {
      var d = c.getData();
      var ones = 0; for (var j = 0; j < d.length; j++) if (d[j] > 0) ones++;
      dg(nm + ".getData(): length=" + d.length + " typeof[0]=" + (typeof d[0]) + " first8=[" + head(d, 8) + "] ones=" + ones);
    });
    tryDo(nm + ".getEvents", function () { var e = c.getEvents(); dg(nm + ".getEvents(): length=" + e.length + " first10=[" + head(e, 10) + "]"); });
    tryDo(nm + ".getEventStamps", function () { var s = c.getEventStamps(); dg(nm + ".getEventStamps(): length=" + s.length + " first10=[" + head(s, 10) + "]"); });
    tryDo(nm + ".trigger", function () { dg(nm + ".Trigger.text = '" + c.Trigger.text + "'"); });
  }
  var sIdx = tryDo("refIdx", function () { var r = risingIdx(bitsOf(chs[REF])); dg(REF + " rising idx in buffer (sample path): [" + head(r, 6) + "]  buffer centre = " + (chs[REF].getData().length / 2)); });
  dg("--- end diagnostics ---");
}

// ------------------------------- main -------------------------------
// one trigger wait. returns "ok" | "retry" (timeout, try again) | "stop" (user stop / too many timeouts). S.now = wall clock at trigger.
function waitPulse(S) {
  S.wasArmed = S.armed;
  if (!S.armed) { Logic.single(); S.armed = true; }       // v0.6: the decoupled path has already re-armed
  var tw = tnow();
  var ok = Logic.wait(TIMEOUT_S);
  S.waitMs = tnow() - tw;
  S.armed = false;                                       // a finished or timed-out wait leaves the instrument idle/stopped (timeout path calls stop())
  S.now = new Date();
  if (!ok) {
    var st = tryDo("State", function () { return Logic.State.text; }) || "";
    if (/stop|disabled/i.test(st)) { print("Stopped (state=" + st + ")"); return "stop"; }
    S.tmo++;
    print("timeout waiting for a " + REF + " rising edge (" + S.tmo + "/" + MAX_TIMEOUTS + ") state='" + st + "'");
    if (S.tmo >= MAX_TIMEOUTS) { print("ERROR: no trigger - check " + REF + " wiring, ref polarity and Trigger.Source"); return "stop"; }
    Logic.stop();
    return "retry";
  }
  S.tmo = 0;
  return "ok";
}

// capture DISCOVER_N pulses and decide which named channels are LRUs. returns {caps, kept, excluded} or null (stopped / failed)
function discover(chs, cands, S) {
  var caps = [], tries = 0;
  while (caps.length < DISCOVER_N && tries < MAX_DISCOVER_TRIES) {
    var w = waitPulse(S);
    if (w === "stop") return null;
    if (w === "retry") continue;
    tries++;
    if (!S.firstDone) { if (!QUIET) firstCaptureDiag(chs, RATE_HZ); S.firstDone = true; }
    var ref = tryDo("evRises " + REF, function () { return evRises(chs[REF]); });
    if (!ref || ref.length !== 1) { print("discovery: capture skipped, " + REF + " rising edges = " + (ref ? ref.length : "unreadable") + " (need exactly 1)"); continue; }
    var cap = { now: S.now, n: {}, off: {} };
    for (var i = 0; i < cands.length; i++) {
      (function (nm) {
        var e = tryDo("evRises " + nm, function () { return evRises(chs[nm]); });
        if (!e) { cap.n[nm] = -1; return; }
        cap.n[nm] = e.length;
        if (e.length === 1) cap.off[nm] = Math.round((e[0] - ref[0]) * 1e9);
      })(cands[i]);
    }
    caps.push(cap);
  }
  if (caps.length < DISCOVER_N) { print("ERROR: only " + caps.length + "/" + DISCOVER_N + " usable discovery captures in " + tries + " tries - cannot discover the LRU set"); return null; }
  var kept = [], excluded = [];
  for (var c = 0; c < cands.length; c++) {
    var nm = cands[c], counts = [], good = true;
    for (var q = 0; q < caps.length; q++) { counts.push(caps[q].n[nm]); if (caps[q].n[nm] !== 1) good = false; }
    if (good) kept.push(nm); else excluded.push(nm + "[" + counts.join("/") + "]");
  }
  return { caps: caps, kept: kept, excluded: excluded };
}

// write the buffered rows with ONE appendLine call (rows joined by newlines). force = end/Stop. a failed write keeps the rows for the next try.
function fileSize(f) { try { var z = f.getSize(); return (typeof z === "number" && z >= 0) ? z : -1; } catch (e) { return -1; } }
// append text (+ newline) to the open CSV. returns true if it landed. NEVER writeLine here: writeLine would overwrite the whole file.
function appendText(S, text) {
  var order = ["appendLine", "append"], f = S.f, sz0 = fileSize(f), lastErr = "";
  for (var i = 0; i < order.length; i++) {
    var m = order[i];
    if (typeof f[m] !== "function") continue;
    try {
      f[m](m === "append" ? text + "\n" : text);
      if (S.appendM !== m) { S.appendM = m; dg("CSV append method in use: " + m); }
      return true;
    } catch (e) {
      lastErr = m + ": " + e;
      var sz1 = fileSize(f);
      if (sz0 >= 0 && sz1 > sz0) {                       // threw AFTER writing: the data is in the file - do not retry (would duplicate rows)
        S.appendThrows++;
        if (S.appendThrows <= 3) print("[warn] csv append threw after the data landed (" + lastErr + ") - rows kept once; further repeats are only counted");
        return true;
      }
    }
  }
  S.flushFails++;
  if (S.flushFails <= 3) print("[warn] csv flush FAILED, rows kept in memory and retried next flush: " + (lastErr || "no append/appendLine method on the File object"));
  return false;
}
function flushCsv(S, force) {
  if (!S.buf.length || (!force && S.buf.length < FLUSH_N)) return;
  var t0 = tnow();
  if (appendText(S, S.buf.join("\n"))) S.buf = [];
  S.ph.f.push(tnow() - t0);
}
function rearm(S) { Logic.single(); S.armed = true; }
function phaseNote(S, nm, ms) { S.ph[nm].push(ms); if (ms > OUTLIER_MS && S.outl.length < 25) S.outl.push("#" + S.got + ":" + nm + "=" + ms + "ms"); }

// one CSV row + running stats for one pulse (used for the discovery pulses and every later pulse)
function emit(S, now, m, fb, extra) {
  var flags = [];
  if (m.refN !== 1) flags.push("refN=" + m.refN);
  if (fb) { flags.push(fb); gFallbacks++; }
  if (extra) flags.push(extra);
  var row = isoUtc(now) + "," + now.getTime(), vals = [0];
  for (var k = 0; k < LRUS.length; k++) {
    var v = m.off[LRUS[k]];
    if (v === null || v === undefined) { row += ","; flags.push("MISS:" + LRUS[k]); S.missN[LRUS[k]]++; }
    else { row += "," + v; S.acc[LRUS[k]].push(v); vals.push(v); }
  }
  row += "," + flags.join(" ");
  S.buf.push(row);
  if (S.got < 5 || (S.got % 20) === 0 || flags.length) print(row);     // flagged rows (MISS / fallback / refN) are ALWAYS shown, even when QUIET
  if (vals.length === LRUS.length + 1) S.spreads.push(mx(vals) - mn(vals));
  S.epochs.push(now.getTime());
  S.late.push(!!S.lateCur);
  S.got++;
}

function main() {
  print("timesync_pulse50 v0.7 (auto-discover, pin de-dup, decoupled capture, phase timers, safe CSV append)  ref=" + REF + "  LRUs=auto  rate=" + (RATE_HZ / 1e6) + " MHz  window=" + WINDOW_MS + " ms  pulses=" + PULSES + " (~" + Math.round(PULSES / 60) + " min at 1 Hz)  quiet=" + QUIET);
  tryDo("open Logic", function () { open("Logic"); });
  if (typeof Logic === "undefined") { print("ERROR: no 'Logic' instrument object in this script environment"); return; }
  var connected = tryDo("isConnected", function () { return Device.isConnected(); });
  var dname = tryDo("Device.name", function () { return "" + Device.name; });
  note("Device connected=" + connected + " name='" + dname + "'");
  if (!connected) { print("ERROR: no device connected"); return; }
  if (/demo/i.test(dname || "")) { print("ERROR: Demo device - connect the real Digital Discovery and re-run"); return; }

  dg("Logic.Channels keys: " + channelKeys().join(" "));
  var chs = {}, cands = candidateNames();
  var refc = chanByName(REF);
  if (!refc) { print("ERROR: reference channel '" + REF + "' not found by name - see the 'Logic.Channels keys' [diag] line for the exact names"); return; }
  chs[REF] = refc;
  for (var ci = 0; ci < cands.length; ci++) chs[cands[ci]] = chanByName(cands[ci]);
  var refPin = pinOf(REF), rawN = cands.length;
  note("Pin sample (raw .Pin): " + REF + " typeof=" + tryDo("pin typeof", function () { return typeof refc.Pin; }) + " -> '" + refPin + "'");
  var dd = dedupeByPin(cands, refPin);
  cands = dd.kept;
  if (dd.dropped.length) note("ALIASES dropped (rename ghosts / ref-pin) " + dd.dropped.length + ": " + dd.dropped.join(" | "));
  if (dd.unknown.length) print("[warn] .Pin unreadable for " + dd.unknown.length + " channel(s), NOT de-duplicated: " + dd.unknown.join(" "));
  note("ref " + REF + " (pin " + (refPin || "?") + ") + " + cands.length + " candidate channels to scan (of " + rawN + " named): " + cands.join(" "));
  if (!cands.length) { print("ERROR: no candidate capture channels found besides " + REF); return; }
  if (!QUIET) apiShapeDiag(chs);

  setupInstrument(chs, cands);

  var S = { tmo: 0, armed: false, firstDone: false, got: 0, acc: {}, missN: {}, spreads: [], epochs: [], procMs: [], late: [], lateCur: false, wasArmed: false, waitMs: 0, f: null, buf: [], appendM: "", appendThrows: 0, flushFails: 0, ph: { a: [], b: [], c: [], d: [], f: [] }, outl: [] };
  var d = discover(chs, cands, S);
  if (!d) { print("Aborted during LRU discovery - no CSV written"); return; }
  LRUS = d.kept;
  var withPins = []; for (var wp = 0; wp < LRUS.length; wp++) withPins.push(LRUS[wp] + "(" + (pinOf(LRUS[wp]) || "?") + ")");
  note("DISCOVERED " + LRUS.length + " LRUs, one per pin (exactly one rising edge in each of " + DISCOVER_N + " captures): " + withPins.join(" "));
  note("EXCLUDED " + d.excluded.length + " [edges per discovery capture]: " + d.excluded.join(" "));
  if (!LRUS.length) { print("ERROR: no channel had exactly one rising edge in every discovery capture - nothing to measure (are the LRUs pulsing?)"); return; }
  for (var a = 0; a < LRUS.length; a++) { S.acc[LRUS[a]] = []; S.missN[LRUS[a]] = 0; }

  var hdr = "wall_utc,epoch_ms"; for (var h = 0; h < LRUS.length; h++) hdr += "," + LRUS[h] + "_ns"; hdr += ",flags";
  var out = openOutput("timesync_pulses_" + stamp(new Date()) + ".csv", hdr);
  if (!out.f) { print("ERROR: could not create the output CSV. Tried: " + out.tried.join(" | ") + "  -> create the folder (mkdir -p ~/timesync/results) or fix OUT_DIR at the top"); return; }
  S.f = out.f;
  note("File methods: appendLine=" + (typeof S.f.appendLine) + " append=" + (typeof S.f.append) + " getSize=" + (typeof S.f.getSize) + " writeLine=" + (typeof S.f.writeLine) + "  (rows are appended with appendLine/append only)");
  var fname = out.path;
  print("Logging to " + fname);
  print(hdr);

  var evOK = null, evChecked = 0, evAgree = 0;
  try {
    for (var dc = 0; dc < d.caps.length && S.got < PULSES; dc++) {      // the discovery pulses are real pulses: log them
      var cm = { ok: true, refN: 1, off: {}, miss: [] };
      for (var kk = 0; kk < LRUS.length; kk++) cm.off[LRUS[kk]] = d.caps[dc].off[LRUS[kk]];
      emit(S, d.caps[dc].now, cm, "", "disc");
    }
    while (S.got < PULSES) {
      var w = waitPulse(S);
      if (w === "stop") break;
      if (w === "retry") continue;
      var now = S.now, t0 = tnow();
      S.lateCur = (S.wasArmed && S.waitMs < LATE_MS);        // capture was already waiting when asked: picked up LATE (no pulse lost); wall_utc lags the real trigger
      var rate = tryDo("rate.real", function () { return Logic.Time.Rate.real; }) || RATE_HZ;

      var useEv = (evOK === true), m, fb = "";
      if (useEv) {                                   // validated: DECOUPLED fast path. samples are the per-pulse fallback (sequential)
        var ta = tnow(), raw = tryDo("readRaw", function () { return readRaw(chs); });                 // (a) read edge events
        var rr = raw ? evRisesRaw(raw[REF]) : null;
        if (raw && rr.length === 1) {
          var tb = tnow(); rearm(S); var td = tnow();                                                   // (d) RE-ARM NOW, before any processing
          m = measureFromRaw(raw);                                                                       // (b) offsets
          var tcs = tnow();
          emit(S, now, m, "", ""); flushCsv(S, false);                                                   // (c) buffer row, flush every FLUSH_N
          var tce = tnow();
          phaseNote(S, "a", tb - ta); phaseNote(S, "d", td - tb); phaseNote(S, "b", tcs - td); phaseNote(S, "c", tce - tcs);
          S.procMs.push(tce - t0 + 0);
          continue;
        }
        m = measureSamples(chs, rate); fb = "samples-fallback";
      } else {                                       // first VERIFY_N pulses after discovery: measure both ways and compare
        var sm = measureSamples(chs, rate);
        m = sm;
        if (evChecked < VERIFY_N) {
          var ev = tryDo("measureEvents", function () { return measureEvents(chs); });
          evChecked++;
          var ag = ev ? agree(sm, ev, 1.5e9 / rate) : false;
          if (ag) evAgree++;
          dg("verify " + evChecked + "/" + VERIFY_N + ": events-vs-samples agree=" + ag + (ev ? "" : " (events path unavailable)") +
             "  samples=" + JSON.stringify(sm.off) + "  events=" + (ev ? JSON.stringify(ev.off) : "n/a"));
          if (evChecked === VERIFY_N) {
            evOK = (evAgree === VERIFY_N);
            note("events path " + (evOK ? "VALIDATED (events == samples on " + VERIFY_N + " pulses) - using it from now on" : "NOT validated - sticking with the sample path (slow with " + LRUS.length + " LRUs: expect skipped pulses, see gaps in the summary)"));
          }
        }
      }
      if (!m.ok) {
        print("pulse skipped: no " + REF + " rising edge in buffer (refN=" + m.refN + ")");
        S.got++; continue;
      }
      emit(S, now, m, fb, "");
      S.procMs.push(new Date().getTime() - t0);
    }
  } finally {
    flushCsv(S, true);
    summary(S.acc, S.spreads, S.epochs, S.missN, S.got, fname, S.procMs, S.ph, S.outl, S.late, { fails: S.flushFails, throws: S.appendThrows });
  }
}

function summary(acc, spreads, epochs, missN, got, fname, procMs, ph, outl, late, flushStats) {
  print("");
  print("=== SUMMARY (" + got + " pulses, " + fname + ") ===");
  print("LRU        n   mean_us   std_us   min_us   max_us  miss");
  for (var k = 0; k < LRUS.length; k++) {
    var v = acc[LRUS[k]];
    if (!v.length) { print(LRUS[k] + "  n=0  miss=" + missN[LRUS[k]]); continue; }
    print(LRUS[k] + "  " + v.length + "  " + us(mean(v)) + "  " + us(pstd(v)) + "  " + us(mn(v)) + "  " + us(mx(v)) + "  " + missN[LRUS[k]]);
  }
  if (spreads.length) print("Per-pulse worst-case spread incl. " + REF + "=0 (us): mean=" + us(mean(spreads)) + " min=" + us(mn(spreads)) + " max=" + us(mx(spreads)) + " over " + spreads.length + " pulses");
  var gaps = 0;
  var lates = 0;
  for (var i = 1; i < epochs.length; i++) {
    if (late && late[i]) lates++;
    else if (epochs[i] - epochs[i - 1] > 1500) gaps++;       // a late pickup has a long interval because the previous row was slow, not because a pulse was lost
  }
  print("Pulse gaps > 1.5 s (= SKIPPED pulses; late pickups excluded): " + gaps + "   | late pickups (pulse arrived during processing, nothing lost): " + lates);
  if (procMs && procMs.length) print("Per-pulse processing after trigger (ms): mean=" + mean(procMs).toFixed(0) + " max=" + mx(procMs) + " over " + procMs.length + " pulses (must stay well under 1000 or the next pulse is skipped)");
  if (ph && ph.a.length) {
    var pn = [["a", "read edge events (before re-arm)"], ["d", "re-arm Logic.single()"], ["b", "offset compute"], ["c", "CSV row buffer + flush"], ["f", "  of which CSV flush writes"]];
    print("Decoupled pulses: " + ph.a.length + "  | critical path = a + d (trigger -> re-armed). phase  mean_ms  max_ms  n");
    for (var pi = 0; pi < pn.length; pi++) { var v = ph[pn[pi][0]]; if (v.length) print("  " + pn[pi][0] + "  " + mean(v).toFixed(1) + "  " + mx(v) + "  " + v.length + "   " + pn[pi][1]); }
    print("Phase outliers > " + OUTLIER_MS + " ms (pulse #:phase=ms): " + (outl.length ? outl.join(" ") : "none"));
  }
  if (flushStats && (flushStats.fails || flushStats.throws)) print("CSV flush problems: failed flushes=" + flushStats.fails + " (rows retried) | appends that threw after landing=" + flushStats.throws);
  print("Events-path fallbacks to the sample path: " + gFallbacks);
}

main();
