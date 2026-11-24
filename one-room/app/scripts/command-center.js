/* Command Center — JGA ENTERPRISES, BLACK + GOLD.
   Live data only. Every value on the page comes from a real API call:
     /api/health, /api/braid, /api/braid/verify, /api/spine/verify,
     /api/immune/status, /api/ava/status, /api/bct-state, /api/proof/prior
   No sample data, no hardcoded chain, no localStorage. A value the
   server does not report is shown as "not available", never invented.
   Braid colours follow the Braid Room rule (scripts/braid-flow.js):
   gold genesis, green only for a link the server just re-hashed and
   confirmed intact, red broken/tampered, amber/gray not verified yet.
   The ring shows one node per real ledger event, in chain order. The
   faint sine strands behind the ring are decoration only — they make
   no claim about strand counts. The old "66 strand" figure is NOT
   used: it was an unverified claim from another AI's writeup. */

(function () {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var REFRESH_MS = 15000;
  var MAX_NODES = 60;      // ring cap: latest 60 events when the chain is longer
  var FEED_COUNT = 12;     // live-feed rows
  var VIEW_W = 760;
  var VIEW_H = 460;
  var CX = 380;
  var CY = 230;
  var RX = 300;
  var RY = 165;
  var NOT_AVAILABLE = 'not available';

  var events = [];
  var verdictById = {};
  var verified = false;
  var lastBrokenCount = null;
  var selectedId = null;
  var lastSignature = '';
  var refreshTimer = null;

  var svgEl = document.getElementById('ccBraidSvg');
  var braidSubEl = document.getElementById('ccBraidSub');
  var detailEl = document.getElementById('ccEventDetail');
  var feedEl = document.getElementById('ccFeed');
  var updatedEl = document.getElementById('ccUpdated');
  var feedbackEl = document.getElementById('ccActionFeedback');
  var verifyBtn = document.getElementById('ccVerifyNow');
  var refreshBtn = document.getElementById('ccRefreshNow');

  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text != null) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function svgNode(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs).forEach(function (key) { node.setAttribute(key, attrs[key]); });
    return node;
  }

  function svgText(x, y, text, className) {
    var t = svgNode('text', { x: x, y: y, 'class': className });
    t.textContent = text;
    return t;
  }

  function fetchJson(path) {
    return fetch(path, { cache: 'no-store' }).then(function (res) {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.json();
    });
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
    return d.toLocaleTimeString();
  }

  function longTime(createdAt) {
    if (!createdAt) return '—';
    var d = new Date(createdAt);
    if (isNaN(d.getTime())) return String(createdAt);
    return d.toLocaleString();
  }

  function formatUptime(seconds) {
    var s = Number(seconds);
    if (!isFinite(s) || s < 0) return NOT_AVAILABLE;
    if (s < 60) return Math.floor(s) + ' s';
    if (s < 3600) return Math.floor(s / 60) + ' min ' + Math.floor(s % 60) + ' s';
    return Math.floor(s / 3600) + ' h ' + Math.floor((s % 3600) / 60) + ' min';
  }

  function setMeasure(id, text, tone) {
    var node = document.getElementById(id);
    if (!node) return;
    node.textContent = text;
    node.className = tone ? 'cc-' + tone : '';
  }

  /* ---- Braid ring: one node per real event, in chain order ---- */

  function nodeState(event, fullIndex) {
    var verdict = verdictById[event.id];
    if (!verified || !verdict) return 'pending';
    if (!verdict.ok) return 'broken';
    return fullIndex === 0 ? 'genesis' : 'ok';
  }

  function nodeStateLabel(state) {
    if (state === 'genesis') return 'GENESIS';
    if (state === 'ok') return 'VERIFIED · INTACT';
    if (state === 'broken') return 'BROKEN';
    return 'NOT VERIFIED YET';
  }

  function linkState(event) {
    var verdict = verdictById[event.id];
    if (!verified || !verdict) return 'pending';
    return verdict.linkOk && verdict.hashOk ? 'ok' : 'broken';
  }

  // The events actually drawn (latest MAX_NODES when the chain is longer)
  // and each one's index in the full chain, so genesis is only ever the
  // true first event.
  function displayedEvents() {
    var shown = events.length > MAX_NODES ? events.slice(events.length - MAX_NODES) : events;
    var offset = events.length - shown.length;
    return shown.map(function (event, i) {
      return { event: event, fullIndex: offset + i, displayIndex: i };
    });
  }

  function renderRing() {
    svgEl.replaceChildren();
    svgEl.setAttribute('viewBox', '0 0 ' + VIEW_W + ' ' + VIEW_H);
    svgEl.setAttribute('width', String(VIEW_W));
    svgEl.setAttribute('height', String(VIEW_H));

    if (!events.length) {
      var empty = svgText(CX, CY, 'No backend ledger data reported yet.', 'cc-node-label');
      empty.setAttribute('text-anchor', 'middle');
      empty.setAttribute('font-size', '15');
      svgEl.appendChild(empty);
      return;
    }

    // Decorative braid motif: faint gold sine strands behind the ring.
    // Pure decoration — no data claim, never labelled with a count.
    var motif = svgNode('g', { 'class': 'cc-motif', 'aria-hidden': 'true' });
    [0, 1, 2].forEach(function (k) {
      var d = '';
      for (var y = 60; y <= 400; y += 10) {
        var x = CX + Math.sin((y / 340) * Math.PI * 2 + k * 2.1) * (150 + k * 55);
        d += (y === 60 ? 'M' : 'L') + x.toFixed(1) + ' ' + y + ' ';
      }
      motif.appendChild(svgNode('path', { d: d }));
    });
    svgEl.appendChild(motif);

    var shown = displayedEvents();
    var n = shown.length;

    // Ring links between consecutively displayed events (they are
    // consecutive in the chain, so each line is a real prevHash link).
    shown.forEach(function (item, i) {
      if (i === 0) return;
      var a = (i - 1) / n * Math.PI * 2 - Math.PI / 2;
      var b = i / n * Math.PI * 2 - Math.PI / 2;
      var line = svgNode('line', {
        x1: (CX + RX * Math.cos(a)).toFixed(1),
        y1: (CY + RY * Math.sin(a)).toFixed(1),
        x2: (CX + RX * Math.cos(b)).toFixed(1),
        y2: (CY + RY * Math.sin(b)).toFixed(1),
        'class': 'cc-ring-link cc-ring-link--' + linkState(item.event)
      });
      var title = svgNode('title', {});
      var ls = linkState(item.event);
      title.textContent = ls === 'ok'
        ? 'Link into event ' + (item.fullIndex + 1) + ' verified intact.'
        : ls === 'broken'
          ? 'Link into event ' + (item.fullIndex + 1) + ' BROKEN.'
          : 'Link into event ' + (item.fullIndex + 1) + ' not verified yet.';
      line.appendChild(title);
      svgEl.appendChild(line);
    });

    // Center: JGA core spine (branding, not a data claim).
    svgEl.appendChild(svgText(CX, CY - 4, 'JGA', 'cc-core-title'));
    svgEl.appendChild(svgText(CX, CY + 22, 'CORE SPINE', 'cc-core-sub'));

    shown.forEach(function (item, i) {
      var angle = i / n * Math.PI * 2 - Math.PI / 2;
      var x = CX + RX * Math.cos(angle);
      var y = CY + RY * Math.sin(angle);
      var state = nodeState(item.event, item.fullIndex);
      var g = svgNode('g', {
        'class': 'cc-node cc-node--' + state +
          (selectedId === item.event.id ? ' cc-node--selected' : ''),
        tabindex: '0',
        role: 'button',
        'aria-label': 'Event ' + (item.fullIndex + 1) + ': ' + (item.event.action || 'EVENT') +
          ' — ' + nodeStateLabel(state) + '. Activate to inspect.'
      });
      g.appendChild(svgNode('circle', {
        cx: x.toFixed(1), cy: y.toFixed(1), r: n > 30 ? 8 : 11, 'class': 'cc-node-dot'
      }));
      var label = svgText(x, y + 24, '#' + (item.fullIndex + 1), 'cc-node-label');
      label.setAttribute('text-anchor', 'middle');
      g.appendChild(label);
      var nodeTitle = svgNode('title', {});
      nodeTitle.textContent = (item.event.action || 'EVENT') + ' · ' + nodeStateLabel(state) +
        ' · ' + longTime(item.event.createdAt);
      g.appendChild(nodeTitle);
      g.addEventListener('click', function () { selectEvent(item.event.id); });
      g.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          selectEvent(item.event.id);
        }
      });
      svgEl.appendChild(g);
    });
  }

  function renderBraidSub(brokenCount) {
    if (!events.length) {
      braidSubEl.textContent = 'No backend ledger data reported yet.';
      return;
    }
    var text = events.length + ' event' + (events.length === 1 ? '' : 's') + ' in the live ledger';
    if (events.length > MAX_NODES) {
      text += ' · ring shows the latest ' + MAX_NODES;
    }
    if (verified) {
      var count = (typeof brokenCount === 'number') ? brokenCount : lastBrokenCount;
      if (count === 0) {
        text += ' · all links verified intact';
      } else if (typeof count === 'number') {
        text += ' · ' + count + ' broken link' + (count === 1 ? '' : 's');
      }
    } else {
      text += ' · not verified yet in this visit';
    }
    braidSubEl.textContent = text;
  }

  function renderDetail() {
    detailEl.replaceChildren();
    var found = null;
    var fullIndex = -1;
    events.forEach(function (e, i) {
      if (e.id === selectedId) { found = e; fullIndex = i; }
    });
    if (!found) {
      detailEl.appendChild(el('p', 'Select a node in the ring above to inspect its hash, previous hash, timestamp, type and payload.', 'cc-empty'));
      detailEl.className = 'cc-detail';
      return;
    }
    var state = nodeState(found, fullIndex);
    var verdict = verdictById[found.id];
    detailEl.className = 'cc-detail cc-detail--' + state;
    detailEl.appendChild(el('h3', '#' + (fullIndex + 1) + ' — ' + (found.action || 'EVENT')));
    var stateText = nodeStateLabel(state);
    if (verified && verdict) {
      stateText += ' — hash ' + (verdict.hashOk ? 'OK' : 'MISMATCH') +
        ' · prevHash link ' + (verdict.linkOk ? 'OK' : 'BROKEN');
      if (verdict.legacy) stateText += ' · legacy hash form';
    }
    detailEl.appendChild(el('p', stateText, 'cc-detail-state'));
    var list = el('dl');
    [
      ['Event ID', found.id || '—'],
      ['Type', found.action || '—'],
      ['Timestamp', found.createdAt || '—'],
      ['Actor', found.actor || '—'],
      ['Details', found.details || '—'],
      ['Hash', found.hash || '—'],
      ['Previous hash', found.prevHash || '—']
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

  function selectEvent(id) {
    selectedId = id;
    renderRing();
    renderDetail();
  }

  /* ---- Live feed: recent real ledger events, newest first ---- */

  function renderFeed() {
    feedEl.replaceChildren();
    if (!events.length) {
      feedEl.appendChild(el('li', 'No ledger events reported yet.', 'cc-empty'));
      return;
    }
    events.slice().reverse().slice(0, FEED_COUNT).forEach(function (event) {
      var li = el('li');
      var time = el('span', '[' + shortTime(event.createdAt) + '] ', 'cc-feed-time');
      var action = document.createTextNode((event.action || 'EVENT') + ' ');
      var hash = el('span', shortHash(event.hash), 'cc-feed-hash');
      li.appendChild(time);
      li.appendChild(action);
      li.appendChild(hash);
      feedEl.appendChild(li);
    });
  }

  /* ---- Live system measures: real values only ---- */

  function renderMeasures(results) {
    // /api/health
    var health = results.health;
    if (health) {
      setMeasure('mService', health.ok ? 'Online' : NOT_AVAILABLE, health.ok ? 'good' : 'bad');
      setMeasure('mUptime', health.uptime != null ? formatUptime(health.uptime) : NOT_AVAILABLE);
      var backend = health.backend;
      setMeasure('mBackend', backend
        ? (backend.serving || NOT_AVAILABLE) + ' · ' + (backend.provider || NOT_AVAILABLE)
        : NOT_AVAILABLE);
      var spine = health.spine;
      if (spine) {
        var spineText = (spine.verdict || NOT_AVAILABLE) +
          ' · ' + (spine.eventCount != null ? spine.eventCount + ' events' : 'event count ' + NOT_AVAILABLE) +
          ' · ' + (spine.brokenCount != null ? spine.brokenCount + ' broken' : 'broken count ' + NOT_AVAILABLE);
        setMeasure('mSpine', spineText, spine.verdict === 'intact' ? 'good' : (spine.verdict === 'no-ledger' ? 'warn' : 'bad'));
      } else {
        setMeasure('mSpine', NOT_AVAILABLE);
      }
    } else {
      setMeasure('mService', NOT_AVAILABLE, 'bad');
      setMeasure('mUptime', NOT_AVAILABLE);
      setMeasure('mBackend', NOT_AVAILABLE);
      setMeasure('mSpine', NOT_AVAILABLE);
    }

    // /api/braid/verify
    var braidVerify = results.braidVerify;
    if (braidVerify) {
      var bv = (braidVerify.verdict || NOT_AVAILABLE) +
        ' · ' + (braidVerify.eventCount != null ? braidVerify.eventCount + ' events' : 'event count ' + NOT_AVAILABLE) +
        ' · ' + (braidVerify.brokenCount != null ? braidVerify.brokenCount + ' broken' : 'broken count ' + NOT_AVAILABLE);
      if (braidVerify.legacyCount) bv += ' · ' + braidVerify.legacyCount + ' legacy';
      setMeasure('mBraidVerify', bv, braidVerify.verdict === 'intact' ? 'good' : 'bad');
    } else {
      setMeasure('mBraidVerify', NOT_AVAILABLE);
    }

    // /api/spine/verify
    var spineVerify = results.spineVerify;
    if (spineVerify) {
      var sv = (spineVerify.verdict || NOT_AVAILABLE) +
        ' · ' + (spineVerify.eventCount != null ? spineVerify.eventCount + ' events' : 'event count ' + NOT_AVAILABLE) +
        ' · ' + (spineVerify.brokenCount != null ? spineVerify.brokenCount + ' broken' : 'broken count ' + NOT_AVAILABLE);
      if (spineVerify.legacyCount) sv += ' · ' + spineVerify.legacyCount + ' legacy';
      setMeasure('mSpineVerify', sv, spineVerify.verdict === 'intact' ? 'good' : 'bad');
    } else {
      setMeasure('mSpineVerify', NOT_AVAILABLE);
    }

    // /api/immune/status — the only source for quarantine state.
    var immune = results.immune;
    if (immune) {
      var detection = immune.detection;
      if (detection) {
        var immuneText = (detection.state || NOT_AVAILABLE) +
          ' · ' + (detection.eventCount != null ? detection.eventCount + ' events' : 'event count ' + NOT_AVAILABLE);
        if (detection.brokenCount != null) immuneText += ' · ' + detection.brokenCount + ' broken';
        setMeasure('mImmune', immuneText,
          detection.state === 'healthy' ? 'good' : (detection.state === 'no-ledger' ? 'warn' : 'bad'));
      } else {
        setMeasure('mImmune', NOT_AVAILABLE);
      }
      if (immune.quarantined) {
        setMeasure('mQuarantine', 'ACTIVE' + (immune.quarantineReason ? ' — ' + immune.quarantineReason : ''), 'bad');
      } else if (detection && detection.state === 'healthy') {
        setMeasure('mQuarantine', 'No quarantine active', 'good');
      } else if (detection && detection.state === 'no-ledger') {
        setMeasure('mQuarantine', 'No quarantine active — no ledger', 'warn');
      } else {
        setMeasure('mQuarantine', NOT_AVAILABLE);
      }
    } else {
      setMeasure('mImmune', NOT_AVAILABLE);
      setMeasure('mQuarantine', NOT_AVAILABLE);
    }

    // /api/ava/status
    var ava = results.ava;
    if (ava) {
      setMeasure('mAva', ava.available
        ? 'Available · mode: ' + (ava.mode || NOT_AVAILABLE) + (ava.identityKeyLoaded ? ' · identity key loaded' : ' · identity key not loaded')
        : 'Not available', ava.available ? 'good' : 'warn');
    } else {
      setMeasure('mAva', NOT_AVAILABLE);
    }

    // /api/bct-state
    var bct = results.bct;
    if (bct) {
      if (bct.available === false) {
        setMeasure('mBct', 'NOT AVAILABLE ON THIS MACHINE', 'warn');
      } else {
        setMeasure('mBct', (bct.platform || NOT_AVAILABLE) +
          ' · ' + (bct.event_count != null ? bct.event_count + ' events' : 'event count ' + NOT_AVAILABLE) +
          ' · proof ' + (bct.proof && bct.proof.valid ? 'VALID' : 'NOT VERIFIED'),
          bct.proof && bct.proof.valid ? 'good' : 'warn');
      }
    } else {
      setMeasure('mBct', NOT_AVAILABLE);
    }

    // /api/proof/prior — the shipped prior result, never an HP run.
    var prior = results.prior;
    if (prior) {
      if (prior.available) {
        setMeasure('mProofPrior', (prior.overall || NOT_AVAILABLE) +
          ' · ' + (prior.passed != null && prior.total != null ? prior.passed + '/' + prior.total : 'score ' + NOT_AVAILABLE) +
          ' · prior run on ' + (prior.host || NOT_AVAILABLE) + ' — not this machine',
          prior.overall === 'PASS' ? 'good' : 'warn');
      } else {
        setMeasure('mProofPrior', prior.message || NOT_AVAILABLE, 'warn');
      }
    } else {
      setMeasure('mProofPrior', NOT_AVAILABLE);
    }
  }

  /* ---- Loading: chain first, then verify, then measures ---- */

  function signature(list) {
    return list.map(function (e) { return e.id + ':' + (e.hash || ''); }).join('|');
  }

  function loadChain() {
    return fetchJson('/api/braid').then(function (data) {
      if (!data.available) {
        events = [];
        verdictById = {};
        verified = false;
        selectedId = null;
        lastSignature = '';
        renderRing();
        renderDetail();
        renderFeed();
        braidSubEl.textContent = data.message || 'No backend ledger data reported yet.';
        return null;
      }
      var next = data.events || [];
      var changed = signature(next) !== lastSignature;
      events = next;
      lastSignature = signature(next);
      if (!selectedId || !events.some(function (e) { return e.id === selectedId; })) {
        selectedId = events.length ? events[events.length - 1].id : null;
      }
      renderRing();
      renderDetail();
      renderFeed();
      renderBraidSub();
      return changed;
    });
  }

  function runVerify(options) {
    var opts = options || {};
    verifyBtn.disabled = true;
    if (!opts.silent) feedbackEl.textContent = 'Verifying braid…';
    return fetchJson('/api/braid/verify').then(function (data) {
      verdictById = {};
      (data.links || []).forEach(function (link) { verdictById[link.id] = link; });
      verified = true;
      lastBrokenCount = data.brokenCount;
      var intact = data.verdict === 'intact';
      feedbackEl.textContent = intact
        ? 'Braid verified: chain intact — ' + data.eventCount + ' event(s), ' + data.brokenCount + ' broken link(s).'
        : 'Braid verification: chain BROKEN — ' + data.eventCount + ' event(s), ' + data.brokenCount + ' broken link(s).';
      renderRing();
      renderDetail();
      renderBraidSub(data.brokenCount);
      if (!opts.silent) return loadChain();
      return null;
    }).catch(function () {
      feedbackEl.textContent = 'Verification could not run on this machine.';
      verified = false;
      renderRing();
      renderDetail();
      renderBraidSub();
    }).finally(function () {
      verifyBtn.disabled = false;
    });
  }

  function loadMeasures() {
    return Promise.all([
      fetchJson('/api/health').catch(function () { return null; }),
      fetchJson('/api/braid/verify').catch(function () { return null; }),
      fetchJson('/api/spine/verify').catch(function () { return null; }),
      fetchJson('/api/immune/status').catch(function () { return null; }),
      fetchJson('/api/ava/status').catch(function () { return null; }),
      fetchJson('/api/bct-state').catch(function () { return null; }),
      fetchJson('/api/proof/prior').catch(function () { return null; })
    ]).then(function (parts) {
      renderMeasures({
        health: parts[0],
        braidVerify: parts[1],
        spineVerify: parts[2],
        immune: parts[3],
        ava: parts[4],
        bct: parts[5],
        prior: parts[6]
      });
    });
  }

  function stampUpdated() {
    updatedEl.textContent = 'Last updated ' + new Date().toLocaleTimeString();
  }

  function refreshAll() {
    return Promise.all([
      loadChain().then(function (changed) {
        // A new event appeared: re-verify so the new node/link is
        // coloured from the real result, not left amber.
        if (changed) return runVerify({ silent: true });
        return null;
      }),
      loadMeasures()
    ]).then(function () {
      stampUpdated();
    }).catch(function () {
      // Keep the last good picture; the next tick retries.
      stampUpdated();
    });
  }

  function scheduleRefresh() {
    if (refreshTimer) clearInterval(refreshTimer);
    refreshTimer = setInterval(function () { refreshAll(); }, REFRESH_MS);
  }

  verifyBtn.addEventListener('click', function () {
    runVerify().then(function () { stampUpdated(); });
  });

  refreshBtn.addEventListener('click', function () {
    refreshBtn.disabled = true;
    feedbackEl.textContent = 'Refreshing…';
    refreshAll().then(function () {
      feedbackEl.textContent = 'Refreshed from the live endpoints.';
    }).finally(function () {
      refreshBtn.disabled = false;
    });
  });

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) refreshAll();
  });

  // First paint: load the live chain, verify it immediately so the ring
  // is coloured from a real result, then load the measures.
  loadChain()
    .then(function () { return runVerify({ silent: true }); })
    .then(function () { return loadMeasures(); })
    .then(function () { stampUpdated(); })
    .catch(function () {
      braidSubEl.textContent = 'Ledger could not be loaded from this machine.';
      feedbackEl.textContent = 'Ledger could not be loaded from this machine.';
    });
  scheduleRefresh();
})();
