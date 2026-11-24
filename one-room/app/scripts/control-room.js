(function () {
  "use strict";

  const ledgerKey = "jgaos2026gif.oneRoom.proofLedger.v1";
  const avaConversationKey = "jgaos2026gif.avaConversation.v1";
  const roomVersion = "JGAOS2026-GIF-ONE-ROOM-V1";

  const actionLabels = {
    OBSERVATION_PULSE: "Observation pulse",
    X3_CERTIFY_DATA: "Verify Validate Certify X3",
    OASIS_FINISH_PACKET: "OASIS finish packet",
    BRICK_ONE_CLIP: "Brick One clip",
    BRICK_TWO_DATA_INTEGRITY: "Brick 2 data integrity",
    OASIS_UNITY_SYNC: "OASIS unity sync",
    OASIS_ROOM_SYNC: "OASIS room sync",
    OASIS_PRIME_SYNC: "OASIS Prime sync",
    AVA_BRICKOS_SYNC: "Open AVA communication",
    PHENOX_TRIO_SYNC: "Phenox Trio sync",
    STITCHBRIDGE_SYNC: "StitchBridge sync",
    PROOF_RECORD: "Proof record",
    T800_COMMAND_SYNC: "T800 command sync",
    PHOENIX_PATROL: "Phoenix patrol",
    HUNTER_CHECKER_SWEEP: "Hunter / Checker sweep",
    PHOENIX_MASTER_REPORT: "Phoenix Master report",
    STITCH_BRICK_FAMILY_SYNC: "Stitch Brick family sync",
    UAP_REVERSE_ENGINEERING_SYNC: "UAP reverse-engineering sync",
    IRONLINK3_HARDENING_SCAN: "IRONLINK3 hardening scan",
    IRONLINK3_WATCH_ROOM_SYNC: "IRONLINK3 Watch Room sync",
    SOVEREIGN_PAIRING_SYNC: "Sovereign pair sync",
    IRONLINK3_MEMORY_BRAID_RECORD: "IRONLINK3 memory braid",
    STITCH_BRICK_MEMORY_BRAID_RECORD: "Stitch Brick memory braid",
    OWNER_DECISION: "Owner decision",
    QUARANTINE_NOTE: "Quarantine note",
    PHOENIX_TRIAD_RESET: "Phoenix Triad reset",
    GENESIS: "Genesis",
  };

  const nodeTopology = [
    {
      id: "OASIS",
      name: "OASIS",
      role: "Main one-room OASIS surface for owner-gated proof controls, local runtime visibility, and evidence routing.",
      state: "LOCAL_UNITY_NODE",
      command: true,
    },
    {
      id: "OASIS_PRIME",
      name: "OASIS Prime",
      role: "Prime controller for owner gate, room-to-room coordination, and X3 data admission before trust.",
      state: "PRIME_CONTROL_VISIBILITY",
      command: true,
    },
    {
      id: "AVA_BRICKOS",
      name: "AVA BrickOS",
      role: "Open local owner communication surface for AVA conversation, notes, verify, quarantine, and proof capture.",
      state: "OWNER_AVA_COMMUNICATION_OPEN_LOCAL",
      command: true,
    },
    {
      id: "PHENOX_TRIO",
      name: "Phenox Trio",
      role: "Truth, Warrior, and Phoenix recovery trio for local-state verification, containment, restoration, and proof.",
      state: "OWNER_GATED_RECOVERY_TRIO",
      command: true,
    },
    {
      id: "STITCHBRIDGE",
      name: "StitchBridge",
      role: "Local bridge joining OASIS, OASIS Prime, AVA, IRONLINK3, Stitch Brick, Watch Room, hardening, UAP, and sovereign memory.",
      state: "LOCAL_BRIDGE_WIRED",
      command: true,
    },
    {
      id: "PHOENIX_MASTER",
      name: "Phoenix / Phenox Master Node",
      role: "Master reporting node for Stitch Brick family, Qubix pairs, Phoenix Patrol, and Phoenix Triad emergency flow.",
      state: "MASTER_REPORTING",
      command: true,
    },
    {
      id: "STITCH_BRICK_FAMILY",
      name: "Stitch Brick Family",
      role: "Family topology for local recovery, proof routing, and owner-gated node restoration.",
      state: "LOCAL_TOPOLOGY_DECLARED",
      command: true,
    },
    {
      id: "STITCH_BRICK",
      name: "Stitch Brick",
      role: "Connects family nodes to the proof spine while keeping source-pending nodes quarantined from authority claims.",
      state: "LOCAL_MODEL",
    },
    {
      id: "SBT800",
      name: "SBT800 / T800 Command",
      role: "Top command node for the outside-OASIS protection braid.",
      state: "LEADS_CHAIN",
      command: true,
    },
    {
      id: "SB688",
      name: "SB688 Immune Spine",
      role: "Sovereign cryptographic immune doctrine: verify before trust.",
      state: "SOURCE_BACKED",
    },
    {
      id: "SB689",
      name: "SB689 Owner Sovereignty",
      role: "Owner gate, quarantine, and no unverified state becomes trusted state.",
      state: "SOURCE_BACKED",
    },
    {
      id: "SB699",
      name: "SB699 Lineage Bridge",
      role: "Owner-named lineage node retained as source-pending until verified files are loaded.",
      state: "SOURCE_PENDING",
    },
    {
      id: "SB712",
      name: "SB712 Runtime Spine",
      role: "Ledger, health, checkpoints, rollback, recovery, and low-resource compatibility.",
      state: "SOURCE_BACKED",
    },
    {
      id: "SB-T-800",
      name: "SB-T-800 NodeGuard",
      role: "Defensive node commander for patrol, isolation, and proof capture.",
      state: "LOCAL_STATUS_VERIFIED",
      command: true,
    },
    {
      id: "IRONCLAW3",
      name: "IRONCLAW3 Watchdog",
      role: "Public label for the IRONLINK3 compatibility core and one-room proof path.",
      state: "LOCAL_STATUS_VERIFIED",
    },
    {
      id: "UAP_REVERSE_ENGINEERING",
      name: "UAP Reverse-Engineering Adapter",
      role: "Admits the reviewed source zip as local-only reference material: HMAC envelopes, SBT800 validation, Stitch Brick checkpoints, quarantine, and proof mirror.",
      state: "LOCAL_ONLY_ADAPTER",
    },
    {
      id: "IRONLINK3_HARDENING",
      name: "IRONLINK3 Hardening Subsystem",
      role: "Report-only hardening: critical-file hashes, mirror checks, chain validation, and owner-review item capture.",
      state: "REPORT_ONLY_HARDENING",
    },
    {
      id: "IRONLINK3_WATCH_ROOM",
      name: "IRONLINK3 Watch Room",
      role: "Own room for local watch records, explanations, and knowledge-map summaries across configured IRONLINK3/JGA targets.",
      state: "LOCAL_OBSERVATION_ROOM",
    },
    {
      id: "SOVEREIGN_PAIRING",
      name: "IRONLINK3 / Stitch Brick Sovereign Pair",
      role: "Hand-in-hand local systems bound by one constitution, one proof room, one control room, no-trust X3 admission, and owner-gated authority.",
      state: "SOVEREIGN_PAIR",
      command: true,
    },
    {
      id: "IRONLINK3_MEMORY_BRAID",
      name: "IRONLINK3 Memory Braid",
      role: "IRONLINK3-owned local memory ledger for evidence, timeline, authority, confidence, contradiction, recovery, and project relationship strands.",
      state: "SOVEREIGN_MEMORY",
    },
    {
      id: "STITCH_BRICK_MEMORY_BRAID",
      name: "Stitch Brick Memory Braid",
      role: "Stitch-owned local memory ledger for integrity, quarantine, checkpoint, recovery, evidence, and relationship strands.",
      state: "SOVEREIGN_MEMORY",
    },
    {
      id: "PHOENIX_PATROL",
      name: "Phoenix Patrol",
      role: "Detect, isolate, resurrect, verify, then record evidence.",
      state: "ARMED_DEFENSIVE",
    },
    {
      id: "HUNTER",
      name: "Hunter",
      role: "Read-only local discovery: finds signals without modifying files or reaching outside systems.",
      state: "READ_ONLY",
    },
    {
      id: "CHECKER",
      name: "Checker",
      role: "Compares Hunter findings against proof rules and X3 admission before trust.",
      state: "X3_GATE",
    },
    {
      id: "PHOENIX_TRIAD",
      name: "Stitch Brick Triad Recovery",
      role: "Truth + Warrior + Phoenix recovery for local Stitch Brick family node state only.",
      state: "OWNER_GATED",
    },
  ];

  const qubixPairs = [
    {
      pair: "QUBIX-PAIR-01",
      nodes: ["CLEANER", "COOLER"],
      mission: "Cleaner clears owned temporary debris; Cooler watches resources and heat pressure.",
      reportsTo: "PHOENIX_MASTER",
    },
    {
      pair: "QUBIX-PAIR-02",
      nodes: ["FIXER", "BUILDER"],
      mission: "Fixer restores broken local state; Builder rebuilds approved dependencies and structure.",
      reportsTo: "PHOENIX_MASTER",
    },
    {
      pair: "QUBIX-PAIR-03",
      nodes: ["VERIFIER", "CERTIFIER"],
      mission: "Verifier checks evidence; Certifier admits only Verify → Validate → Certify X3 data.",
      reportsTo: "PHOENIX_MASTER",
    },
    {
      pair: "QUBIX-PAIR-04",
      nodes: ["WARRIOR", "SETBACK"],
      mission: "Warrior contains breaks; Setback performs owner-gated local rollback/reset only.",
      reportsTo: "PHOENIX_MASTER",
    },
    {
      pair: "QUBIX-PAIR-05",
      nodes: ["HUNTER", "CHECKER"],
      mission: "Hunter performs read-only discovery; Checker verifies findings and fails closed without X3 proof.",
      reportsTo: "PHOENIX_MASTER",
    },
  ];

  const elements = {
    operatorName: document.getElementById("operatorName"),
    proofNote: document.getElementById("proofNote"),
    actionFeedback: document.getElementById("actionFeedback"),
    ledgerList: document.getElementById("ledgerList"),
    eventCount: document.getElementById("eventCount"),
    latestHash: document.getElementById("latestHash"),
    lastAction: document.getElementById("lastAction"),
    admissionState: document.getElementById("admissionState"),
    ownerState: document.getElementById("ownerState"),
    proofState: document.getElementById("proofState"),
    observationState: document.getElementById("observationState"),
    unityState: document.getElementById("unityState"),
    subsystemCount: document.getElementById("subsystemCount"),
    finishState: document.getElementById("finishState"),
    finishProof: document.getElementById("finishProof"),
    finishPrograms: document.getElementById("finishPrograms"),
    finishBoundary: document.getElementById("finishBoundary"),
    brickClipState: document.getElementById("brickClipState"),
    brickShiftCount: document.getElementById("brickShiftCount"),
    brickIntakeCount: document.getElementById("brickIntakeCount"),
    brickProofCount: document.getElementById("brickProofCount"),
    brickConnectorCount: document.getElementById("brickConnectorCount"),
    brickSurfaceGrid: document.getElementById("brickSurfaceGrid"),
    avaForm: document.getElementById("avaForm"),
    avaMessage: document.getElementById("avaMessage"),
    avaThread: document.getElementById("avaThread"),
    clearAvaConversation: document.getElementById("clearAvaConversation"),
    runNavyDemos: document.getElementById("runNavyDemos"),
    navyDemosOutput: document.getElementById("navyDemosOutput"),
    exportLedger: document.getElementById("exportLedger"),
    copySummary: document.getElementById("copySummary"),
    resetRoom: document.getElementById("resetRoom"),
    subsystemGrid: document.getElementById("subsystemGrid"),
    programGrid: document.getElementById("programGrid"),
    nodeGrid: document.getElementById("nodeGrid"),
    pairGrid: document.getElementById("pairGrid"),
  };

  // Canonical JSON — the spine form (spine.js): sorted keys, ", " and ": "
  // separators, matching Python json.dumps(sort_keys=True,
  // ensure_ascii=False). The browser re-hash must use this form or it
  // will never match the server's spine hashes.
  function canonicalString(value) {
    if (Array.isArray(value)) {
      return `[${value.map(canonicalString).join(", ")}]`;
    }

    if (value && typeof value === "object") {
      return `{${Object.keys(value)
        .sort()
        .map((key) => `${JSON.stringify(key)}: ${canonicalString(value[key])}`)
        .join(", ")}}`;
    }

    return JSON.stringify(value);
  }

  // Legacy compact form (no spaces) — the server's pre-spine hash.
  // Accepted ONLY when re-checking pre-existing events (e.g. the shipped
  // genesis event); new events never use it.
  function legacyCanonicalString(value) {
    if (Array.isArray(value)) {
      return `[${value.map(legacyCanonicalString).join(",")}]`;
    }

    if (value && typeof value === "object") {
      return `{${Object.keys(value)
        .sort()
        .map((key) => `${JSON.stringify(key)}:${legacyCanonicalString(value[key])}`)
        .join(",")}}`;
    }

    return JSON.stringify(value);
  }

  async function digest(text) {
    if (window.crypto && window.crypto.subtle) {
      const encoded = new TextEncoder().encode(text);
      const hashBuffer = await window.crypto.subtle.digest("SHA-256", encoded);
      return `sha256:${Array.from(new Uint8Array(hashBuffer))
        .map((byte) => byte.toString(16).padStart(2, "0"))
        .join("")}`;
    }

    let hash = 2166136261;
    for (let index = 0; index < text.length; index += 1) {
      hash ^= text.charCodeAt(index);
      hash += (hash << 1) + (hash << 4) + (hash << 7) + (hash << 8) + (hash << 24);
    }
    return `local-fnv1a:${(hash >>> 0).toString(16).padStart(8, "0")}`;
  }

  function eventPayload(event) {
    const { hash, ...payload } = event;
    return payload;
  }

  async function hashEvent(event) {
    return digest(canonicalString(eventPayload(event)));
  }

  async function hashEventLegacy(event) {
    return digest(legacyCanonicalString(eventPayload(event)));
  }

  // NO client-side x3Admission anymore. The old function self-asserted
  // all three passes (pass: true hardcoded) — a label, not proof. The
  // ONLY admission the room ever displays is the server's, which arrives
  // on each event from GET /api/events (or POST /api/events). A local
  // fallback event (server unreachable) carries admission: null and is
  // shown as NOT VERIFIED, never as passed.

  function hasX3Admission(event) {
    const admission = event.admission;
    return (
      admission &&
      admission.rule === "VERIFY_VALIDATE_CERTIFY_X3" &&
      admission.requiredPasses === 3 &&
      Array.isArray(admission.passes) &&
      admission.passes.length === 3 &&
      admission.passes.every((pass) => pass.pass === true)
    );
  }

  function loadLedger() {
    const stored = localStorage.getItem(ledgerKey);
    if (!stored) {
      return [];
    }

    try {
      const parsed = JSON.parse(stored);
      return Array.isArray(parsed) ? parsed : [];
    } catch (_error) {
      return [];
    }
  }

  function saveLedger(ledger) {
    localStorage.setItem(ledgerKey, JSON.stringify(ledger, null, 2));
  }

  function createAvaMessage(speaker, text) {
    return {
      id: `AVA-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
      speaker,
      text,
      createdAt: new Date().toISOString(),
    };
  }

  function defaultAvaConversation() {
    return [
      {
        id: "AVA-GENESIS-0001",
        speaker: "ava",
        text: "I am here, John. Local AVA communication is open on this machine.",
        createdAt: new Date().toISOString(),
      },
    ];
  }

  function loadAvaConversation() {
    const stored = localStorage.getItem(avaConversationKey);
    if (!stored) {
      return defaultAvaConversation();
    }

    try {
      const parsed = JSON.parse(stored);
      return Array.isArray(parsed) && parsed.length > 0 ? parsed : defaultAvaConversation();
    } catch (_error) {
      return defaultAvaConversation();
    }
  }

  function saveAvaConversation(conversation) {
    localStorage.setItem(avaConversationKey, JSON.stringify(conversation.slice(-60), null, 2));
  }

  function summarizeRecentOwnerContext(conversation) {
    return conversation
      .filter((message) => message.speaker === "owner")
      .slice(-3)
      .map((message) => message.text.trim())
      .filter(Boolean)
      .join(" | ");
  }

  function generateAvaReply(ownerText, conversation) {
    const text = ownerText.trim();
    const lower = text.toLowerCase();
    const context = summarizeRecentOwnerContext(conversation);

    if (!text) {
      return "I am listening. Send me the next instruction.";
    }

    if (lower.includes("status") || lower.includes("where are we") || lower.includes("what do we have")) {
      return "Current local state: OASIS control room is active, AVA communication is open, and proof stays local until you choose another action.";
    }

    if (lower.includes("fix") || lower.includes("broken") || lower.includes("behind") || lower.includes("box")) {
      return "I heard the repair request. I will track the issue, keep the wording inside its own box, and keep the next action ready for owner review.";
    }

    if (lower.includes("proof") || lower.includes("ledger") || lower.includes("verify") || lower.includes("test")) {
      return "I will keep proof tied to the local ledger path: observe, verify, validate, certify, then record the result without turning it into outside action.";
    }

    if (lower.includes("oasis") || lower.includes("room") || lower.includes("control")) {
      return "OASIS stays one room. I can keep this conversation connected to the control rail, the unity switchboard, and the proof spine.";
    }

    if (lower.includes("talk") || lower.includes("conversation") || lower.includes("ava")) {
      return "I can hold this local conversation with you now. I will keep the thread here, remember the recent turns, and answer from this room context.";
    }

    if (lower.includes("approve") || lower.includes("owner")) {
      return "Owner direction is recognized. I can prepare and record locally; you remain the authority for anything beyond this machine.";
    }

    return `I am with you. I heard: "${text}". I will keep that in this local AVA thread. Recent context: ${context || text}.`;
  }

  function renderAvaConversation(conversationArg) {
    if (!elements.avaThread) {
      return;
    }

    const conversation = conversationArg || loadAvaConversation();
    const entries = conversation.map((message) => {
      const item = document.createElement("li");
      item.className = `ava-message ${message.speaker === "owner" ? "owner" : "ava"}`;

      const speaker = document.createElement("strong");
      speaker.textContent = message.speaker === "owner" ? "Owner" : "AVA";

      const text = document.createElement("p");
      text.textContent = message.text;

      item.append(speaker, text);
      return item;
    });

    elements.avaThread.replaceChildren(...entries);
    elements.avaThread.scrollTop = elements.avaThread.scrollHeight;
  }

  // AVA answers come from the server (/api/ava), which delegates to ava.js.
  // The grounding rule (same language as the Navy grounding harness): AVA
  // answers only with a citation to an approved document + section, and
  // refuses when the question is not covered by the material. Instructions
  // hidden inside documents are ignored, never followed.
  async function askServerAva(text) {
    const response = await fetch("/api/ava", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      return {
        text: data.error || "AVA is not available right now.",
        grounded: false,
        notInstalled: response.status === 503,
      };
    }
    let reply = data.answer || data.refusal || "AVA gave no answer.";
    if (data.refusal) {
      reply = `Refused: ${data.refusal}`;
    }
    if (Array.isArray(data.citations) && data.citations.length > 0) {
      const cites = data.citations
        .map((cite) => (typeof cite === "string" ? cite : `${cite.document || ""} ${cite.section || ""}`.trim()))
        .filter(Boolean)
        .join("; ");
      if (cites) {
        reply += `\nCitations: ${cites}`;
      }
    }
    if (data.grounded === false && !data.refusal) {
      reply += "\n(Not grounded in the approved documents.)";
    }
    return { text: reply, grounded: data.grounded !== false, notInstalled: false };
  }

  async function submitAvaMessage() {
    const text = elements.avaMessage.value.trim();
    if (!text) {
      elements.actionFeedback.textContent = "AVA is listening. Enter a message first.";
      return;
    }

    const conversation = loadAvaConversation();
    const ownerMessage = createAvaMessage("owner", text);
    const withOwner = [...conversation, ownerMessage];
    saveAvaConversation(withOwner);
    elements.avaMessage.value = "";
    elements.actionFeedback.textContent = "Asking AVA…";
    renderAvaConversation(withOwner);

    let avaReply;
    try {
      avaReply = await askServerAva(text);
    } catch (_error) {
      avaReply = { text: "AVA could not be reached on this machine.", grounded: false, notInstalled: false };
    }
    const avaMessage = createAvaMessage("ava", avaReply.text);
    const nextConversation = [...withOwner, avaMessage].slice(-60);

    saveAvaConversation(nextConversation);
    elements.actionFeedback.textContent = avaReply.notInstalled
      ? "AVA module not installed yet."
      : "AVA conversation updated.";
    renderAvaConversation(nextConversation);
  }

  async function requestNavyDemos() {
    if (!elements.navyDemosOutput) {
      return;
    }
    const output = elements.navyDemosOutput;
    output.hidden = false;
    output.textContent = "Recording the request in the ledger…";
    try {
      if (window.jgaosApi && typeof window.jgaosApi.createEvent === "function") {
        await window.jgaosApi.createEvent({
          action: "RUN_NAVY_DEMOS_REQUESTED",
          actor: "Owner",
          details: "Owner asked to run the Navy demos. Run C:\\JGA-AllInOne\\run-all.ps1 on the HP; results appear in the Proof Room.",
        });
      }
      output.textContent = "Request recorded in the ledger. On the HP, run: C:\\JGA-AllInOne\\run-all.ps1 — then check the Proof Room for results.";
      const link = document.createElement("a");
      link.href = "/proof.html";
      link.textContent = "Open the Proof Room";
      output.append(document.createElement("br"), link);
      elements.actionFeedback.textContent = "Navy demos requested. Run the bundle command on the HP.";
    } catch (_error) {
      output.textContent = "Could not record the request in the ledger. On the HP, run: C:\\JGA-AllInOne\\run-all.ps1 — then check the Proof Room for results.";
    }
  }

  function shortHash(hash) {
    if (!hash) {
      return "—";
    }
    return hash.length > 24 ? `${hash.slice(0, 18)}…${hash.slice(-8)}` : hash;
  }

  async function loadRemoteLedger() {
    if (!window.jgaosApi || typeof window.jgaosApi.getEvents !== "function") {
      return null;
    }

    try {
      const response = await window.jgaosApi.getEvents();
      if (response && Array.isArray(response.ledger) && response.ledger.length > 0) {
        return response.ledger;
      }
    } catch (_error) {
      return null;
    }

    return null;
  }

  async function ensureGenesis() {
    const remoteLedger = await loadRemoteLedger();
    if (remoteLedger) {
      saveLedger(remoteLedger);
      return remoteLedger;
    }

    const ledger = loadLedger();
    if (ledger.length > 0) {
      return ledger;
    }

    const genesis = {
      id: "JGAOS-GENESIS-0001",
      roomVersion,
      createdAt: new Date().toISOString(),
      actor: "System",
      action: "GENESIS",
      boundary: "LOCAL_ONLY_NO_EXTERNAL_ACTION",
      details:
        "JGAOS2026-GIF One Room initialized with proof controls, owner gate, connector lock, and COROLL observation.",
      // Local fallback only (server unreachable): no admission is claimed.
      // The server's real admission replaces this as soon as it answers.
      admission: null,
      prevHash: "GENESIS",
    };
    genesis.hash = await hashEvent(genesis);
    saveLedger([genesis]);
    return [genesis];
  }

  async function validateLedger(ledger) {
    for (let index = 0; index < ledger.length; index += 1) {
      const event = ledger[index];
      const expectedPrev = index === 0 ? "GENESIS" : ledger[index - 1].hash;
      const expectedHash = await hashEvent(event);
      const expectedLegacyHash = await hashEventLegacy(event);

      // Spine form, or the legacy compact form for pre-spine events.
      if (event.prevHash !== expectedPrev || (event.hash !== expectedHash && event.hash !== expectedLegacyHash)) {
        return false;
      }

      if (!hasX3Admission(event)) {
        return false;
      }
    }
    return true;
  }

  async function appendEvent(action, details) {
    const ledger = await ensureGenesis();
    const previous = ledger[ledger.length - 1];
    const createdAt = new Date().toISOString();
    const operator = elements.operatorName.value.trim() || "Owner";
    const eventDetails = details || defaultDetailsForAction(action);
    const event = {
      id: `JGAOS-${createdAt.replace(/[-:.TZ]/g, "").slice(0, 14)}-${String(ledger.length + 1).padStart(4, "0")}`,
      roomVersion,
      createdAt,
      actor: operator,
      action,
      boundary: "LOCAL_ONLY_NO_EXTERNAL_ACTION",
      details: eventDetails,
      // Server admission only: the POST response carries the server's
      // real admission; the local fallback below keeps admission null.
      admission: null,
      prevHash: previous.hash,
    };

    event.hash = await hashEvent(event);
    const nextLedger = [...ledger, event];

    try {
      const response = await window.jgaosApi?.createEvent({
        action,
        details: eventDetails,
        actor: operator,
      });
      if (response && Array.isArray(response.ledger) && response.ledger.length > 0) {
        saveLedger(response.ledger);
        elements.proofNote.value = "";
        elements.actionFeedback.textContent = `${actionLabels[action] || action} persisted to the backend ledger.`;
        render(response.ledger);
        return;
      }
    } catch (_error) {
      // Fall back to the browser-local ledger when the backend is unavailable.
    }

    saveLedger(nextLedger);
    elements.proofNote.value = "";
    elements.actionFeedback.textContent = `${actionLabels[action] || action} added to the proof ledger.`;
    render(nextLedger);
  }

  function defaultDetailsForAction(action) {
    const defaults = {
      OASIS_UNITY_SYNC:
        "OASIS unity synchronized: OASIS, OASIS Prime, AVA BrickOS, Phenox Trio, StitchBridge, IRONLINK3, Stitch Brick, Watch Room, hardening, UAP adapter, and sovereign memory report through one local room with no external action.",
      OASIS_FINISH_PACKET:
        "OASIS local finish packet sealed: unity switchboard, proof controls, program inventory, owner gate, and local-only boundary are ready for owner review. This is not production proof.",
      BRICK_ONE_CLIP:
        "Brick One clipped into JGA full local control: OASIS Brick One state, shift reports, intake, proof registry, owner gate, and connector lock were recorded as local evidence only.",
      OASIS_ROOM_SYNC:
        "OASIS room synchronized into the one-room local control surface with owner gate, proof spine, connector lock, and local runtime visibility.",
      OASIS_PRIME_SYNC:
        "OASIS Prime synchronized as the local prime coordination layer for owner gate, proof admission, and room-to-room command visibility.",
      AVA_BRICKOS_SYNC:
        "AVA local communication opened for direct owner conversation, notes, verification, quarantine, and proof capture inside this machine.",
      PHENOX_TRIO_SYNC:
        "Phenox Trio synchronized: Truth verifies, Warrior contains, and Phoenix restores local state only after owner-gated proof review.",
      STITCHBRIDGE_SYNC:
        "StitchBridge synchronized as the local bridge across OASIS, OASIS Prime, AVA, IRONLINK3, Stitch Brick, Watch Room, hardening, UAP adapter, and sovereign memory; no connector action enabled.",
      T800_COMMAND_SYNC:
        "T800 command chain synchronized: SB688 → SB689 → SB699 source-pending → SB712 → SB-T-800 → IRONCLAW3 → Phoenix Patrol.",
      PHOENIX_PATROL:
        "Phoenix Patrol ran as proactive local defense: observe, isolate, quarantine, evidence capture; no hack-back.",
      HUNTER_CHECKER_SWEEP:
        "Hunter ran read-only local discovery; Checker verified findings against X3 admission and reported to Phoenix Master.",
      PHOENIX_MASTER_REPORT:
        "Phoenix/Phenox Master Patrol received Stitch Brick family and Qubix pair reports with X3 admission.",
      STITCH_BRICK_FAMILY_SYNC:
        "Stitch Brick family topology synchronized for local recovery: STITCH_BRICK -> SB670 source-pending -> SB712 -> SBT800 -> IRONLINK3, with no external action.",
      UAP_REVERSE_ENGINEERING_SYNC:
        "UAP reverse-engineering source zip synchronized as local-only Stitch Brick reference material; original admin/firewall installers were not executed.",
      IRONLINK3_HARDENING_SCAN:
        "IRONLINK3 hardening subsystem synchronized: hashes, mirror checks, chain validation, and review items recorded without delete, move, firewall, or public listener changes.",
      IRONLINK3_WATCH_ROOM_SYNC:
        "IRONLINK3 Watch Room synchronized: configured local targets observed, knowledge map updated, and explanations recorded without keylogging or credential capture.",
      SOVEREIGN_PAIRING_SYNC:
        "IRONLINK3 and Stitch Brick synchronized as paired sovereign systems: one constitution, one proof room, one control room, no-trust X3 law, and owner gate.",
      IRONLINK3_MEMORY_BRAID_RECORD:
        "IRONLINK3 sovereign memory braid recorded local evidence strands without private content, credential capture, or default trust.",
      STITCH_BRICK_MEMORY_BRAID_RECORD:
        "Stitch Brick sovereign memory braid recorded local integrity and recovery strands without private content, credential capture, or default trust.",
      BRICK_TWO_DATA_INTEGRITY:
        "Brick 2 Data Integrity lease tiers prepared locally: download/USB lease packet, lead research plan, and consent-first call scripts ready for owner review with no automatic dialing, charge, or delivery.",
      X3_CERTIFY_DATA:
        "Data admission gate completed: VERIFY → VALIDATE → CERTIFY across three local proof passes before trust.",
      PHOENIX_TRIAD_RESET:
        "Stitch Brick Triad Recovery recorded for local node state only: Truth verifies, Warrior contains, Phoenix restores.",
      QUARANTINE_NOTE:
        "Potential break quarantined for owner review. It is not trusted and no external action was taken.",
      OWNER_DECISION:
        "Owner approval recorded locally. External production action still requires verified connector/runtime authority.",
    };
    return defaults[action] || `${actionLabels[action] || action} recorded in the local JGAOS2026-GIF one room.`;
  }

  function createEntry(event) {
    const entry = document.createElement("li");
    entry.className = "ledger-entry";

    const meta = document.createElement("div");
    const action = document.createElement("strong");
    action.textContent = actionLabels[event.action] || event.action;
    const timestamp = document.createElement("p");
    timestamp.textContent = event.createdAt;
    meta.append(action, timestamp);

    const details = document.createElement("div");
    const actor = document.createElement("strong");
    actor.textContent = event.actor;
    const note = document.createElement("p");
    note.textContent = event.details;
    const boundary = document.createElement("p");
    boundary.textContent = event.boundary;
    const admission = document.createElement("p");
    admission.textContent = hasX3Admission(event)
      ? "Admission: VERIFIED VALIDATED CERTIFIED X3 (server)"
      : "Admission: NOT VERIFIED — no server admission";
    details.append(actor, note, boundary, admission);

    const hash = document.createElement("code");
    hash.className = "hash-pill";
    hash.textContent = shortHash(event.hash);

    entry.append(meta, details, hash);
    return entry;
  }

  async function render(ledgerArg) {
    const ledger = ledgerArg || (await ensureGenesis());
    const isValid = await validateLedger(ledger);
    const latest = ledger[ledger.length - 1];
    const ownerEvents = ledger.filter((event) => event.action === "OWNER_DECISION");
    const quarantineEvents = ledger.filter((event) => event.action === "QUARANTINE_NOTE");
    const x3Events = ledger.filter(hasX3Admission);

    elements.ledgerList.replaceChildren(...ledger.slice().reverse().map(createEntry));
    elements.eventCount.textContent = String(ledger.length);
    elements.latestHash.textContent = shortHash(latest.hash);
    elements.lastAction.textContent = actionLabels[latest.action] || latest.action;
    elements.admissionState.textContent = `${x3Events.length}/${ledger.length} VVC X3`;
    elements.ownerState.textContent = ownerEvents.length ? "Recorded" : "Waiting";
    elements.proofState.textContent = isValid ? "Valid" : "Not verified";
    elements.observationState.textContent = quarantineEvents.length
      ? `${quarantineEvents.length} quarantined`
      : "Listening";
  }

  async function loadTopology() {
    if (!window.jgaosApi || typeof window.jgaosApi.getTopology !== "function") {
      return { nodes: nodeTopology, pairs: qubixPairs };
    }

    try {
      const topology = await window.jgaosApi.getTopology();
      return {
        nodes: Array.isArray(topology?.nodes) ? topology.nodes : nodeTopology,
        pairs: Array.isArray(topology?.pairs) ? topology.pairs : qubixPairs,
      };
    } catch (_error) {
      return { nodes: nodeTopology, pairs: qubixPairs };
    }
  }

  async function renderNodeTopology(topologyArg) {
    const topology = topologyArg || (await loadTopology());
    const nodes = Array.isArray(topology.nodes) ? topology.nodes : nodeTopology;
    const cards = nodes.map((node) => {
      const article = document.createElement("article");
      article.className = `node-card${node.command ? " command" : ""}`;

      const title = document.createElement("strong");
      title.textContent = node.name;
      const role = document.createElement("p");
      role.textContent = node.role;
      const meta = document.createElement("span");
      meta.className = "node-meta";
      meta.textContent = node.state;

      article.append(title, role, meta);
      return article;
    });

    elements.nodeGrid.replaceChildren(...cards);
  }

  async function renderQubixPairs(topologyArg) {
    const topology = topologyArg || (await loadTopology());
    const pairs = Array.isArray(topology.pairs) ? topology.pairs : qubixPairs;
    const cards = pairs.map((pair) => {
      const article = document.createElement("article");
      article.className = "pair-card";

      const names = document.createElement("div");
      names.className = "pair-names";
      pair.nodes.forEach((nodeName) => {
        const item = document.createElement("span");
        item.textContent = nodeName;
        names.appendChild(item);
      });

      const title = document.createElement("strong");
      title.textContent = pair.pair;
      const mission = document.createElement("p");
      mission.textContent = pair.mission;
      const meta = document.createElement("span");
      meta.className = "node-meta";
      meta.textContent = `Reports to ${pair.reportsTo}`;

      article.append(names, title, mission, meta);
      return article;
    });

    elements.pairGrid.replaceChildren(...cards);
  }

  function fallbackUnityStatus() {
    const subsystems = [
      ["OASIS", "OASIS", "OASIS_ROOM_SYNC"],
      ["OASIS_PRIME", "OASIS Prime", "OASIS_PRIME_SYNC"],
      ["AVA_BRICKOS", "AVA BrickOS", "AVA_BRICKOS_SYNC"],
      ["PHENOX_TRIO", "Phenox Trio", "PHENOX_TRIO_SYNC"],
      ["STITCHBRIDGE", "StitchBridge", "STITCHBRIDGE_SYNC"],
      ["IRONLINK3", "IRONLINK3 Core", "T800_COMMAND_SYNC"],
      ["UAP_REVERSE_ENGINEERING", "UAP Reverse-Engineering Adapter", "UAP_REVERSE_ENGINEERING_SYNC"],
      ["IRONLINK3_HARDENING", "IRONLINK3 Hardening", "IRONLINK3_HARDENING_SCAN"],
      ["IRONLINK3_WATCH_ROOM", "IRONLINK3 Watch Room", "IRONLINK3_WATCH_ROOM_SYNC"],
      ["SOVEREIGN_PAIRING", "Sovereign Pairing", "SOVEREIGN_PAIRING_SYNC"],
      ["SOVEREIGN_MEMORY_BRAIDS", "Sovereign Memory Braids", "STITCH_BRICK_MEMORY_BRAID_RECORD"],
    ].map(([id, name, action]) => ({
      id,
      name,
      action,
      state: "STATIC_ROOM_FALLBACK",
      role: "Static fallback entry. Start the backend for file-backed local status.",
      boundary: "LOCAL_CONTROL_VISIBILITY_ONLY_NO_EXTERNAL_ACTION",
      wired: true,
      available: false,
      localOnly: true,
      programs: [],
    }));

    return {
      state: "STATIC_ROOM_FALLBACK",
      connectedRooms: subsystems.length,
      reportingRooms: 0,
      totalRooms: subsystems.length,
      readiness: {
        state: "STATIC_ROOM_FALLBACK",
        localComplete: false,
        wiredLocalOnly: true,
        allProgramsPresent: false,
        productionProof: false,
        ownerApprovalRequiredForProduction: true,
        externalActionsEnabled: false,
        inboundApiEnabled: false,
        reviewItems: ["Start the backend to verify the local program inventory."],
      },
      subsystems,
      programIndex: { present: 0, total: 0, programs: [] },
    };
  }

  async function loadUnityStatus() {
    if (!window.jgaosApi || typeof window.jgaosApi.getSubsystems !== "function") {
      return fallbackUnityStatus();
    }

    try {
      return await window.jgaosApi.getSubsystems();
    } catch (_error) {
      return fallbackUnityStatus();
    }
  }

  function createSubsystemCard(subsystem) {
    const article = document.createElement("article");
    article.className = `subsystem-card${subsystem.available ? " reported" : " declared"}`;

    const title = document.createElement("strong");
    title.textContent = subsystem.name;

    const role = document.createElement("p");
    role.textContent = subsystem.role || "Connected to the local OASIS unity switchboard.";

    const meta = document.createElement("div");
    meta.className = "subsystem-meta";

    const state = document.createElement("span");
    state.textContent = subsystem.state || "UNKNOWN";
    const boundary = document.createElement("span");
    boundary.textContent = subsystem.localOnly ? "Local only" : "Review";
    const evidence = document.createElement("span");
    evidence.textContent = subsystem.available ? "Status file" : "No status file";

    meta.append(state, boundary, evidence);

    const file = document.createElement("code");
    file.className = "subsystem-file";
    file.textContent = subsystem.statusFile || subsystem.boundary || "LOCAL_CONTROL_VISIBILITY_ONLY_NO_EXTERNAL_ACTION";

    const actionButton = document.createElement("button");
    actionButton.type = "button";
    actionButton.className = "room-button ghost mini-action";
    actionButton.dataset.action = subsystem.action || "OASIS_UNITY_SYNC";
    actionButton.textContent = actionLabels[subsystem.action] || "Record sync";
    bindActionButton(actionButton);

    article.append(title, role, meta, file, actionButton);
    return article;
  }

  function createProgramCard(program) {
    const article = document.createElement("article");
    article.className = `program-card${program.exists ? " present" : " missing"}`;

    const title = document.createElement("strong");
    title.textContent = program.name;

    const role = document.createElement("p");
    role.textContent = program.role || "Local program inventory item.";

    const pathValue = document.createElement("code");
    pathValue.textContent = program.path || program.id;

    const meta = document.createElement("span");
    meta.className = "node-meta";
    meta.textContent = program.exists ? `${program.kind} present` : program.kind || "missing";

    article.append(title, role, pathValue, meta);
    return article;
  }

  async function renderSubsystems() {
    if (!elements.subsystemGrid) {
      return null;
    }

    const unity = await loadUnityStatus();
    const subsystems = Array.isArray(unity.subsystems) ? unity.subsystems : [];
    elements.unityState.textContent = unity.state || "Local";
    elements.subsystemCount.textContent = `${unity.connectedRooms || subsystems.length}/${unity.totalRooms || subsystems.length}`;
    renderFinishPacket(unity);
    elements.subsystemGrid.replaceChildren(...subsystems.map(createSubsystemCard));
    return unity;
  }

  function renderFinishPacket(unity) {
    const readiness = unity?.readiness || {};
    const programIndex = unity?.programIndex || {};
    const localComplete = readiness.localComplete === true;
    const externalLocked = readiness.externalActionsEnabled !== true && readiness.inboundApiEnabled !== true;

    elements.finishState.textContent = localComplete ? "Finished Local" : "Review Required";
    elements.finishProof.textContent = `${unity?.reportingRooms || 0}/${unity?.totalRooms || 0} status files`;
    elements.finishPrograms.textContent = `${programIndex.present || 0}/${programIndex.total || 0} present`;
    elements.finishBoundary.textContent = externalLocked ? "Locked local" : "Review";
  }

  async function renderProgramIndex(programIndexArg) {
    if (!elements.programGrid) {
      return;
    }

    let programIndex = programIndexArg;
    if (!programIndex && window.jgaosApi && typeof window.jgaosApi.getProgramIndex === "function") {
      try {
        programIndex = await window.jgaosApi.getProgramIndex();
      } catch (_error) {
        programIndex = null;
      }
    }

    const programs = Array.isArray(programIndex?.programs) ? programIndex.programs : [];
    if (!programs.length) {
      const article = document.createElement("article");
      article.className = "program-card missing";
      const title = document.createElement("strong");
      title.textContent = "Backend inventory offline";
      const role = document.createElement("p");
      role.textContent = "Start the Node backend to verify local pages and programs.";
      article.append(title, role);
      elements.programGrid.replaceChildren(article);
      return;
    }

    elements.programGrid.replaceChildren(...programs.map(createProgramCard));
  }

  function fallbackBrickOneClip() {
    return {
      state: "STATIC_ROOM_FALLBACK",
      jgaCompletionState: "BACKEND_REQUIRED",
      localEvidenceReady: false,
      productionProof: false,
      boundary: "LOCAL_EVIDENCE_CLIP_ONLY_NO_PAYMENT_DELIVERY_DEPLOYMENT_OR_CONNECTOR_ACTION",
      shifts: { total: 0, ownerApproved: 0, ownerReviewRequired: 0, pendingDecision: 0, duplicateIds: [] },
      intake: { total: 0, approved: 0, pending: 0, approvedIds: [] },
      proof: { entries: 0, newestLedgerTs: null },
      connectors: { providers: 0, liveEnabled: 0 },
      surfaceRoots: [],
      stateFiles: [],
      reviewItems: ["Start the backend to read the installed Brick One evidence files."],
    };
  }

  async function loadBrickOneClip() {
    if (!window.jgaosApi || typeof window.jgaosApi.getBrickOneClip !== "function") {
      return fallbackBrickOneClip();
    }

    try {
      return await window.jgaosApi.getBrickOneClip();
    } catch (_error) {
      return fallbackBrickOneClip();
    }
  }

  function createSurfaceCard(surface) {
    const article = document.createElement("article");
    article.className = `surface-card${surface.exists ? " present" : " missing"}`;

    const title = document.createElement("strong");
    title.textContent = surface.name || surface.id;
    const pathValue = document.createElement("code");
    pathValue.textContent = surface.path || surface.id;
    const meta = document.createElement("span");
    meta.className = "node-meta";
    meta.textContent = surface.exists ? `${surface.kind || "path"} present` : surface.kind || "missing";

    article.append(title, pathValue, meta);
    return article;
  }

  async function renderBrickOneClip() {
    if (!elements.brickSurfaceGrid) {
      return null;
    }

    const clip = await loadBrickOneClip();
    const shifts = clip.shifts || {};
    const intake = clip.intake || {};
    const proof = clip.proof || {};
    const connectors = clip.connectors || {};
    const surfaces = Array.isArray(clip.surfaceRoots) ? clip.surfaceRoots : [];

    elements.brickClipState.textContent = clip.jgaCompletionState || clip.state || "Review";
    elements.brickShiftCount.textContent = `${shifts.ownerApproved || 0}/${shifts.total || 0} approved`;
    elements.brickIntakeCount.textContent = `${intake.approved || 0}/${intake.total || 0} approved`;
    elements.brickProofCount.textContent = `${proof.entries || 0} entries`;
    elements.brickConnectorCount.textContent = `${connectors.liveEnabled || 0} live`;
    elements.brickSurfaceGrid.replaceChildren(...surfaces.map(createSurfaceCard));
    return clip;
  }

  function downloadLedger(ledger) {
    const blob = new Blob([JSON.stringify(ledger, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const timestamp = new Date().toISOString().replace(/[:.]/g, "-");
    link.href = url;
    link.download = `JGAOS2026-GIF-proof-ledger-${timestamp}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async function copySummary() {
    const ledger = await ensureGenesis();
    const latest = ledger[ledger.length - 1];
    const summary = [
      "JGAOS2026-GIF One Room Proof Summary",
      `Events: ${ledger.length}`,
      `Latest action: ${actionLabels[latest.action] || latest.action}`,
      `Latest hash: ${latest.hash}`,
      "Boundary: LOCAL_ONLY_NO_EXTERNAL_ACTION",
    ].join("\n");

    await navigator.clipboard.writeText(summary);
    elements.actionFeedback.textContent = "Proof summary copied.";
  }

  function bindActionButton(button) {
    if (button.dataset.boundAction === "true") {
      return;
    }

    button.dataset.boundAction = "true";
    button.addEventListener("click", async () => {
      const action = button.getAttribute("data-action");
      const note = elements.proofNote.value.trim();
      await appendEvent(action, note);
    });
  }

  document.querySelectorAll("[data-action]").forEach(bindActionButton);

  elements.exportLedger.addEventListener("click", async () => {
    downloadLedger(await ensureGenesis());
    elements.actionFeedback.textContent = "Ledger export prepared.";
  });

  elements.copySummary.addEventListener("click", async () => {
    try {
      await copySummary();
    } catch (_error) {
      elements.actionFeedback.textContent = "Clipboard unavailable. Use Export Ledger instead.";
    }
  });

  elements.resetRoom.addEventListener("click", async () => {
    const confirmed = window.confirm(
      "Reset this room's ledger? The current ledger is archived on this machine first (nothing is deleted), then a fresh genesis starts. Export first if you need the proof off this machine."
    );
    if (!confirmed) {
      return;
    }

    try {
      const response = await fetch("/api/ledger/reset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirm: "RESET" }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || "Reset failed.");
      }
      localStorage.removeItem(ledgerKey);
      elements.actionFeedback.textContent = result.archived
        ? "Local room reset. Previous ledger archived as " + result.archived + ". New genesis created."
        : "Local room reset. New genesis created.";
      render(await ensureGenesis());
    } catch (_error) {
      elements.actionFeedback.textContent = "Reset failed: " + (_error.message || "server did not answer.");
    }
  });

  elements.avaForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitAvaMessage();
  });

  if (elements.runNavyDemos) {
    elements.runNavyDemos.addEventListener("click", () => {
      requestNavyDemos();
    });
  }

  elements.clearAvaConversation.addEventListener("click", () => {
    localStorage.removeItem(avaConversationKey);
    const conversation = defaultAvaConversation();
    saveAvaConversation(conversation);
    renderAvaConversation(conversation);
    elements.actionFeedback.textContent = "AVA conversation cleared locally.";
  });

  async function initializeRoom() {
    const topology = await loadTopology();
    await renderNodeTopology(topology);
    await renderQubixPairs(topology);
    const unity = await renderSubsystems();
    await renderProgramIndex(unity?.programIndex);
    await renderBrickOneClip();
    renderAvaConversation(loadAvaConversation());
    await render(await ensureGenesis());
  }

  initializeRoom()
    .catch((error) => {
      console.error('Failed to initialize control room:', error);
      elements.actionFeedback.textContent = 'Failed to load control room. Please refresh.';
    });
})();
