# Integration note — surfacing the red-team self-test in the Proof Room

> **AUTOMATED ADVERSARIAL SELF-TEST — never an independent red-team pen
> test. A real independent pen test is still not done.** Anything this
> note adds to the Proof Room must carry that label, verbatim, wherever
> the red-team result is shown.

This note is for the final integrator only. **Do not add these routes or
buttons yet in this task** — `server.js` and `proof.html` belong to other
agents right now. This file is the exact, small addition the integrator
needs later. Nothing here was wired in; `redteam.py` is standalone and
runs from the command line today (`cd app/redteam && python3 redteam.py`).

## What already exists

- `app/redteam/redteam.py` — the suite (Python stdlib only). Copies the
  app to `/tmp`, starts the server on a test port, runs all six attacks,
  stops the server, writes `redteam-report.json` + `redteam-report.md`
  next to itself.
- `app/redteam/redteam-report.json` — machine-readable results from the
  latest run (2026-11-24: overall FAIL, 4 PASS / 2 FAIL / 0 NOT RUN —
  see the report for the three findings).
- `app/redteam/redteam-report.md` — human-readable, same verdicts.

## Server route snippet (add to `server.js`, near the `/api/proof/run` handler)

```js
// Red-team self-test (automated adversarial self-test -- NOT an
// independent pen test). Runs redteam.py against a /tmp copy of the app
// on a test port; never touches this server's own data/ledger.json.
// One run at a time; a second request gets 409, not a queue.
const REDTEAM_SCRIPT = path.join(__dirname, 'redteam', 'redteam.py');
const REDTEAM_REPORT = path.join(__dirname, 'redteam', 'redteam-report.json');
let redteamRunInFlight = false;

if (req.method === 'GET' && url.pathname === '/api/redteam') {
  // Latest report, or available:false if the suite has never run here.
  if (!fs.existsSync(REDTEAM_REPORT)) {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      available: false,
      label: 'AUTOMATED ADVERSARIAL SELF-TEST -- not an independent red-team pen test. A real independent pen test is still not done.',
      message: 'Red-team self-test has not run on this machine yet.',
    }));
    return;
  }
  try {
    const report = JSON.parse(fs.readFileSync(REDTEAM_REPORT, 'utf8'));
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ available: true, ...report }));
  } catch (_error) {
    res.writeHead(500, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ available: false, error: 'Red-team report could not be read' }));
  }
  return;
}

if (req.method === 'POST' && url.pathname === '/api/redteam/run') {
  if (redteamRunInFlight) {
    res.writeHead(409, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ ok: false, error: 'A red-team run is already in progress' }));
    return;
  }
  if (!fs.existsSync(REDTEAM_SCRIPT)) {
    res.writeHead(500, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ ok: false, error: 'redteam.py is not installed' }));
    return;
  }
  redteamRunInFlight = true;
  const command = process.platform === 'win32' ? 'py' : 'python3';
  const args = process.platform === 'win32' ? ['-3', REDTEAM_SCRIPT] : [REDTEAM_SCRIPT];
  // The suite picks its own /tmp copy and test port; --skip-proof-run
  // keeps the run short (the full proof-run fuzz case takes ~10-30 s).
  // Omit the flag to run every attack, including POST /api/proof/run fuzz.
  execFile(command, args, { cwd: path.join(__dirname, 'redteam'), timeout: 300000, maxBuffer: 2 * 1024 * 1024 }, (error, stdout, stderr) => {
    redteamRunInFlight = false;
    const exitCode = error ? (typeof error.code === 'number' ? error.code : 1) : 0;
    let report = null;
    try {
      report = JSON.parse(fs.readFileSync(REDTEAM_REPORT, 'utf8'));
    } catch (_readError) {
      report = null;
    }
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({
      ok: exitCode === 0 && report != null,
      exitCode,
      timedOut: Boolean(error && error.killed),
      error: error && !report ? String(error.message || error) : null,
      stderrTail: stderr ? String(stderr).slice(-2000) : '',
      stdoutTail: stdout ? String(stdout).slice(-2000) : '',
      report,
    }));
  });
  return;
}
```

Notes for the integrator:

- The suite writes its reports into `app/redteam/` (its own directory),
  so `GET /api/redteam` reads the file the suite just wrote — no new
  storage location.
- The suite needs `python3` (or `py -3` on Windows) and `node` on PATH.
  It starts its own test server on port 3441 by default; on the HP, if
  3441 is taken, pass `--port <free-port>` — add that flag to `args`
  above if the HP needs it.
- `POST /api/redteam/run` runs the full suite including the proof-run
  fuzz case (300 MB RAM pressure). That is the honest default. Only add
  `--skip-proof-run` if the HP cannot spare it, and say so in the room.
- Do **not** run the suite against the live server's own directory: the
  suite always copies the app to `/tmp` itself. The route above only
  launches it; it never points the suite at the live data.

## Proof Room button snippet (add to `proof.html`, near the "Run live proof test now" button)

```html
<!-- Red-team self-test: AUTOMATED ADVERSARIAL SELF-TEST, never an
     independent red-team pen test. A real independent pen test is
     still not done. -->
<section class="card" id="redteam-card">
  <h2>Red-team self-test</h2>
  <p class="muted">Automated adversarial self-test — attacks the running
  system from a /tmp copy (ledger tamper, hostile AVA questions, API
  fuzzing, Castle quarantine, exposed files, unknown routes). This is a
  self-test, <strong>not</strong> an independent pen test.</p>
  <p id="redteam-summary" class="muted">Not run on this machine yet.</p>
  <button id="redteam-run" type="button">Run red-team self-test</button>
  <div id="redteam-results"></div>
</section>
<script>
(function () {
  var btn = document.getElementById('redteam-run');
  var summary = document.getElementById('redteam-summary');
  var results = document.getElementById('redteam-results');
  function render(report) {
    if (!report || !report.available) {
      summary.textContent = 'Not run on this machine yet.';
      results.innerHTML = '';
      return;
    }
    var s = report.summary || {};
    summary.textContent = 'Verdict: ' + report.overall + ' — ' +
      (s.PASS || 0) + ' PASS, ' + (s.FAIL || 0) + ' FAIL, ' +
      (s['NOT RUN'] || 0) + ' NOT RUN. ' + (report.label || '');
    results.innerHTML = (report.attacks || []).map(function (a) {
      var items = (a.subchecks || []).map(function (c) {
        return '<li>[' + c.verdict + '] ' + c.name + ': ' + c.detail + '</li>';
      }).join('');
      return '<h3>' + a.id + ' — ' + a.verdict + '</h3><ul>' + items + '</ul>';
    }).join('');
  }
  fetch('/api/redteam').then(function (r) { return r.json(); })
    .then(render).catch(function () {});
  btn.addEventListener('click', function () {
    btn.disabled = true;
    summary.textContent = 'Running… (up to a few minutes; the proof-run fuzz case applies 300 MB of RAM pressure.)';
    fetch('/api/redteam/run', { method: 'POST' })
      .then(function (r) { return r.json(); })
      .then(function (body) { render(body.report); btn.disabled = false; })
      .catch(function () {
        summary.textContent = 'Red-team run failed to return a result.';
        btn.disabled = false;
      });
  });
})();
</script>
```

Notes for the integrator:

- The button text and the card copy must keep the self-test label. Do
  not relabel the result as a "pen test" anywhere in the room.
- The snippet renders `detail` strings from the suite's own JSON with
  `innerHTML`. Those strings are suite-generated (attack names and
  short evidence notes), not user input — but if the suite ever echoes
  untrusted input into a detail string, switch the rendering to
  `textContent`. The stored-script finding in the latest report is
  exactly why this matters: the ledger stores markup verbatim today.
- `GET /api/redteam` on first load shows the shipped report (the
  2026-11-24 build-VM run) until the HP runs the suite itself. Label
  which machine a report came from: the JSON carries `host`, `started`,
  and `app_dir` — show them in the room next to the verdict.
