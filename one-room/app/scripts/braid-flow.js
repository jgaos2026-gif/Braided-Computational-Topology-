/* Braid Room flow diagram — JGA ENTERPRISES, BLACK + GOLD.
   Renders the hash chain as an interactive SVG flow from LIVE data only:
   events from GET /api/braid, per-link verdicts from GET /api/braid/verify.
   No sample or hardcoded chain data anywhere in this file.
   Node/link colours come from the real verify result: green is shown only
   for a link the server just re-hashed and confirmed intact; a broken
   hash or prevHash link renders red. Before verification runs, nodes and
   links render amber/gray "Not verified yet". */

(function () {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var NODE_W = 208;
  var NODE_H = 118;
  var GAP_X = 72;
  var PAD_X = 16;
  var PAD_Y = 18;
  var REFRESH_MS = 15000;

  var events = [];
  var verdictById = {};
  var verified = false;
  // Last broken-link count from a real verify. The 15 s refresh and the
  // tab-visible refresh call loadChain(), which re-renders the summary
  // without running a fresh verify — without this the summary printed
  // "undefined broken links" after every refresh (the count was passed
  // only by runVerify). Fixed 2026-11-24.
  var lastBrokenCount = null;
  var selectedId = null;
  var lastSignature = '';
  var refreshTimer = null;

  var flowEl = document.getElementById('braidFlow');
  var flowSvg = document.getElementById('flowSvg');
  var detailEl = document.getElementById('flowDetail');
  var summaryEl = document.getElementById('flowSummary');
  var updatedEl = document.getElementById('flowUpdated');
  var verifyBtn = document.getElementById('verifyBraid');
  var verifyResult = document.getElementById('verifyResult');

  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function svgEl(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs).forEach(function (key) { node.setAttribute(key, attrs[key]); });
    return node;
  }

  function svgText(x, y, text, className) {
    var t = svgEl('text', { x: x, y: y, 'class': className });
    t.textContent = text;
    return t;
  }

  function shortHash(hash) {
    if (!hash) return '—';
    var h = String(hash);
    return h.length > 18 ? h.slice(0, 18) + '…' : h;
  }

  function shortTime(createdAt) {
    if (!createdAt) return '';
    var d = new Date(createdAt);
    if (isNaN(d.getTime())) return String(createdAt);
    return d.toLocaleString(undefined, {
      year: 'numeric', month: 'short', day: 'numeric',
      hour: '2-digit', minute: '2-digit'
    });
  }

  function nodeState(event, index) {
    var verdict = verdictById[event.id];
    if (!verified || !verdict) return 'pending';
    if (!verdict.ok) return 'broken';
    return index === 0 ? 'genesis' : 'ok';
  }

  function nodeStateLabel(state) {
    if (state === 'genesis') return 'GENESIS';
    if (state === 'ok') return 'VERIFIED · INTACT';
    if (state === 'broken') return 'BROKEN';
    return 'NOT VERIFIED YET';
  }

  function linkState(event, index) {
    if (index === 0) return null;
    var verdict = verdictById[event.id];
    if (!verified || !verdict) return 'pending';
    return verdict.linkOk && verdict.hashOk ? 'ok' : 'broken';
  }

  function renderFlow() {
    flowSvg.replaceChildren();
    if (!events.length) {
      flowSvg.setAttribute('viewBox', '0 0 600 120');
      flowSvg.setAttribute('width', '600');
      flowSvg.setAttribute('height', '120');
      var empty = svgText(300, 62, 'No backend ledger data reported yet.', 'bf-node-hash');
      empty.setAttribute('text-anchor', 'middle');
      empty.setAttribute('font-size', '15');
      flowSvg.appendChild(empty);
      return;
    }

    var width = PAD_X * 2 + events.length * NODE_W + (events.length - 1) * GAP_X;
    var height = PAD_Y * 2 + NODE_H;
    flowSvg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
    flowSvg.setAttribute('width', String(width));
    flowSvg.setAttribute('height', String(height));

    // Arrowhead markers, one per link state.
    var defs = svgEl('defs', {});
    [['ok', '#4ade80'], ['broken', '#ff8a8a'], ['pending', '#9a8f6a']].forEach(function (pair) {
      var marker = svgEl('marker', {
        id: 'bf-arrow-' + pair[0], markerWidth: '10', markerHeight: '10',
        refX: '8', refY: '5', orient: 'auto-start-reverse'
      });
      marker.appendChild(svgEl('path', { d: 'M 0 0 L 10 5 L 0 10 z', fill: pair[1] }));
      defs.appendChild(marker);
    });
    flowSvg.appendChild(defs);

    events.forEach(function (event, index) {
      var x = PAD_X + index * (NODE_W + GAP_X);
      var y = PAD_Y;

      // Connector from the previous node into this one.
      if (index > 0) {
        var state = linkState(event, index);
        var line = svgEl('line', {
          x1: x - GAP_X, y1: y + NODE_H / 2,
          x2: x - 6, y2: y + NODE_H / 2,
          'class': 'bf-link bf-link--' + state,
          'marker-end': 'url(#bf-arrow-' + state + ')'
        });
        var title = svgEl('title', {});
        title.textContent = state === 'ok'
          ? 'Link ' + index + ' verified intact: prevHash matches the previous event hash.'
          : state === 'broken'
            ? 'Link ' + index + ' BROKEN: prevHash does not match the previous event hash, or the hash mismatches.'
            : 'Link ' + index + ' not verified yet. Press Verify.';
        line.appendChild(title);
        flowSvg.appendChild(line);
      }

      var nodeStateValue = nodeState(event, index);
      var g = svgEl('g', {
        'class': 'bf-node bf-node--' + nodeStateValue +
          (selectedId === event.id ? ' bf-node--selected' : ''),
        tabindex: '0',
        role: 'button',
        'aria-label': 'Event ' + (index + 1) + ': ' + (event.action || 'EVENT') +
          ' — ' + nodeStateLabel(nodeStateValue) + '. Activate to inspect.'
      });
      g.appendChild(svgEl('rect', {
        x: x, y: y, width: NODE_W, height: NODE_H, rx: 10, 'class': 'bf-node-body'
      }));
      g.appendChild(svgText(x + 14, y + 26, '#' + (index + 1), 'bf-node-index'));
      g.appendChild(svgText(x + 14, y + 50, String(event.action || 'EVENT').slice(0, 20), 'bf-node-action'));
      g.appendChild(svgText(x + 14, y + 72, shortHash(event.hash), 'bf-node-hash'));
      g.appendChild(svgText(x + 14, y + 96, nodeStateLabel(nodeStateValue), 'bf-node-state'));

      var nodeTitle = svgEl('title', {});
      nodeTitle.textContent = (event.action || 'EVENT') + ' · ' + nodeStateLabel(nodeStateValue) +
        ' · ' + shortTime(event.createdAt);
      g.appendChild(nodeTitle);

      g.addEventListener('click', function () { selectEvent(event.id); });
      g.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          selectEvent(event.id);
        }
      });
      flowSvg.appendChild(g);
    });
  }

  function renderDetail() {
    detailEl.replaceChildren();
    var event = null;
    var index = -1;
    events.forEach(function (e, i) {
      if (e.id === selectedId) { event = e; index = i; }
    });
    if (!event) {
      detailEl.appendChild(el('p', 'Select an event in the flow above to inspect its hash, previous hash, timestamp, type and payload.', 'flow-empty'));
      detailEl.className = 'flow-detail';
      return;
    }

    var state = nodeState(event, index);
    var verdict = verdictById[event.id];
    detailEl.className = 'flow-detail flow-detail--' + state;
    detailEl.appendChild(el('h3', '#' + (index + 1) + ' — ' + (event.action || 'EVENT')));
    var stateText = nodeStateLabel(state);
    if (verified && verdict) {
      stateText += ' — hash ' + (verdict.hashOk ? 'OK' : 'MISMATCH') +
        ' · prevHash link ' + (verdict.linkOk ? 'OK' : 'BROKEN');
    }
    detailEl.appendChild(el('p', stateText, 'flow-detail-state'));

    var list = el('dl');
    [
      ['Event ID', event.id || '—'],
      ['Type', event.action || '—'],
      ['Timestamp', event.createdAt || '—'],
      ['Actor', event.actor || '—'],
      ['Details', event.details || '—'],
      ['Hash', event.hash || '—'],
      ['Previous hash', event.prevHash || '—']
    ].forEach(function (row) {
      var div = el('div');
      div.appendChild(el('dt', row[0]));
      var dd = el('dd', row[1]);
      if (row[0] === 'Hash' || row[0] === 'Previous hash') dd.className = 'hash-text';
      div.appendChild(dd);
      list.appendChild(div);
    });
    detailEl.appendChild(list);
  }

  function renderSummary(brokenCount) {
    if (!events.length) {
      summaryEl.textContent = 'No backend ledger data reported yet.';
      return;
    }
    var count = (typeof brokenCount === 'number') ? brokenCount : lastBrokenCount;
    var text = events.length + ' event' + (events.length === 1 ? '' : 's') + ' in the chain';
    if (verified) {
      if (count === 0) {
        text += ' · all links verified intact';
      } else if (typeof count === 'number') {
        text += ' · ' + count + ' broken link' + (count === 1 ? '' : 's');
      }
      // verified but no count remembered yet: no broken-link suffix at
      // all — never the word "undefined".
    } else {
      text += ' · not verified yet in this visit';
    }
    summaryEl.textContent = text;
  }

  function stampUpdated() {
    updatedEl.textContent = 'Last updated ' + new Date().toLocaleTimeString();
  }

  function selectEvent(id) {
    selectedId = id;
    renderFlow();
    renderDetail();
  }

  function signature(list) {
    return list.map(function (e) { return e.id + ':' + (e.hash || ''); }).join('|');
  }

  function loadChain() {
    return fetch('/api/braid')
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (!data.available) {
          events = [];
          verdictById = {};
          verified = false;
          selectedId = null;
          lastSignature = '';
          renderFlow();
          renderDetail();
          summaryEl.textContent = data.message || 'No backend ledger data reported yet.';
          return null;
        }
        var next = data.events || [];
        var changed = signature(next) !== lastSignature;
        events = next;
        lastSignature = signature(next);
        if (!selectedId || !events.some(function (e) { return e.id === selectedId; })) {
          selectedId = events.length ? events[events.length - 1].id : null;
        }
        renderFlow();
        renderDetail();
        renderSummary();
        stampUpdated();
        return changed;
      });
  }

  function runVerify(options) {
    var opts = options || {};
    verifyBtn.disabled = true;
    verifyResult.textContent = 'Verifying…';
    return fetch('/api/braid/verify')
      .then(function (res) { return res.json(); })
      .then(function (data) {
        verdictById = {};
        (data.links || []).forEach(function (link) { verdictById[link.id] = link; });
        verified = true;
        lastBrokenCount = data.brokenCount;
        var intact = data.verdict === 'intact';
        var verdictText = intact ? 'Chain intact' : 'Chain BROKEN';
        verifyResult.textContent = '';
        verifyResult.appendChild(el('span',
          verdictText + ' — ' + data.eventCount + ' event(s), ' +
          data.brokenCount + ' broken link(s).',
          intact ? 'verdict-pass' : 'verdict-fail'));
        renderFlow();
        renderDetail();
        renderSummary(data.brokenCount);
        stampUpdated();
        if (!opts.silent) return loadChain();
        return null;
      })
      .catch(function () {
        verifyResult.textContent = 'Verification could not run on this machine.';
        verified = false;
        renderFlow();
        renderDetail();
        renderSummary();
      })
      .finally(function () {
        verifyBtn.disabled = false;
      });
  }

  function scheduleRefresh() {
    if (refreshTimer) clearInterval(refreshTimer);
    refreshTimer = setInterval(function () {
      loadChain().then(function (changed) {
        // A new event appeared: re-verify so the new node/link is coloured
        // from the real result, not left amber.
        if (changed) return runVerify({ silent: true });
        return null;
      }).catch(function () { /* keep the last good picture; next tick retries */ });
    }, REFRESH_MS);
  }

  verifyBtn.addEventListener('click', function () {
    runVerify().catch(function () {
      verifyResult.textContent = 'Verification could not run on this machine.';
    });
  });

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) {
      loadChain().then(function (changed) {
        if (changed) return runVerify({ silent: true });
        return null;
      }).catch(function () { /* next tick retries */ });
    }
  });

  // First paint: load the live chain, then verify it immediately so the
  // flow is coloured from a real result, not left amber by default.
  loadChain()
    .then(function () { return runVerify({ silent: true }); })
    .catch(function () {
      flowEl.querySelector('.flow-scroll').replaceChildren(
        el('p', 'Ledger could not be loaded from this machine.', 'flow-empty')
      );
      summaryEl.textContent = 'Ledger could not be loaded from this machine.';
    });
  scheduleRefresh();
})();
