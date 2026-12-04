/* Offline systolic array demo: 3x3 default (M=N=K=3) + 8x8 full array (M=N=K=8, 64 PEs).
 * Classic script, zero dependencies, file:// safe.
 * Reads window.NPU_TRACE_3 (trace3.js) and window.NPU_TRACE_8 (trace8.js).
 * Never fabricates missing samples or synthetic clocks; derives active edge window dynamically. */
(function () {
  "use strict";

  var A = 0, B = 1, AV = 2, BV = 3, PROD = 4, PV = 5, ACC = 6, COMMIT = 7;
  var ROWS = 8, COLS = 8, PES = 64;
  var MAX_ERRORS = 25;
  var RULER_H = 24, LANE_H = 27;

  var PRESETS = {
    "3x3": { key: "3x3", size: 3, global: "NPU_TRACE_3", file: "trace3.js", playMs: 850 },
    "8x8": { key: "8x8", size: 8, global: "NPU_TRACE_8", file: "trace8.js", playMs: 500 }
  };
  var PRESET_ORDER = ["3x3", "8x8"];

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function isInt(v) { return typeof v === "number" && isFinite(v) && Math.floor(v) === v; }
  function isBit(v) { return v === 0 || v === 1 || v === null; }
  function isSample(v) { return v === null || isInt(v); }
  function fmt(v) { return v === null || v === undefined ? "X" : String(v); }
  function sgn(v) { return v === null || v === undefined ? "X" : v < 0 ? "(" + v + ")" : String(v); }
  function peName(p) { return "PE(" + Math.floor(p / COLS) + "," + (p % COLS) + ")"; }

  /* ---------- Strict Per-Preset Trace Validation ---------- */

  function validate(t, spec) {
    var errors = [];
    function err(msg) { if (errors.length < MAX_ERRORS) errors.push(msg); }
    if (t === undefined || t === null) {
      err("window." + spec.global + " is not defined: " + spec.file + " is missing, still being generated, or failed to load.");
      return { errors: errors };
    }
    if (typeof t !== "object") { err("window." + spec.global + " is not an object."); return { errors: errors }; }

    if (!t.meta || typeof t.meta !== "object") err("meta is missing.");
    else ["vector", "revision", "source"].forEach(function (k) {
      if (typeof t.meta[k] !== "string" || !t.meta[k]) err("meta." + k + " is missing.");
    });

    function matrix(name) {
      var m = t[name];
      if (!Array.isArray(m) || !m.length || !Array.isArray(m[0]) || !m[0].length) {
        err(name + " is missing or is not a non-empty row-major matrix.");
        return null;
      }
      var cols = m[0].length;
      for (var r = 0; r < m.length; r++) {
        if (!Array.isArray(m[r]) || m[r].length !== cols) { err(name + " row " + r + " is not " + cols + " wide."); return null; }
        for (var c = 0; c < cols; c++) {
          if (!isSample(m[r][c])) { err(name + "[" + r + "][" + c + "] is not an integer or null."); return null; }
        }
      }
      return { rows: m.length, cols: cols };
    }

    var da = matrix("a"), db = matrix("b"), dg = matrix("golden"), dobs = matrix("observed");
    var dims = null;
    if (da && db) {
      if (da.cols !== db.rows) {
        err("Inner dimensions differ: a is " + da.rows + "x" + da.cols + ", b is " + db.rows + "x" + db.cols + ".");
      } else {
        dims = { m: da.rows, k: da.cols, n: db.cols };
        if (dims.m !== spec.size || dims.k !== spec.size || dims.n !== spec.size) {
          err("Preset " + spec.key + " requires M=N=K=" + spec.size + ", got M=" + dims.m + ", K=" + dims.k + ", N=" + dims.n + ".");
        }
        if (dims.m > ROWS || dims.n > COLS) err("Output " + dims.m + "x" + dims.n + " exceeds the 8x8 array.");
        [["golden", dg], ["observed", dobs]].forEach(function (pair) {
          if (pair[1] && (pair[1].rows !== dims.m || pair[1].cols !== dims.n))
            err(pair[0] + " is " + pair[1].rows + "x" + pair[1].cols + ", expected " + dims.m + "x" + dims.n + ".");
        });
      }
    }

    var f = t.frames;
    if (!Array.isArray(f) || !f.length) { err("frames is missing or empty."); return { errors: errors }; }
    var c0 = f[0] && f[0].cycle;
    if (!isInt(c0)) err("frames[0].cycle is not an integer edge index.");
    for (var i = 0; i < f.length && errors.length < MAX_ERRORS; i++) {
      var fr = f[i];
      if (!fr || typeof fr !== "object") { err("frames[" + i + "] is not an object."); continue; }
      if (isInt(c0) && fr.cycle !== c0 + i) err("frames[" + i + "].cycle is " + fr.cycle + ", expected contiguous edge " + (c0 + i) + ".");
      ["start", "active", "done", "jobDone"].forEach(function (k) {
        if (!isBit(fr[k])) err("frames[" + i + "]." + k + " is not 0, 1 or null.");
      });
      if (!Array.isArray(fr.pes) || fr.pes.length !== PES) { err("frames[" + i + "].pes does not hold 64 PEs."); continue; }
      for (var p = 0; p < PES; p++) {
        var s = fr.pes[p];
        if (!Array.isArray(s) || s.length !== 8) { err("frames[" + i + "].pes[" + p + "] is not an 8-field record."); break; }
        if (!isSample(s[A]) || !isSample(s[B]) || !isSample(s[PROD]) || !isSample(s[ACC]) ||
            !isBit(s[AV]) || !isBit(s[BV]) || !isBit(s[PV]) || !isBit(s[COMMIT])) {
          err("frames[" + i + "].pes[" + p + "] (" + peName(p) + ") has an invalid field.");
          break;
        }
      }
    }
    return { errors: errors, dims: dims };
  }

  /* ---------- Derived Trace Indices (Dynamic Active Window) ---------- */

  function pairBit(s) {
    if (s[AV] === 0 || s[BV] === 0) return 0;
    if (s[AV] === 1 && s[BV] === 1) return 1;
    return null;
  }

  function derive(t, dims) {
    var f = t.frames, n = f.length, d = {};
    d.c0 = f[0].cycle;
    d.start = -1;
    d.jobDone = -1;
    for (var i = 0; i < n; i++) {
      if (d.start < 0 && f[i].start === 1) d.start = i;
      if (d.jobDone < 0 && f[i].jobDone === 1) d.jobDone = i;
    }

    d.peMacs = [];
    d.k = [];
    for (var p = 0; p < PES; p++) {
      d.peMacs.push([]);
      d.k.push(new Array(n));
    }

    var count = new Array(PES), known = new Array(PES);
    for (p = 0; p < PES; p++) { count[p] = 0; known[p] = true; }

    for (i = 0; i < n; i++) {
      var fr = f[i];
      for (p = 0; p < PES; p++) {
        var s = fr.pes[p], pb = pairBit(s);
        if (fr.start === 1) { count[p] = 0; known[p] = true; }
        else if (fr.start === null) known[p] = false;

        if (pb === 1) { d.k[p][i] = known[p] ? count[p] : null; count[p]++; }
        else if (pb === 0) d.k[p][i] = -1;
        else { d.k[p][i] = null; known[p] = false; }

        if (s[COMMIT] === 1) d.peMacs[p].push(i);
      }
    }

    var logPes = [];
    for (var r = 0; r < dims.m; r++) {
      for (var c = 0; c < dims.n; c++) logPes.push(r * COLS + c);
    }
    d.logicalPes = logPes;

    var lo = -1, hi = -1, totalMacs = 0;
    for (i = 0; i < n && lo < 0; i++) {
      if (logPes.some(function (q) { return pairBit(f[i].pes[q]) === 1; })) lo = i;
    }
    for (i = n - 1; i >= 0 && hi < 0; i--) {
      if (logPes.some(function (q) { return f[i].pes[q][COMMIT] === 1; })) hi = i;
    }
    logPes.forEach(function (q) { totalMacs += d.peMacs[q].length; });

    if (lo < 0 || hi < lo) { lo = 0; hi = Math.min(n - 1, 7); }
    d.lo = lo;
    d.hi = hi;
    d.from = d.start >= 0 && d.start <= lo ? d.start : 0;
    d.totalMacs = totalMacs;
    return d;
  }

  /* ---------- Viewer State & Cache ---------- */

  var cache = {};
  var T = null, D = null, dims = null, N = 0;
  var state = {
    preset: "3x3",
    comparing: false,
    position: 0,
    idx: 0,
    sel: 0,
    playing: false,
    timer: null,
    epoch: 0,
    waveWidth: 0
  };

  function pe(i, p) { return T.frames[i].pes[p]; }
  function cyc(i) { return D.c0 + i; }

  function consumedBefore(p, i) {
    var cnt = 0;
    for (var j = D.from; j < i; j++) {
      if (pairBit(pe(j, p)) === 1) cnt++;
    }
    return cnt;
  }

  function addedThrough(p, i) {
    var list = D.peMacs[p], cnt = 0;
    for (var m = 0; m < list.length; m++) {
      if (list[m] >= D.from && list[m] <= i) cnt++;
    }
    return cnt;
  }

  function setIdx(i) {
    if (!T) return;
    state.position = Math.max(D.lo, Math.min(lastPosition(), i));
    state.idx = Math.min(D.hi, state.position);
    render();
    ensureWaveCursorVisible();
  }

  function lastPosition() {
    return state.comparing ? D.lo + Math.max(D.hi - D.lo + 1, dims.m * dims.n * dims.k) - 1 : D.hi;
  }

  function showComparison() {
    $("compare-mode").setAttribute("aria-pressed", String(state.comparing));
    $("compare-mode").textContent = state.comparing ? "Return to PE array" : "Compare with scalar GEMM";
    $("p-end").title = state.comparing ? "Finish both schedules (End)" : "Jump to final MAC commit edge (End)";
    $("comparison").hidden = !state.comparing;
    $("detail-workspace").hidden = state.comparing;
    $("wide-mats-panel").hidden = state.comparing || dims.n !== 8;
    $("compare-step").max = lastPosition() - D.lo + 1;
  }

  function ensureWaveCursorVisible() {
    if (!T || !state.waveWidth) return;
    var sc = $("wave-scroll");
    var count = D.hi - D.lo + 1;
    var colW = state.waveWidth / count;
    var x0 = (state.idx - D.lo) * colW, x1 = x0 + colW;
    if (x0 < sc.scrollLeft + 8) sc.scrollLeft = Math.max(0, x0 - 12);
    else if (x1 > sc.scrollLeft + sc.clientWidth - 8) sc.scrollLeft = x1 - sc.clientWidth + 12;
  }

  /* ---------- Preset Switching (Zero Stale State / Animation) ---------- */

  function syncPresetButtons() {
    PRESET_ORDER.forEach(function (k) {
      var btn = $("preset-" + k);
      var active = state.preset === k;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-checked", active ? "true" : "false");
      btn.tabIndex = active ? 0 : -1;
    });
    document.body.setAttribute("data-preset", state.preset);
  }

  function mountMatricesForPreset(isWide) {
    var block = $("mats-block");
    block.hidden = false;
    var inlineHost = $("inline-mats-host");
    var widePanel = $("wide-mats-panel");
    var wideHost = $("wide-mats-host");
    if (isWide) {
      widePanel.hidden = false;
      if (wideHost.firstChild !== block) wideHost.appendChild(block);
    } else {
      widePanel.hidden = true;
      if (inlineHost.firstChild !== block) inlineHost.appendChild(block);
    }
  }

  function selectPreset(key) {
    if (!PRESETS[key]) return;
    stop();
    state.epoch++;
    state.preset = key;
    syncPresetButtons();

    var spec = PRESETS[key];
    var raw = window[spec.global];
    var entry = cache[key];
    if (!entry || entry.raw !== raw) {
      var v;
      try { v = validate(raw, spec); } catch (ex) { v = { errors: ["Trace validation crashed: " + ex.message] }; }
      if (!v.errors.length && v.dims) {
        entry = { raw: raw, ok: true, dims: v.dims, derived: derive(raw, v.dims) };
      } else {
        entry = { raw: raw, ok: false, errors: v.errors.length ? v.errors : ["Matrix dimensions could not be established."] };
      }
      cache[key] = entry;
    }

    if (!entry.ok) {
      T = null; D = null; dims = null; N = 0;
      showError(spec, entry.errors);
      return;
    }

    T = entry.raw;
    dims = entry.dims;
    N = T.frames.length;
    D = entry.derived;
    state.sel = 0;
    state.idx = D.lo;
    state.position = D.lo;

    $("error").hidden = true;
    $("transport").hidden = false;
    $("principle").hidden = false;
    $("pe-commits").hidden = spec.size !== 8;
    mountMatricesForPreset(spec.size === 8);
    showComparison();

    $("stage-scroll").scrollLeft = 0;
    $("wave-scroll").scrollLeft = 0;

    renderStaticMeta(spec);
    buildWaveDOM();
    render();
  }

  function showError(spec, errors) {
    $("principle").hidden = true;
    $("transport").hidden = true;
    $("meta-pills").textContent = "";
    $("error").hidden = false;
    $("error-title").textContent = spec.key + " trace unavailable (" + spec.file + ")";
    $("error-summary").textContent = errors.length === 1
      ? "The " + spec.key + " trace could not be loaded:"
      : "The " + spec.key + " trace failed validation (" + errors.length + (errors.length >= MAX_ERRORS ? "+" : "") + " problems):";
    var list = $("error-list");
    list.textContent = "";
    errors.forEach(function (m) { list.appendChild(el("li", null, m)); });
  }

  /* ---------- Header & Playback Bar ---------- */

  function renderStaticMeta(spec) {
    var pills = $("meta-pills");
    pills.textContent = "";
    var rev = T.meta.revision.length > 10 ? T.meta.revision.slice(0, 10) : T.meta.revision;
    var items = [
      { text: T.meta.vector, title: "Vector fixture: " + T.meta.vector },
      { text: "M=N=K=" + spec.size, title: "Verified dimensions: " + dims.m + "×" + dims.k + " · " + dims.k + "×" + dims.n },
      { text: "rev " + rev, title: "Revision: " + T.meta.revision },
      { text: "edges " + cyc(D.lo) + "–" + cyc(D.hi) + " / " + N, title: "Active systolic window within " + N + " captured RTL edges" }
    ];
    items.forEach(function (it) {
      var sp = el("span", "meta-pill", it.text);
      sp.title = it.title;
      pills.appendChild(sp);
    });

    var peTotal = dims.m * dims.n;
    $("stage-title").textContent = dims.m + "×" + dims.n + " PE Array (" + peTotal + " PEs)";
    $("dim-a").textContent = "(" + dims.m + "×" + dims.k + ")";
    $("dim-b").textContent = "(" + dims.k + "×" + dims.n + ")";
    $("dim-c").textContent = "(" + dims.m + "×" + dims.n + ", click)";
    $("wave-window-badge").textContent = (D.hi - D.lo + 1) + " edges (" + cyc(D.lo) + "–" + cyc(D.hi) + ")";
  }

  function renderTransport() {
    var i = state.idx;
    var steps = D.hi - D.lo + 1, step = i - D.lo + 1;
    var macsNow = D.logicalPes.filter(function (q) { return pe(i, q)[COMMIT] === 1; }).length;
    var pairsNow = D.logicalPes.filter(function (q) { return pairBit(pe(i, q)) === 1; }).length;

    var desc;
    if (i === D.lo) desc = "first pair enters";
    else if (i === D.hi && macsNow) desc = "final MAC commit";
    else if (macsNow && pairsNow) desc = pairsNow + " in · " + macsNow + " MAC" + (macsNow > 1 ? "s" : "");
    else if (macsNow) desc = macsNow + " MAC" + (macsNow > 1 ? "s" : "") + " commit";
    else desc = "wavefront shift";

    var stepEl = $("p-step");
    stepEl.textContent = "";
    stepEl.appendChild(el("strong", null, "Edge " + cyc(i)));
    stepEl.appendChild(document.createTextNode(" · " + step + "/" + steps + " · " + desc));
    if (state.comparing) stepEl.textContent = "Comparison step " + (state.position - D.lo + 1) + " / " + (lastPosition() - D.lo + 1);

    $("stage-edge-badge").textContent = "posedge " + cyc(i);
    $("p-reset").disabled = state.position <= D.lo;
    $("p-back").disabled = state.position <= D.lo;
    $("p-next").disabled = state.position >= lastPosition();
    $("p-end").disabled = state.position >= lastPosition();
    $("p-play").textContent = state.playing ? "❚❚ Pause" : "▶ Play";
  }

  /* ---------- Systolic Stage (3x3 Detailed & 8x8 Compact 64-PE) ---------- */

  function renderStage(i) {
    if (dims.m <= 3 && dims.n <= 3 && dims.k <= 3) renderStage3x3(i);
    else renderStage8x8(i);
  }

  function renderStage3x3(i) {
    var host = $("p-stage");
    host.className = "p-stage stage-3x3";
    host.textContent = "";

    var colsCss = ["126px"];
    for (var c = 0; c < dims.n; c++) {
      if (c > 0) colsCss.push("20px");
      colsCss.push("minmax(132px, 1fr)");
    }
    host.style.gridTemplateColumns = colsCss.join(" ");

    var corner = el("div", "stage-corner");
    corner.appendChild(el("div", "cb", "B[k,c] ↓"));
    corner.appendChild(el("div", "ca", "A[r,k] →"));
    host.appendChild(corner);

    for (c = 0; c < dims.n; c++) {
      if (c > 0) host.appendChild(el("div"));
      var topPe = c, usedB = consumedBefore(topPe, i), inBNow = pe(i, topPe)[BV] === 1;
      var blane = el("div", "b-lane");
      blane.appendChild(el("span", "lane-lbl", "B[·," + c + "]"));
      var bstack = el("div", "b-slots");
      for (var k = dims.k - 1; k >= 0; k--) {
        var bcls = "q-chip";
        if (k < usedB) bcls += " q-spent";
        else if (k === usedB && inBNow) bcls += " q-next-b";
        var bchip = el("span", bcls, fmt(T.b[k][c]));
        bchip.title = "B[" + k + "][" + c + "] = " + fmt(T.b[k][c]);
        bstack.appendChild(bchip);
      }
      blane.appendChild(bstack);
      blane.appendChild(el("span", "flow-in-arrow" + (inBNow ? " on-b" : ""), inBNow ? "↓ b=" + fmt(pe(i, topPe)[B]) : "↓"));
      host.appendChild(blane);
    }

    for (var r = 0; r < dims.m; r++) {
      if (r > 0) {
        host.appendChild(el("div"));
        for (c = 0; c < dims.n; c++) {
          if (c > 0) host.appendChild(el("div"));
          var dstPe = r * COLS + c, fwdB = pe(i, dstPe)[BV] === 1;
          var vlink = el("div", "v-link" + (fwdB ? " active" : ""), fwdB ? "↓ " + fmt(pe(i, dstPe)[B]) : "↓");
          vlink.title = fwdB ? "b=" + fmt(pe(i, dstPe)[B]) + " forwarded down to " + peName(dstPe) : "No valid b forwarded on this edge";
          host.appendChild(vlink);
        }
      }

      var leftPe = r * COLS, usedA = consumedBefore(leftPe, i), inANow = pe(i, leftPe)[AV] === 1;
      var alane = el("div", "a-lane");
      alane.appendChild(el("span", "lane-lbl", "A[" + r + ",·]"));
      var aslots = el("div", "a-slots");
      for (k = dims.k - 1; k >= 0; k--) {
        var acls = "q-chip";
        if (k < usedA) acls += " q-spent";
        else if (k === usedA && inANow) acls += " q-next-a";
        var achip = el("span", acls, fmt(T.a[r][k]));
        achip.title = "A[" + r + "][" + k + "] = " + fmt(T.a[r][k]);
        aslots.appendChild(achip);
      }
      aslots.appendChild(el("span", "flow-in-arrow" + (inANow ? " on-a" : ""), "→"));
      alane.appendChild(aslots);
      host.appendChild(alane);

      for (c = 0; c < dims.n; c++) {
        if (c > 0) {
          var rightPe = r * COLS + c, fwdA = pe(i, rightPe)[AV] === 1;
          var hlink = el("div", "h-link" + (fwdA ? " active" : ""), "→");
          hlink.title = fwdA ? "a=" + fmt(pe(i, rightPe)[A]) + " forwarded right to " + peName(rightPe) : "No valid a forwarded on this edge";
          host.appendChild(hlink);
        }
        host.appendChild(buildPeCard3x3(i, r, c));
      }
    }
  }

  function buildPeCard3x3(i, r, c) {
    var p = r * COLS + c, s = pe(i, p), pb = pairBit(s);
    var doneCount = addedThrough(p, i), isComplete = doneCount === dims.k;
    var card = el("div", "pe-card pick");
    if (pb === 1) card.className += " arriving";
    if (s[COMMIT] === 1) card.className += " committing";
    if (p === state.sel) card.className += " sel";

    card.tabIndex = 0;
    card.setAttribute("role", "button");
    card.dataset.r = r;
    card.dataset.c = c;
    card.setAttribute("aria-pressed", p === state.sel ? "true" : "false");
    card.setAttribute("aria-label", peName(p) + " C[" + r + "][" + c + "], acc " + fmt(s[ACC]));

    var top = el("div", "pe-top");
    var idWrap = el("span");
    idWrap.appendChild(el("span", "pe-id", "PE(" + r + "," + c + ") "));
    idWrap.appendChild(el("span", "pe-target", "C[" + r + "," + c + "]"));
    top.appendChild(idWrap);

    var kIdx = D.k[p][i];
    if (pb === 1) top.appendChild(el("span", "pe-badge k", kIdx === null ? "k=?" : "k=" + kIdx));
    else if (isComplete) top.appendChild(el("span", "pe-badge done", "✓ " + dims.k + "/" + dims.k));
    else top.appendChild(el("span", "pe-badge idle", doneCount + "/" + dims.k));
    card.appendChild(top);

    var ops = el("div", "pe-ops");
    if (s[AV] === null || s[BV] === null) {
      ops.appendChild(el("span", "op-chip unk", "in: X"));
    } else if (s[AV] === 1 || s[BV] === 1) {
      if (s[AV] === 1) ops.appendChild(el("span", "op-chip a", "a " + fmt(s[A]) + " →"));
      if (s[BV] === 1) ops.appendChild(el("span", "op-chip b", "b " + fmt(s[B]) + " ↓"));
    } else {
      ops.appendChild(el("span", "op-idle", "in: idle"));
    }
    card.appendChild(ops);

    var pipe = el("div", "pe-pipe");
    if (s[COMMIT] === 1 && i > 0) {
      var prevP = pe(i - 1, p)[PROD];
      var mc = el("span", "mac-chip", "+ " + sgn(prevP));
      mc.title = "Previous edge prod_q = " + fmt(prevP) + " added on this edge";
      pipe.appendChild(mc);
    } else if (s[COMMIT] === null) {
      pipe.appendChild(el("span", "op-chip unk", "mac: X"));
    } else {
      pipe.appendChild(el("span", "mac-idle", "hold"));
    }

    if (s[PV] === 1) {
      var pc = el("span", "prod-chip", "p′=" + fmt(s[PROD]));
      pc.title = "Latched prod_q = " + fmt(s[PROD]) + " after edge (commits next edge)";
      pipe.appendChild(pc);
    } else if (s[PV] === null) {
      pipe.appendChild(el("span", "op-chip unk", "p′=X"));
    }
    card.appendChild(pipe);

    var accRow = el("div", "pe-acc-row");
    accRow.appendChild(el("span", "acc-lbl", "acc"));
    var accCls = "acc-val";
    if (s[ACC] === null) accCls += " bad";
    else if (isComplete) accCls += s[ACC] === T.golden[r][c] ? " final" : " bad";
    accRow.appendChild(el("span", accCls, fmt(s[ACC])));
    card.appendChild(accRow);

    return card;
  }

  function renderStage8x8(i) {
    var host = $("p-stage");
    host.className = "p-stage stage-8x8";
    host.textContent = "";
    host.style.gridTemplateColumns = "64px repeat(" + dims.n + ", minmax(73px, 1fr))";

    var corner = el("div", "stage-corner");
    corner.appendChild(el("div", "cb", "B ↓"));
    corner.appendChild(el("div", "ca", "A →"));
    host.appendChild(corner);

    for (var c = 0; c < dims.n; c++) {
      var topPe = c, topS = pe(i, topPe), inB = topS[BV] === 1;
      var remB = Math.max(0, dims.k - consumedBefore(topPe, i) - (inB ? 1 : 0));
      var bh = el("div", "b8-head" + (inB ? " active" : ""));
      bh.appendChild(el("span", "lane-lbl", "c" + c + " ↓"));
      bh.appendChild(el("span", inB ? "b8-val" : "b8-idle", inB ? "b=" + fmt(topS[B]) : (remB ? remB + " q" : "done")));
      bh.title = "Column " + c + " B feeder into PE(0," + c + ")";
      host.appendChild(bh);
    }

    for (var r = 0; r < dims.m; r++) {
      var leftPe = r * COLS, leftS = pe(i, leftPe), inA = leftS[AV] === 1;
      var remA = Math.max(0, dims.k - consumedBefore(leftPe, i) - (inA ? 1 : 0));
      var ah = el("div", "a8-head" + (inA ? " active" : ""));
      ah.appendChild(el("span", "lane-lbl", "r" + r + " →"));
      ah.appendChild(el("span", inA ? "a8-val" : "a8-idle", inA ? "a=" + fmt(leftS[A]) : (remA ? remA + " q" : "done")));
      ah.title = "Row " + r + " A feeder into PE(" + r + ",0)";
      host.appendChild(ah);

      for (c = 0; c < dims.n; c++) {
        host.appendChild(buildPeTile8x8(i, r, c));
      }
    }
  }

  function buildPeTile8x8(i, r, c) {
    var p = r * COLS + c, s = pe(i, p), pb = pairBit(s);
    var doneCount = addedThrough(p, i), isComplete = doneCount === dims.k;
    var tile = el("div", "pe-card pe8-tile pick");
    if (pb === 1) tile.className += " arriving";
    if (s[COMMIT] === 1) tile.className += " committing";
    if (p === state.sel) tile.className += " sel";

    tile.tabIndex = 0;
    tile.setAttribute("role", "button");
    tile.dataset.r = r;
    tile.dataset.c = c;
    tile.setAttribute("aria-pressed", p === state.sel ? "true" : "false");
    tile.setAttribute("aria-label", peName(p) + " C[" + r + "][" + c + "], acc " + fmt(s[ACC]));

    var r1 = el("div", "pe8-r1");
    r1.appendChild(el("span", "pe8-coord", r + "," + c));
    var kIdx = D.k[p][i];
    if (pb === 1) r1.appendChild(el("span", "pe8-k", kIdx === null ? "k?" : "k" + kIdx));
    else if (isComplete) r1.appendChild(el("span", "pe8-done", "✓8"));
    else r1.appendChild(el("span", "pe8-cnt", doneCount + "/" + dims.k));
    tile.appendChild(r1);

    var r2 = el("div", "pe8-r2");
    if (s[AV] === null || s[BV] === null) {
      r2.appendChild(el("span", "op-chip unk", "X"));
    } else if (s[AV] === 1 || s[BV] === 1) {
      r2.appendChild(el("span", s[AV] === 1 ? "pe8-a" : "pe8-idle", s[AV] === 1 ? fmt(s[A]) + "→" : "·"));
      r2.appendChild(el("span", s[BV] === 1 ? "pe8-b" : "pe8-idle", s[BV] === 1 ? fmt(s[B]) + "↓" : "·"));
    } else if (s[COMMIT] === 1 && i > 0) {
      var lastP = pe(i - 1, p)[PROD];
      r2.appendChild(el("span", "pe8-mac", (lastP !== null && lastP >= 0 ? "+" : "") + fmt(lastP)));
    } else {
      r2.appendChild(el("span", "pe8-idle", "idle"));
    }
    tile.appendChild(r2);

    var r3 = el("div", "pe8-r3");
    if (s[COMMIT] === 1 && (s[AV] === 1 || s[BV] === 1) && i > 0) {
      var dot = el("span", "pe8-mac-dot");
      dot.title = "Committing previous prod_q = " + fmt(pe(i - 1, p)[PROD]) + " on this edge";
      r3.appendChild(dot);
    }
    var accCls = "pe8-acc";
    if (s[ACC] === null) accCls += " bad";
    else if (isComplete) accCls += s[ACC] === T.golden[r][c] ? " final" : " bad";
    r3.appendChild(el("span", accCls, fmt(s[ACC])));
    tile.appendChild(r3);

    tile.title = peName(p) + " (C[" + r + "][" + c + "]) @ edge " + cyc(i) +
      "\na=" + fmt(s[A]) + " (av=" + fmt(s[AV]) + "), b=" + fmt(s[B]) + " (bv=" + fmt(s[BV]) + ")" +
      "\nprod_q=" + fmt(s[PROD]) + " (pv=" + fmt(s[PV]) + "), commit=" + fmt(s[COMMIT]) + ", acc=" + fmt(s[ACC]);
    return tile;
  }

  /* ---------- Selected PE Equation & All K Contributions ---------- */

  function renderEquation(i) {
    var p = state.sel, r = Math.floor(p / COLS), c = p % COLS, s = pe(i, p);
    var host = $("p-eq");
    host.textContent = "";

    var done = addedThrough(p, i);
    var kIn = D.k[p][i];
    var kAdd = s[COMMIT] === 1 && i > 0 ? D.k[p][i - 1] : -1;

    var head = el("div", "eq-head");
    head.appendChild(el("span", "eq-title", peName(p) + " → C[" + r + "][" + c + "]"));
    var stText, stCls = "eq-status";
    if (done === dims.k && s[ACC] !== null) {
      var match = s[ACC] === T.golden[r][c];
      stCls += match ? " ok" : " bad";
      stText = match ? "✓ Final " + fmt(s[ACC]) + " = golden" : "✗ Final " + fmt(s[ACC]) + " ≠ " + fmt(T.golden[r][c]);
    } else {
      stText = done + " / " + dims.k + " MACs committed";
    }
    head.appendChild(el("span", stCls, stText));
    host.appendChild(head);

    var terms = el("div", "eq-terms");
    terms.appendChild(el("span", "eq-lhs", "C[" + r + "," + c + "] ="));
    for (var k = 0; k < dims.k; k++) {
      if (k > 0) terms.appendChild(el("span", "eq-plus", "+"));
      var tCls = "term-chip", tip = "queued";
      if (k === kAdd) { tCls += " t-add"; tip = "previous prod_q added on this edge"; }
      else if (k < done) { tCls += " t-done"; tip = "already accumulated"; }
      else if (k === kIn) { tCls += " t-in"; tip = "operands arriving on this edge (latches prod_q)"; }
      var av = T.a[r][k], bv = T.b[k][c];
      var chip = el("span", tCls, sgn(av) + "·" + sgn(bv));
      chip.dataset.k = k;
      chip.title = "k=" + k + " (" + tip + "): " + fmt(av) + " × " + fmt(bv) + " = " + (av !== null && bv !== null ? av * bv : "X");
      terms.appendChild(chip);
    }
    var rhsCls = "eq-rhs" + (done === dims.k && s[ACC] === T.golden[r][c] ? " ok" : "");
    terms.appendChild(el("span", rhsCls, "⇒ acc = " + fmt(s[ACC])));
    host.appendChild(terms);

    var pipe = el("div", "pipe-lines");

    var rIn = el("div", "pipe-row");
    rIn.appendChild(el("span", "pipe-tag in", "Arriving"));
    var tIn = el("span", "pipe-text");
    if (pairBit(s) === 1) {
      tIn.textContent = "a=" + fmt(s[A]) + ", b=" + fmt(s[B]) +
        (kIn !== null && kIn >= 0 ? " (k=" + kIn + ")" : "") +
        " → latches prod_q = " + (s[PV] === 1 ? fmt(s[PROD]) : "X") + " (commits next edge)";
    } else if (pairBit(s) === null) {
      tIn.textContent = "unknown operand validity (X) on this edge";
    } else {
      tIn.textContent = "no valid pair at edge " + cyc(i) + " (prod_valid = 0)";
    }
    rIn.appendChild(tIn);
    pipe.appendChild(rIn);

    var rAdd = el("div", "pipe-row");
    rAdd.appendChild(el("span", "pipe-tag add", "Commit"));
    var tAdd = el("span", "pipe-text");
    if (s[COMMIT] === 1 && i > 0) {
      var before = pe(i - 1, p)[ACC], prevProd = pe(i - 1, p)[PROD];
      tAdd.textContent = "prev prod_q" + (kAdd !== null && kAdd >= 0 ? " (k=" + kAdd + ")" : "") + ": " +
        fmt(before) + " + " + sgn(prevProd) + " = " + fmt(s[ACC]);
    } else if (s[COMMIT] === null) {
      tAdd.textContent = "commit qualification unknown (X)";
    } else {
      tAdd.textContent = "commit = 0 → accumulator holds " + fmt(s[ACC]);
    }
    rAdd.appendChild(tAdd);
    pipe.appendChild(rAdd);

    host.appendChild(pipe);

    if (dims.k === 8) renderCommitCheckpoints(i, p, r, c);
  }

  function renderCommitCheckpoints(i, p, r, c) {
    var box = $("pe-commits");
    box.textContent = "";
    var macEdges = D.peMacs[p];
    var title = el("div", "commits-title");
    title.appendChild(el("strong", null, peName(p) + " 8 MAC Contributions (click to jump)"));
    title.appendChild(el("span", null, "golden C[" + r + "," + c + "] = " + fmt(T.golden[r][c])));
    box.appendChild(title);

    var grid = el("div", "commits-grid");
    for (var k = 0; k < dims.k; k++) {
      var fi = k < macEdges.length ? macEdges[k] : -1;
      var btn = el("button", "commit-step-btn" + (fi === i ? " cur" : (fi >= 0 && fi < i ? " done" : "")));
      btn.type = "button";
      var top = el("span", "cs-top");
      top.appendChild(el("span", null, "k=" + k));
      top.appendChild(el("span", null, fi >= 0 ? "↑" + cyc(fi) : "—"));
      btn.appendChild(top);

      var prodVal = fi > 0 ? pe(fi - 1, p)[PROD] : (T.a[r][k] !== null && T.b[k][c] !== null ? T.a[r][k] * T.b[k][c] : null);
      var accAfter = fi >= 0 ? pe(fi, p)[ACC] : null;
      btn.appendChild(el("span", "cs-val", (prodVal !== null && prodVal >= 0 ? "+" : "") + fmt(prodVal) + " → " + fmt(accAfter)));
      if (fi >= 0) {
        (function (targetIdx) {
          btn.addEventListener("click", function () { stop(); setIdx(targetIdx); });
        })(fi);
      } else {
        btn.disabled = true;
      }
      grid.appendChild(btn);
    }
    box.appendChild(grid);
  }

  /* ---------- Full A, B, C Matrices ---------- */

  function buildMatrixTable(rows, cols, cellFn, pickable, showAxes, extraCls) {
    var tb = el("table", "mat" + (extraCls ? " " + extraCls : ""));
    if (showAxes) {
      var htr = el("tr");
      htr.appendChild(el("th", null, ""));
      for (var hc = 0; hc < cols; hc++) htr.appendChild(el("th", null, String(hc)));
      tb.appendChild(htr);
    }
    for (var r = 0; r < rows; r++) {
      var tr = el("tr");
      if (showAxes) tr.appendChild(el("th", null, String(r)));
      for (var c = 0; c < cols; c++) {
        var info = cellFn(r, c);
        var td = el("td", info.cls || "", info.text);
        if (info.title) td.title = info.title;
        if (pickable) {
          td.className += (td.className ? " " : "") + "pick";
          td.tabIndex = 0;
          td.setAttribute("role", "button");
          td.dataset.r = r;
          td.dataset.c = c;
          td.setAttribute("aria-pressed", r * COLS + c === state.sel ? "true" : "false");
          td.setAttribute("aria-label", "Select C[" + r + "][" + c + "] = " + info.text + " (" + peName(r * COLS + c) + ")");
        }
        tr.appendChild(td);
      }
      tb.appendChild(tr);
    }
    return tb;
  }

  function renderMatrices(i) {
    var p = state.sel, sr = Math.floor(p / COLS), sc = p % COLS;
    var s = pe(i, p);
    var kIn = D.k[p][i];
    var hasIn = kIn !== null && kIn >= 0 && kIn < dims.k;
    var kAdd = s[COMMIT] === 1 && i > 0 ? D.k[p][i - 1] : -1;
    var hasAdd = kAdd !== null && kAdd >= 0 && kAdd < dims.k;
    var axes = dims.m > 3;

    var aTab = buildMatrixTable(dims.m, dims.k, function (r, c) {
      var v = T.a[r][c], cls = v === null ? "unknown" : "";
      if (hasIn && r === sr && c === kIn) cls = "hit-a";
      if (hasAdd && r === sr && c === kAdd) cls += (cls ? " " : "") + "hit-add";
      return { text: fmt(v), cls: cls, title: "A[" + r + "][" + c + "] = " + fmt(v) };
    }, false, axes, "mat-a");

    var bTab = buildMatrixTable(dims.k, dims.n, function (r, c) {
      var v = T.b[r][c], cls = v === null ? "unknown" : "";
      if (hasIn && r === kIn && c === sc) cls = "hit-b";
      if (hasAdd && r === kAdd && c === sc) cls += (cls ? " " : "") + "hit-add";
      return { text: fmt(v), cls: cls, title: "B[" + r + "][" + c + "] = " + fmt(v) };
    }, false, axes, "mat-b");

    var cTab = buildMatrixTable(dims.m, dims.n, function (r, c) {
      var q = r * COLS + c, v = pe(i, q)[ACC], g = T.golden[r][c];
      var cls = v === null ? "unknown" : "";
      if (addedThrough(q, i) === dims.k && v !== null && g !== null) {
        cls = v === g ? "match" : "mismatch";
      }
      if (q === p) cls += (cls ? " " : "") + "sel";
      return {
        text: fmt(v),
        cls: cls,
        title: "C[" + r + "][" + c + "] (" + peName(q) + "): live " + fmt(v) + ", golden " + fmt(g) + " — click to select"
      };
    }, true, axes, "mat-c");

    [["p-a", aTab], ["p-b", bTab], ["p-c", cTab]].forEach(function (entry) {
      var host = $(entry[0]);
      host.textContent = "";
      host.appendChild(entry[1]);
    });

    var totalCells = dims.m * dims.n;
    var liveMatch = D.logicalPes.filter(function (q) {
      var rr = Math.floor(q / COLS), cc = q % COLS;
      return addedThrough(q, i) === dims.k && pe(i, q)[ACC] === T.golden[rr][cc];
    }).length;
    var obsMatch = 0;
    for (var rr = 0; rr < dims.m; rr++) {
      for (var cc = 0; cc < dims.n; cc++) {
        if (T.observed[rr][cc] !== null && T.observed[rr][cc] === T.golden[rr][cc]) obsMatch++;
      }
    }

    var fin = $("p-final");
    if (i === D.hi) {
      var okAll = liveMatch === totalCells;
      fin.className = "final-badge " + (okAll ? "ok" : "bad");
      fin.textContent = okAll
        ? "✓ All " + D.totalMacs + " MACs done (" + liveMatch + "/" + totalCells + " golden)"
        : "✗ " + liveMatch + "/" + totalCells + " match golden";
    } else {
      fin.className = "final-badge";
      fin.textContent = "";
    }

    var wb = $("p-writeback");
    wb.textContent = "";
    var summary = dims.m <= 3
      ? "AXI writeback C" + (D.jobDone >= 0 ? " (edge " + cyc(D.jobDone) + ")" : "") + ": " + JSON.stringify(T.observed)
      : "AXI writeback C" + (D.jobDone >= 0 ? " (edge " + cyc(D.jobDone) + ")" : "") + ": C[0,0]=" + fmt(T.observed[0][0]) +
        " … C[" + (dims.m - 1) + "," + (dims.n - 1) + "]=" + fmt(T.observed[dims.m - 1][dims.n - 1]);
    wb.appendChild(el("span", obsMatch === totalCells ? "ok" : "", summary));
    wb.appendChild(document.createTextNode(" · " + obsMatch + "/" + totalCells + " match P3 golden"));
  }

  /* ---------- Synchronized Dynamic-Window Waveform Strip ---------- */

  function waveLanes(p) {
    return [
      {
        kind: "bit",
        name: "in_valid (av&bv)",
        timing: "@edge",
        timingCls: "at",
        color: "#38bdf8",
        fill: "rgba(56, 189, 248, 0.16)",
        get: function (i) { return pairBit(pe(i, p)); },
        note: function (i, compact) {
          var s = pe(i, p);
          if (pairBit(s) !== 1) return "";
          var k = D.k[p][i];
          if (compact) return k !== null && k >= 0 ? "k" + k : "1";
          return (k !== null && k >= 0 ? "k" + k + ": " : "") + fmt(s[A]) + "," + fmt(s[B]);
        }
      },
      {
        kind: "bit",
        name: "prod_valid",
        timing: "post",
        timingCls: "post",
        color: "#fbbf24",
        fill: "rgba(251, 191, 36, 0.15)",
        get: function (i) { return pe(i, p)[PV]; },
        note: function () { return ""; }
      },
      {
        kind: "bus",
        name: "prod_q [15:0]",
        timing: "post",
        timingCls: "post",
        stroke: "#f59e0b",
        fill: "rgba(251, 191, 36, 0.14)",
        ink: "#fde68a",
        get: function (i) { return pe(i, p)[PROD]; },
        valid: function (i) { return pe(i, p)[PV]; }
      },
      {
        kind: "bit",
        name: "commit (+prev p)",
        timing: "@edge",
        timingCls: "at",
        color: "#34d399",
        fill: "rgba(52, 211, 153, 0.17)",
        get: function (i) { return pe(i, p)[COMMIT]; },
        note: function (i, compact) {
          if (pe(i, p)[COMMIT] !== 1 || i <= 0) return "";
          var pr = pe(i - 1, p)[PROD];
          if (compact) return (pr !== null && pr >= 0 ? "+" : "") + fmt(pr);
          return "+" + sgn(pr);
        }
      },
      {
        kind: "bus",
        name: "acc_o [31:0]",
        timing: "post",
        timingCls: "post",
        stroke: "#38bdf8",
        fill: "rgba(56, 189, 248, 0.13)",
        ink: "#f1f5f9",
        doneStroke: "#34d399",
        doneFill: "rgba(52, 211, 153, 0.15)",
        doneInk: "#a7f3d0",
        get: function (i) { return pe(i, p)[ACC]; },
        valid: function () { return 1; },
        isDone: function (i) {
          var r = Math.floor(p / COLS), c = p % COLS;
          return addedThrough(p, i) === dims.k && pe(i, p)[ACC] === T.golden[r][c];
        }
      }
    ];
  }

  function buildWaveDOM() {
    var labelsHost = $("wave-labels");
    labelsHost.textContent = "";
    var rulerLbl = el("div", "w-lbl ruler");
    rulerLbl.appendChild(el("span", null, "Rising edge"));
    rulerLbl.appendChild(el("span", "w-timing", "↑ pos"));
    labelsHost.appendChild(rulerLbl);

    waveLanes(state.sel).forEach(function (lane) {
      var row = el("div", "w-lbl");
      row.appendChild(el("span", null, lane.name));
      row.appendChild(el("span", "w-timing " + lane.timingCls, lane.timing));
      labelsHost.appendChild(row);
    });

    var hits = $("wave-hits");
    hits.textContent = "";
    var count = D.hi - D.lo + 1;
    hits.style.gridTemplateColumns = "repeat(" + count + ", 1fr)";
    for (var idx = D.lo; idx <= D.hi; idx++) {
      var btn = el("button", "wave-hit");
      btn.type = "button";
      btn.dataset.idx = idx;
      btn.dataset.edge = cyc(idx);
      btn.title = "Inspect rising edge " + cyc(idx);
      btn.setAttribute("aria-label", "Select rising edge " + cyc(idx));
      btn.addEventListener("click", onWaveEdgeClick);
      hits.appendChild(btn);
    }
  }

  function onWaveEdgeClick() {
    stop();
    setIdx(+this.dataset.idx);
  }

  function hatchUnknown(g, x, y, w, h) {
    g.save();
    g.beginPath();
    g.rect(x, y, w, h);
    g.clip();
    g.fillStyle = "rgba(248, 113, 113, 0.16)";
    g.fillRect(x, y, w, h);
    g.strokeStyle = "rgba(248, 113, 113, 0.7)";
    g.lineWidth = 1;
    g.beginPath();
    for (var d = -h; d < w; d += 6) {
      g.moveTo(x + d, y + h);
      g.lineTo(x + d + h, y);
    }
    g.stroke();
    g.restore();
  }

  function drawWave() {
    if (!T) return;
    var p = state.sel, r = Math.floor(p / COLS), c = p % COLS;
    $("wave-pe-badge").textContent = peName(p) + " → C[" + r + "][" + c + "]";

    var hits = $("wave-hits").children;
    for (var b = 0; b < hits.length; b++) {
      var active = +hits[b].dataset.idx === state.idx;
      hits[b].setAttribute("aria-pressed", active ? "true" : "false");
    }

    var lanes = waveLanes(p);
    var count = D.hi - D.lo + 1;
    var minCol = count > 12 ? 46 : 56;
    var scrollHost = $("wave-scroll");
    var availW = Math.floor(scrollHost.clientWidth || 760);
    var w = Math.max(count * minCol, availW);
    state.waveWidth = w;

    var plot = $("wave-plot");
    plot.style.width = w + "px";

    var h = RULER_H + lanes.length * LANE_H;
    var colW = w / count;

    var canvas = $("wave-canvas");
    var dpr = Math.min(window.devicePixelRatio || 1, 3);
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";

    var g = canvas.getContext("2d");
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    g.textBaseline = "middle";

    g.fillStyle = "#10192b";
    g.fillRect(0, 0, w, RULER_H);

    g.strokeStyle = "#192438";
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(0, RULER_H + 0.5);
    g.lineTo(w, RULER_H + 0.5);
    for (var li = 1; li < lanes.length; li++) {
      var ly = RULER_H + li * LANE_H + 0.5;
      g.moveTo(0, ly);
      g.lineTo(w, ly);
    }
    g.stroke();

    var selCol = state.idx - D.lo;
    var selX = selCol * colW;
    g.fillStyle = "rgba(56, 189, 248, 0.09)";
    g.fillRect(selX, 0, colW, h);

    var compactCols = colW < 76;
    g.font = (compactCols ? "600 10px " : "600 11px ") + "ui-monospace, 'Cascadia Mono', Consolas, monospace";
    for (var col = 0; col < count; col++) {
      var idx = D.lo + col;
      var x = col * colW;
      var isSel = idx === state.idx;
      var peCommits = pe(idx, p)[COMMIT] === 1;

      g.strokeStyle = isSel ? "rgba(56, 189, 248, 0.75)" : "#1f2d46";
      g.lineWidth = isSel ? 1.5 : 1;
      g.beginPath();
      g.moveTo(x + 0.5, 0);
      g.lineTo(x + 0.5, h);
      g.stroke();

      if (isSel) {
        g.fillStyle = "rgba(56, 189, 248, 0.22)";
        g.fillRect(x + 2, 3, colW - 4, RULER_H - 6);
      }

      var label = (compactCols ? "↑" : "↑ ") + cyc(idx);
      g.fillStyle = isSel ? "#7dd3fc" : "#9fb0c7";
      g.fillText(label, x + (compactCols ? 4 : 7), RULER_H / 2 + 0.5);

      if (peCommits) {
        if (colW >= 92) {
          var tagTxt = "MAC";
          var tw = g.measureText(tagTxt).width + 8;
          g.fillStyle = "rgba(52, 211, 153, 0.2)";
          g.fillRect(x + colW - tw - 5, 5, tw, RULER_H - 10);
          g.fillStyle = "#6ee7b7";
          g.font = "600 9px ui-monospace, 'Cascadia Mono', Consolas, monospace";
          g.fillText(tagTxt, x + colW - tw - 1, RULER_H / 2 + 0.5);
          g.font = "600 11px ui-monospace, 'Cascadia Mono', Consolas, monospace";
        } else {
          g.fillStyle = "#34d399";
          g.beginPath();
          g.arc(x + colW - 6, RULER_H / 2, 2.6, 0, Math.PI * 2);
          g.fill();
        }
      }
    }

    lanes.forEach(function (lane, ri) {
      var top = RULER_H + ri * LANE_H;
      if (lane.kind === "bit") drawBitLane(g, lane, top, count, colW, compactCols);
      else drawBusLane(g, lane, top, count, colW, compactCols);
    });

    if (pe(state.idx, p)[COMMIT] === 1 && selCol > 0) {
      var xFrom = (selCol - 0.22) * colW;
      var yFrom = RULER_H + 2 * LANE_H + LANE_H - 5;
      var xTo = selX + 2;
      var yTo = RULER_H + 3 * LANE_H + 6;
      g.save();
      g.strokeStyle = "rgba(251, 191, 36, 0.85)";
      g.lineWidth = 1.4;
      g.setLineDash([3, 2]);
      g.beginPath();
      g.moveTo(xFrom, yFrom);
      g.lineTo(xTo, yTo);
      g.stroke();
      g.setLineDash([]);
      g.fillStyle = "#fbbf24";
      g.beginPath();
      g.moveTo(xTo, yTo);
      g.lineTo(xTo - 6, yTo - 2);
      g.lineTo(xTo - 3, yTo - 6);
      g.closePath();
      g.fill();
      g.restore();
    }

    g.strokeStyle = "#38bdf8";
    g.lineWidth = 2;
    g.strokeRect(selX + 1, 1, Math.max(2, colW - 2), h - 2);
  }

  function drawBitLane(g, lane, top, count, colW, compactCols) {
    var hi = top + 5.5, lo = top + LANE_H - 5.5;
    var prev = D.lo > 0 ? lane.get(D.lo - 1) : undefined;

    for (var col = 0; col < count; col++) {
      var idx = D.lo + col;
      var v = lane.get(idx);
      var x = col * colW;
      if (v === null) {
        hatchUnknown(g, x, hi, colW, lo - hi);
        prev = null;
        continue;
      }
      if (v === 1) {
        g.fillStyle = lane.fill;
        g.fillRect(x, hi, colW, lo - hi);
      }

      var y = v === 1 ? hi : lo;
      g.strokeStyle = v === 1 ? lane.color : "#475975";
      g.lineWidth = v === 1 ? 2 : 1.4;
      g.beginPath();
      if (prev !== undefined && prev !== null && prev !== v) {
        g.moveTo(x, prev === 1 ? hi : lo);
        g.lineTo(x, y);
      } else {
        g.moveTo(x, y);
      }
      g.lineTo(x + colW, y);
      g.stroke();

      var note = lane.note(idx, compactCols);
      if (note) {
        g.font = (compactCols ? "600 9.5px " : "600 10.5px ") + "ui-monospace, 'Cascadia Mono', Consolas, monospace";
        var pad = compactCols ? 6 : 10;
        if (g.measureText(note).width + pad <= colW) {
          g.fillStyle = lane.color;
          g.fillText(note, x + (compactCols ? 4 : 8), (hi + lo) / 2 + 1);
        }
      }
      prev = v;
    }
  }

  function drawBusLane(g, lane, top, count, colW, compactCols) {
    var y0 = top + 4.5, y1 = top + LANE_H - 4.5, ym = (y0 + y1) / 2;
    g.font = (compactCols ? "600 10px " : "600 11px ") + "ui-monospace, 'Cascadia Mono', Consolas, monospace";

    var col = 0;
    while (col < count) {
      var idx = D.lo + col;
      var v = lane.get(idx), ok = lane.valid(idx);
      var done = lane.isDone ? lane.isDone(idx) : false;
      var end = col + 1;
      while (end < count) {
        var j = D.lo + end;
        var sameDone = (lane.isDone ? lane.isDone(j) : false) === done;
        if (lane.get(j) === v && lane.valid(j) === ok && sameDone) end++;
        else break;
      }

      var xa = col * colW, xb = end * colW, bw = xb - xa;
      var bev = Math.min(4.5, bw / 4);

      if (v === null || ok === null) {
        hatchUnknown(g, xa, y0, bw, y1 - y0);
      } else {
        g.beginPath();
        g.moveTo(xa, ym);
        g.lineTo(xa + bev, y0);
        g.lineTo(xb - bev, y0);
        g.lineTo(xb, ym);
        g.lineTo(xb - bev, y1);
        g.lineTo(xa + bev, y1);
        g.closePath();

        if (ok === 1) {
          g.fillStyle = done && lane.doneFill ? lane.doneFill : lane.fill;
          g.strokeStyle = done && lane.doneStroke ? lane.doneStroke : lane.stroke;
        } else {
          g.fillStyle = "rgba(30, 41, 59, 0.45)";
          g.strokeStyle = "#33445e";
        }
        g.lineWidth = 1.3;
        g.fill();
        g.stroke();

        var text = ok === 0 ? "·" + String(v) : String(v);
        var tw = g.measureText(text).width;
        if (tw + 6 <= bw) {
          g.fillStyle = ok === 1 ? (done && lane.doneInk ? lane.doneInk : lane.ink) : "#64748b";
          g.fillText(text, xa + (bw - tw) / 2, ym + 0.5);
        }
      }
      col = end;
    }
  }

  /* ---------- Playback & Event Wiring ---------- */

  function stop() {
    state.playing = false;
    if (state.timer) { clearTimeout(state.timer); state.timer = null; }
  }

  function renderComparison() {
    var step = state.position - D.lo + 1;
    var total = dims.m * dims.n * dims.k;
    var done = Math.min(step, total);
    var last = done - 1;
    var i = Math.floor(last / (dims.n * dims.k));
    var j = Math.floor(last / dims.k) % dims.n;
    var k = last % dims.k;
    var previous = 0, partial = 0, correct = 0;
    var scalar = buildMatrixTable(dims.m, dims.n, function (r, c) {
      var terms = Math.max(0, Math.min(dims.k, done - (r * dims.n + c) * dims.k));
      var acc = 0;
      for (var term = 0; term < terms; term++) {
        if (r === i && c === j && term === k) previous = acc;
        acc += T.a[r][term] * T.b[term][c];
      }
      if (r === i && c === j) partial = acc;
      if (terms === dims.k && acc === T.observed[r][c] && acc === T.golden[r][c]) correct++;
      return { text: terms ? String(acc) : "·", cls: r === i && c === j ? "scalar-active" : "" };
    }, false, true);
    var commits = 0, onEdge = 0, finished = 0;
    var array = buildMatrixTable(dims.m, dims.n, function (r, c) {
      var p = r * COLS + c;
      var terms = addedThrough(p, state.idx);
      var sample = pe(state.idx, p);
      var active = sample[COMMIT] === 1;
      commits += terms;
      if (terms === dims.k) finished++;
      if (active) onEdge++;
      return { text: terms ? fmt(sample[ACC]) : "·", cls: (active ? "array-active " : "") + (p === state.sel ? "sel" : "") };
    }, true, true);
    $("scalar-c").replaceChildren(scalar);
    $("array-c").replaceChildren(array);
    $("scalar-count").textContent = done + " / " + total + " MACs · " + Math.floor(done / dims.k) + " outputs complete";
    $("array-count").textContent = commits + " / " + total + " MACs · " + finished + " outputs complete";
    $("scalar-op").textContent = "C[" + i + "," + j + "]  ·  k=" + k + "  ·  " + previous + " + " + sgn(T.a[i][k]) + " × " + sgn(T.b[k][j]) + " = " + partial;
    $("array-op").textContent = state.position > D.hi ? "Array finished at edge " + cyc(D.hi) + ". Final C held." :
      "RTL edge " + cyc(state.idx) + " · " + onEdge + " simultaneous MAC commits";
    $("compare-step").value = step;
    $("compare-result").textContent = done === total ? correct + " / " + (dims.m * dims.n) + " scalar outputs match golden and RTL writeback." :
      "Scalar schedule: " + total + " MAC steps. Array compute window: " + (D.hi - D.lo + 1) + " rising edges from first input to final MAC.";
  }

  function tick(myEpoch) {
    if (!state.playing || myEpoch !== state.epoch || !T) return;
    if (state.position >= lastPosition()) { stop(); render(); return; }
    setIdx(state.position + 1);
    if (state.position >= lastPosition()) { stop(); render(); return; }
    state.timer = setTimeout(function () { tick(myEpoch); }, PRESETS[state.preset].playMs);
  }

  function togglePlay() {
    if (!T) return;
    if (state.playing) { stop(); render(); return; }
    if (state.position >= lastPosition()) setIdx(D.lo);
    state.playing = true;
    var myEpoch = ++state.epoch;
    render();
    ensureWaveCursorVisible();
    state.timer = setTimeout(function () { tick(myEpoch); }, PRESETS[state.preset].playMs);
  }

  function stepBy(delta) {
    if (!T) return;
    stop();
    setIdx(state.position + delta);
  }

  var PICK_HOSTS = ["p-stage", "p-c", "array-c"];

  function render() {
    if (!T) return;
    var act = document.activeElement, keep = null;
    if (act && act.classList && act.classList.contains("pick")) {
      for (var h = 0; h < PICK_HOSTS.length; h++) {
        var host = $(PICK_HOSTS[h]);
        if (host && host.contains(act)) keep = { host: PICK_HOSTS[h], r: act.dataset.r, c: act.dataset.c };
      }
    }

    var i = state.idx;
    renderTransport();
    if (state.comparing) {
      renderComparison();
    } else {
      renderStage(i);
      renderEquation(i);
      renderMatrices(i);
    }
    drawWave();

    if (keep) {
      var restored = $(keep.host).querySelector('.pick[data-r="' + keep.r + '"][data-c="' + keep.c + '"]');
      if (restored) restored.focus({ preventScroll: true });
    }
  }

  function wirePickers() {
    PICK_HOSTS.forEach(function (id) {
      var host = $(id);
      function targetPick(node) {
        var elPick = node && node.closest ? node.closest(".pick") : null;
        return elPick && host.contains(elPick) ? elPick : null;
      }
      host.addEventListener("click", function (e) {
        var item = targetPick(e.target);
        if (!item || !T) return;
        item.focus({ preventScroll: true });
        state.sel = (+item.dataset.r) * COLS + (+item.dataset.c);
        render();
      });
      host.addEventListener("keydown", function (e) {
        var item = targetPick(e.target);
        if (!item || !T || (e.key !== "Enter" && e.key !== " ")) return;
        e.preventDefault();
        e.stopPropagation();
        state.sel = (+item.dataset.r) * COLS + (+item.dataset.c);
        render();
      });
    });
  }

  function wirePresets() {
    var group = $("preset-group");
    group.addEventListener("click", function (e) {
      var btn = e.target && e.target.closest ? e.target.closest(".preset-btn") : null;
      if (!btn) return;
      selectPreset(btn.dataset.preset);
    });
    group.addEventListener("keydown", function (e) {
      var cur = PRESET_ORDER.indexOf(state.preset);
      var next = -1;
      if (e.key === "ArrowRight" || e.key === "ArrowDown") next = (cur + 1) % PRESET_ORDER.length;
      else if (e.key === "ArrowLeft" || e.key === "ArrowUp") next = (cur + PRESET_ORDER.length - 1) % PRESET_ORDER.length;
      if (next < 0) return;
      e.preventDefault();
      e.stopPropagation();
      var key = PRESET_ORDER[next];
      selectPreset(key);
      $("preset-" + key).focus({ preventScroll: true });
    });
  }

  function wireControls() {
    wirePresets();
    $("compare-mode").addEventListener("click", function () {
      if (!T) return;
      stop();
      state.comparing = !state.comparing;
      showComparison();
      setIdx(state.idx);
    });
    $("array-finish").addEventListener("click", function () { stop(); setIdx(D.hi); });
    $("compare-step").addEventListener("input", function () { stop(); setIdx(D.lo + Number(this.value) - 1); });
    $("p-reset").addEventListener("click", function () { if (T) { stop(); setIdx(D.lo); } });
    $("p-back").addEventListener("click", function () { stepBy(-1); });
    $("p-next").addEventListener("click", function () { stepBy(1); });
    $("p-end").addEventListener("click", function () { if (T) { stop(); setIdx(lastPosition()); } });
    $("p-play").addEventListener("click", togglePlay);
    wirePickers();

    document.addEventListener("keydown", function (e) {
      if (!T) return;
      var tag = e.target && e.target.tagName;
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "ArrowLeft") stepBy(-1);
      else if (e.key === "ArrowRight") stepBy(1);
      else if (e.key === "Home") { stop(); setIdx(D.lo); }
      else if (e.key === "End") { stop(); setIdx(lastPosition()); }
      else if (e.key === " " && tag !== "BUTTON") togglePlay();
      else return;
      e.preventDefault();
    });

    if (typeof ResizeObserver === "function") {
      var ro = new ResizeObserver(function () { if (T) drawWave(); });
      ro.observe($("wave-scroll"));
    } else {
      window.addEventListener("resize", function () { if (T) drawWave(); });
    }
  }

  function init() {
    wireControls();
    selectPreset("3x3");
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
