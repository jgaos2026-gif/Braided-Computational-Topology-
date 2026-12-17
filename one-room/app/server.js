require('dotenv').config();

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { execFile, spawn } = require('node:child_process');
const { createSupabaseRepository, isSupabaseUnreachable } = require('./supabase');
// Spine (ledger of record) + immune system (detection/quarantine only).
const spine = require('./spine');
const { createImmune } = require('./immune');
const immune = createImmune();
const BRICK_CATALOG = [
  { id: 'BRICK_RETAIL_HUB', name: 'Retail Hub', business: 'Retail', color: '#f1c878', size: '12 x 12 m', capacity: '40 guests', rate: 180, description: 'Product launch floor with checkout pods and a guided welcome lane.' },
  { id: 'BRICK_EVENT_STAGE', name: 'Event Stage', business: 'Events', color: '#a8f0ce', size: '20 x 14 m', capacity: '120 guests', rate: 320, description: 'Reconfigurable stage, audience bowl, and sponsor display rails.' },
  { id: 'BRICK_TRAINING_LAB', name: 'Training Lab', business: 'Education', color: '#8eb7ff', size: '16 x 12 m', capacity: '24 learners', rate: 240, description: 'Instructor dais, practice stations, and repeatable lesson zones.' },
  { id: 'BRICK_SHOWROOM', name: 'Showroom', business: 'Manufacturing', color: '#f27e78', size: '18 x 16 m', capacity: '60 guests', rate: 290, description: 'Walkaround product bays with maintenance and demo checkpoints.' },
  { id: 'BRICK_WELLNESS_LOUNGE', name: 'Wellness Lounge', business: 'Wellness', color: '#d6a8f0', size: '14 x 14 m', capacity: '32 guests', rate: 210, description: 'Quiet reception, private rooms, and a guided reset garden.' },
  { id: 'BRICK_COMMAND_DECK', name: 'Command Deck', business: 'Operations', color: '#f5f1e8', size: '10 x 10 m', capacity: '12 operators', rate: 260, description: 'Live dashboards, incident lanes, and owner-gated operating controls.' },
];
const BRICK2_BOUNDARY = 'LOCAL_BRICK2_DATA_INTEGRITY_OWNER_GATED_NO_AUTOMATIC_CALLS_PAYMENTS_OR_DELIVERY';
const BRICK2_DATA_INTEGRITY_SYSTEM = {
  id: 'BRICK2_DATA_INTEGRITY',
  name: 'Brick 2 Data Integrity',
  productLine: 'OASIS / Stitch Brick',
  leaseModel: 'Tiered Stitch Brick leasing',
  deliveryModel: 'Download or USB lease kit',
  state: 'LOCAL_STITCH_BRICK_LEASE_TIERS_READY_FOR_OWNER_REVIEW',
  boundary: BRICK2_BOUNDARY,
  externalActionsEnabled: false,
  automaticCallsEnabled: false,
  automaticLeaseChargeEnabled: false,
  automaticDeliveryEnabled: false,
  webScanPerformed: false,
  ownerGateRequired: true,
  sameIdeasAsBrickOne: [
    'Owner gate before external action',
    'Verify, validate, certify before trust',
    'Local proof packet before lease claim',
    'No automatic payment, delivery, connector, or calling action',
  ],
  leaseTiers: [
    {
      id: 'BRICK2_TIER_1_SEED',
      tier: 1,
      name: 'Stitch Brick Seed Lease',
      leaseTermOptions: ['30 days', '90 days'],
      delivery: 'USB or local download folder',
      customerFit: 'Small business that needs file inventory, backup proof, and tamper-evidence basics.',
      includes: ['Integrity checklist', 'critical-folder map', 'hash manifest workflow', 'backup proof log', 'restore drill worksheet', 'owner approval ledger'],
    },
    {
      id: 'BRICK2_TIER_2_PROOF_BRAID',
      tier: 2,
      name: 'Stitch Brick Proof Braid Lease',
      leaseTermOptions: ['90 days', '6 months'],
      delivery: 'Download lease packet or USB with owner-reviewed setup session',
      customerFit: 'Business with customer records, invoices, contracts, creative files, or compliance evidence.',
      includes: ['Data map', 'risk register', 'proof ledger template', 'staff handoff checklist', 'monthly verification report', 'A-to-B lease proof summary'],
    },
    {
      id: 'BRICK2_TIER_3_OPERATIONS_GUARD',
      tier: 3,
      name: 'Stitch Brick Operations Guard Lease',
      leaseTermOptions: ['6 months', '12 months'],
      delivery: 'USB seed plus owner-approved support plan',
      customerFit: 'Business preparing for expansion, audits, cyber insurance, AI workflows, or system migration.',
      includes: ['Past-present-future needs scan', 'recovery readiness review', 'vendor access checklist', 'scripted owner decision log', 'monthly integrity review lane'],
    },
    {
      id: 'BRICK2_TIER_4_ENTERPRISE_SPINE',
      tier: 4,
      name: 'Stitch Brick Enterprise Spine Lease',
      leaseTermOptions: ['12 months', 'owner-scoped custom term'],
      delivery: 'USB/download kit with owner-approved implementation plan',
      customerFit: 'Multi-location or high-record-volume business that needs proof rooms, role boundaries, and repeated restore drills.',
      includes: ['department data map', 'role and vendor access register', 'quarterly proof report', 'migration integrity checklist', 'incident evidence binder'],
    },
  ],
  leaseBoundary: 'REQUEST_ONLY_OWNER_APPROVAL_REQUIRED_NO_AUTOMATIC_LEASE_CHARGE_DELIVERY_OR_CALLING',
  dataIntegrityChecks: [
    'File inventory and ownership map',
    'SHA-256 hash manifest for critical folders',
    'Backup age and restore-test evidence',
    'Permission and shared-drive review',
    'Vendor and cloud account access register',
    'Incident, audit, and insurance evidence binder',
  ],
  leadDiscoveryInputs: ['state', 'county', 'town', 'zip', 'industry', 'businessName', 'publicUrls', 'onlineNotes'],
};

const DEFAULT_PORT = Number(process.env.PORT || 3000);
// Mirror timeout: a Supabase mirror attempt that hangs longer than this
// is treated as a failed mirror (the local ledger is the record, so the
// request still succeeds). Override for tests:
// SUPABASE_MIRROR_TIMEOUT_MS=500. The underlying request may still land
// afterwards; the next write's backfill dedupes by event id.
const MIRROR_TIMEOUT_MS = Number(process.env.SUPABASE_MIRROR_TIMEOUT_MS || 10000);
const DATA_DIR = path.join(__dirname, 'data');
const DEFAULT_STORAGE_FILE = path.join(DATA_DIR, 'ledger.json');
const EVIDENCE_DIR = process.env.EVIDENCE_DIR
  || path.join(__dirname, 'evidence', 'prior', 'run-20261123-234506');
// Live proof test (Test Room): proof.py runs the real Castle code — RAM
// pressure, rot / corruption / hack threats, trio reset, ledger integrity.
const PROOF_DIR = path.join(__dirname, 'proof');
const PROOF_SCRIPT = path.join(PROOF_DIR, 'proof.py');
const PROOF_PRIOR_FILE = path.join(PROOF_DIR, 'prior', 'proof.json');
const PROOF_LIVE_FILE = path.join(PROOF_DIR, 'proof.json');
let proofRunInFlight = false;
// Live trace of the current/last proof run: every stdout line proof.py
// prints as it executes, with a server timestamp, in order. The Proof
// Room polls GET /api/proof/run/trace while a run is in flight. Lines are
// the real run output only — nothing is replayed or invented here.
let proofTrace = { status: 'idle', startedAt: null, finishedAt: null, lines: [], result: null, error: null };
const TOPOLOGY_FILE = path.join(DATA_DIR, 'jgaos_node_topology.json');
const LOCK_FILE = path.join(DATA_DIR, 'ledger.json.lock');
const STATIC_ROOT = __dirname;
const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.txt': 'text/plain; charset=utf-8',
};
const OASIS_STATUS_CANDIDATES = [
  process.env.OASIS_STATUS_FILE,
  'C:\\JGA_ENTERPRISE\\Apps\\OASIS_BRICK_ONE\\state\\runtime.json',
  'C:\\JGA_ENTERPRISE\\Apps\\OASIS_BRICK_ONE\\state\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\OASIS\\status.json',
  path.join(DATA_DIR, 'oasis_status.json'),
].filter(Boolean);
const OASIS_PRIME_STATUS_CANDIDATES = [
  process.env.OASIS_PRIME_STATUS_FILE,
  'C:\\JGA_ENTERPRISE\\Apps\\OASIS_PRIME\\state\\runtime.json',
  'C:\\JGA_ENTERPRISE\\Apps\\OASIS_PRIME\\state\\status.json',
  'C:\\JGA_ENTERPRISE\\Modules\\OASIS_PRIME\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\OASIS_PRIME\\status.json',
  path.join(DATA_DIR, 'oasis_prime_status.json'),
].filter(Boolean);
const AVA_STATUS_CANDIDATES = [
  process.env.AVA_STATUS_FILE,
  'C:\\JGA_ENTERPRISE\\Apps\\AVA_BRICKOS\\state\\status.json',
  'C:\\JGA_ENTERPRISE\\Modules\\AVA\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\AVA\\status.json',
  path.join(DATA_DIR, 'ava_status.json'),
].filter(Boolean);
const PHENOX_TRIO_STATUS_CANDIDATES = [
  process.env.PHENOX_TRIO_STATUS_FILE,
  'C:\\IRONLINK3\\PHENOX_TRIO\\reports\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\phenox_trio_status.json',
  path.join(DATA_DIR, 'phenox_trio_status.json'),
].filter(Boolean);
const STITCHBRIDGE_STATUS_CANDIDATES = [
  process.env.STITCHBRIDGE_STATUS_FILE,
  'C:\\IRONLINK3\\STITCHBRIDGE\\reports\\status.json',
  'C:\\JGA_ENTERPRISE\\Modules\\STITCHBRIDGE\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\stitchbridge_status.json',
  path.join(DATA_DIR, 'stitchbridge_status.json'),
].filter(Boolean);
const UAP_STATUS_CANDIDATES = [
  process.env.IRONLINK_UAP_STATUS_FILE,
  'C:\\IRONLINK3\\STITCH_BRICK_UAP_RE\\reports\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\uap_reverse_engineering_status.json',
  path.join(DATA_DIR, 'uap_reverse_engineering_status.json'),
].filter(Boolean);
const HARDENING_STATUS_CANDIDATES = [
  process.env.IRONLINK_HARDENING_STATUS_FILE,
  'C:\\IRONLINK3\\HARDENING_SUBSYSTEM\\reports\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\hardening_status.json',
  path.join(DATA_DIR, 'hardening_status.json'),
].filter(Boolean);
const WATCH_ROOM_STATUS_CANDIDATES = [
  process.env.IRONLINK_WATCH_ROOM_STATUS_FILE,
  'C:\\IRONLINK3\\WATCH_ROOM\\reports\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\watch_room_status.json',
  path.join(DATA_DIR, 'watch_room_status.json'),
].filter(Boolean);
const SOVEREIGN_PAIRING_STATUS_CANDIDATES = [
  process.env.IRONLINK_SOVEREIGN_STATUS_FILE,
  'C:\\IRONLINK3\\SOVEREIGN_PAIRING\\reports\\status.json',
  'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\sovereign_pairing_status.json',
  path.join(DATA_DIR, 'sovereign_pairing_status.json'),
].filter(Boolean);
const SOVEREIGN_MEMORY_CANDIDATES = [
  process.env.IRONLINK_SOVEREIGN_MEMORY_FILE,
  'C:\\IRONLINK3\\SOVEREIGN_PAIRING\\reports\\memory_braids.json',
  'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\sovereign_memory_braids.json',
  path.join(DATA_DIR, 'sovereign_memory_braids.json'),
].filter(Boolean);
const BRICK_ONE_ENGINE_ROOT = process.env.BRICK_ONE_ENGINE_ROOT || 'C:\\JGA\\BRICK_ONE';
const OASIS_BRICK_ONE_ROOT = process.env.OASIS_BRICK_ONE_ROOT || 'C:\\JGA_ENTERPRISE\\Apps\\OASIS_BRICK_ONE';
const OWNER_STUDIO_ROOT =
  process.env.JGA_OWNER_STUDIO_ROOT ||
  path.join(require('node:os').homedir(), '.codex', '.chatgpt-projects', 'g-p-6a21f44be25481918717b951937b59c0');
const BRICK_ONE_STATE_DIR = path.join(OASIS_BRICK_ONE_ROOT, 'state');
const BRICK_ONE_SHIFT_REPORTS_FILE = path.join(BRICK_ONE_STATE_DIR, 'shift_reports.json');
const BRICK_ONE_INTAKE_FILE = path.join(BRICK_ONE_STATE_DIR, 'intake_queue.json');
const BRICK_ONE_PROOF_REGISTRY_FILE = path.join(BRICK_ONE_STATE_DIR, 'proof', 'proof_registry.json');
const BRICK_ONE_RUNTIME_FILE = path.join(BRICK_ONE_STATE_DIR, 'runtime.json');
const OWNER_CONNECTIONS_FILE =
  process.env.JGA_OWNER_CONNECTIONS_FILE ||
  'C:\\JGA_ENTERPRISE\\Connectors\\Registry\\owner_connections.json';
const PROGRAM_INDEX = [
  {
    id: 'CONTROL_ROOM_PAGE',
    name: 'Main One Room Page',
    path: 'index.html',
    role: 'Primary local browser room for OASIS, OASIS Prime, AVA, Phenox Trio, StitchBridge, IRONLINK3, and proof controls.',
  },
  {
    id: 'VR_FRONTEND',
    name: 'OASIS VR Node Deck',
    path: 'vr.html',
    role: 'WebXR-capable immersive node view backed by the local OASIS API.',
  },
  {
    id: 'BRICK2_DATA_INTEGRITY_PAGE',
    name: 'Brick 2 Data Integrity',
    path: 'brick2.html',
    role: 'Local lead-prep and script room for the Brick 2 Data Integrity Stitch Brick lease tiers.',
  },
  {
    id: 'BRICK2_BROWSER_JS',
    name: 'Brick 2 Browser Runtime',
    path: 'scripts/brick2.js',
    role: 'Generates owner-gated local lead scans, USB/download packets, and call scripts.',
  },
  {
    id: 'BRICK2_USB_BUILDER',
    name: 'Brick 2 USB Kit Builder',
    path: 'Build-Brick2UsbKit.ps1',
    role: 'Builds a local download or USB-ready Brick 2 lease package without payment, delivery, or calling action.',
  },
  {
    id: 'BACKEND_API',
    name: 'Control Room Backend',
    path: 'server.js',
    role: 'Local API for health, topology, subsystem status, program inventory, and hash-linked proof events.',
  },
  {
    id: 'CONTROL_ROOM_BROWSER_JS',
    name: 'Control Room Browser Runtime',
    path: 'scripts/control-room.js',
    role: 'Connects page controls, subsystem cards, program cards, and proof ledger rendering.',
  },
  {
    id: 'CONTROL_ROOM_API_JS',
    name: 'Control Room API Client',
    path: 'scripts/control-room-api.js',
    role: 'Browser bridge to local backend endpoints with static-room fallback.',
  },
  {
    id: 'STATIC_CONTROL_ROOM_LAUNCHER',
    name: 'Static Control Room Launcher',
    path: 'Start-ControlRoom.ps1',
    role: 'Legacy local static room launcher.',
  },
  {
    id: 'FULL_VERIFY_LAUNCHER',
    name: 'Full Local Verification Launcher',
    path: 'Verify-IROONLINK3.ps1',
    role: 'Runs the local Python and Node verification checks.',
  },
  {
    id: 'WATCHDOG_PROGRAM',
    name: 'IRONCLAW3 Watchdog',
    path: 'WATCHDOG.ps1',
    role: 'Local watchdog heartbeat and proof writer.',
  },
  {
    id: 'PROTECTION_NODE_PROGRAM',
    name: 'Protection Node',
    path: 'scripts/jgaos_protection_node.py',
    role: 'Outside-OASIS local defensive protection node status, patrol, and owner-gated emergency reset.',
  },
  {
    id: 'WATCH_ROOM_PROGRAM',
    name: 'IRONLINK3 Watch Room',
    path: 'scripts/ironlink3_watch_room.py',
    role: 'Local observation room generator and knowledge-map writer.',
  },
  {
    id: 'HARDENING_PROGRAM',
    name: 'IRONLINK3 Hardening',
    path: 'scripts/ironlink3_hardening_subsystem.py',
    role: 'Report-only hash verification, mirror checks, and review capture.',
  },
  {
    id: 'SOVEREIGN_PAIRING_PROGRAM',
    name: 'Sovereign Pairing',
    path: 'scripts/ironlink3_sovereign_pairing.py',
    role: 'IRONLINK3 and Stitch Brick shared constitution, proof room, control room, and memory braids.',
  },
  {
    id: 'UAP_STITCH_PROGRAM',
    name: 'UAP Stitch Brick Adapter',
    path: 'scripts/stitchbrick_sbt800_runtime.py',
    role: 'Local-only UAP reverse-engineering source assessment and Stitch Brick checkpointing.',
  },
  {
    id: 'BCT_TOPOLOGY_PROGRAM',
    name: 'BCT Topology Engine',
    path: 'scripts/braid_topology.py',
    role: 'Braided topology, paired-node, knot, and local defensive simulation checks.',
  },
];
const ROOM_STATUS_REGISTRY = [
  {
    id: 'OASIS',
    name: 'OASIS',
    action: 'OASIS_ROOM_SYNC',
    boundary: 'LOCAL_OWNER_GATED_RUNTIME_VISIBILITY_ONLY',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Main OASIS Brick One room surface and owner-gated proof runtime visibility.',
    candidates: OASIS_STATUS_CANDIDATES,
    programs: ['CONTROL_ROOM_PAGE', 'BACKEND_API', 'FULL_VERIFY_LAUNCHER'],
  },
  {
    id: 'OASIS_PRIME',
    name: 'OASIS Prime',
    action: 'OASIS_PRIME_SYNC',
    boundary: 'LOCAL_OWNER_GATE_PRIME_CONTROL_VISIBILITY_ONLY',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Prime control layer for owner gate, proof admission, and room-to-room coordination.',
    candidates: OASIS_PRIME_STATUS_CANDIDATES,
    programs: ['BACKEND_API', 'CONTROL_ROOM_BROWSER_JS', 'FULL_VERIFY_LAUNCHER'],
  },
  {
    id: 'AVA_BRICKOS',
    name: 'AVA BrickOS',
    action: 'AVA_BRICKOS_SYNC',
    boundary: 'LOCAL_AVA_OWNER_COMMUNICATION_OPEN_NO_EXTERNAL_ACTION',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'AVA/System B local communication room for direct owner conversation, notes, verify, quarantine, and proof capture.',
    candidates: AVA_STATUS_CANDIDATES,
    programs: ['WATCHDOG_PROGRAM', 'CONTROL_ROOM_BROWSER_JS'],
  },
  {
    id: 'PHENOX_TRIO',
    name: 'Phenox Trio',
    action: 'PHENOX_TRIO_SYNC',
    boundary: 'LOCAL_STATE_ONLY_OWNER_GATED_RECOVERY',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Truth, Warrior, and Phoenix recovery trio reporting to Phenox/Phoenix Master Patrol.',
    candidates: PHENOX_TRIO_STATUS_CANDIDATES,
    programs: ['PROTECTION_NODE_PROGRAM', 'WATCHDOG_PROGRAM'],
  },
  {
    id: 'STITCHBRIDGE',
    name: 'StitchBridge',
    action: 'STITCHBRIDGE_SYNC',
    boundary: 'LOCAL_BRIDGE_VISIBILITY_NO_CONNECTOR_ACTION',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Bridge joining OASIS, IRONLINK3, Stitch Brick, UAP adapter, hardening, watch room, and sovereign memory.',
    candidates: STITCHBRIDGE_STATUS_CANDIDATES,
    programs: ['SOVEREIGN_PAIRING_PROGRAM', 'UAP_STITCH_PROGRAM', 'BCT_TOPOLOGY_PROGRAM'],
  },
  {
    id: 'IRONLINK3',
    name: 'IRONLINK3 Core',
    action: 'T800_COMMAND_SYNC',
    boundary: 'LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Compatibility core and outside-OASIS local defensive runtime bridge.',
    candidates: [
      process.env.IRONLINK3_STATUS_FILE,
      'C:\\JGA_ENTERPRISE\\Modules\\IRONLINK3\\status.json',
      'C:\\JGA_ENTERPRISE\\Proof\\IRONLINK3\\latest.json',
      path.join(DATA_DIR, 'ironlink3_status.json'),
    ].filter(Boolean),
    programs: ['PROTECTION_NODE_PROGRAM', 'WATCHDOG_PROGRAM'],
  },
  {
    id: 'UAP_REVERSE_ENGINEERING',
    name: 'UAP Reverse-Engineering Adapter',
    action: 'UAP_REVERSE_ENGINEERING_SYNC',
    boundary: 'LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Local-only source assessment, HMAC admission, Stitch Brick checkpointing, and proof mirror.',
    candidates: UAP_STATUS_CANDIDATES,
    programs: ['UAP_STITCH_PROGRAM'],
  },
  {
    id: 'IRONLINK3_HARDENING',
    name: 'IRONLINK3 Hardening',
    action: 'IRONLINK3_HARDENING_SCAN',
    boundary: 'LOCAL_REPORT_ONLY_NO_DELETE_MOVE_FIREWALL',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Report-only hash verification, mirror checks, chain validation, and review item capture.',
    candidates: HARDENING_STATUS_CANDIDATES,
    programs: ['HARDENING_PROGRAM'],
  },
  {
    id: 'IRONLINK3_WATCH_ROOM',
    name: 'IRONLINK3 Watch Room',
    action: 'IRONLINK3_WATCH_ROOM_SYNC',
    boundary: 'LOCAL_OBSERVATION_ONLY_NO_INPUT_MONITORING_NO_CREDENTIAL_CAPTURE',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Local observation room, knowledge map, explanation records, and hash-chained watch records.',
    candidates: WATCH_ROOM_STATUS_CANDIDATES,
    programs: ['WATCH_ROOM_PROGRAM', 'STATIC_CONTROL_ROOM_LAUNCHER'],
  },
  {
    id: 'SOVEREIGN_PAIRING',
    name: 'Sovereign Pairing',
    action: 'SOVEREIGN_PAIRING_SYNC',
    boundary: 'LOCAL_SOVEREIGN_NO_TRUST_X3_OWNER_GATED',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'IRONLINK3 and Stitch Brick paired by one constitution, one proof room, one control room, and owner gate.',
    candidates: SOVEREIGN_PAIRING_STATUS_CANDIDATES,
    programs: ['SOVEREIGN_PAIRING_PROGRAM'],
  },
  {
    id: 'SOVEREIGN_MEMORY_BRAIDS',
    name: 'Sovereign Memory Braids',
    action: 'STITCH_BRICK_MEMORY_BRAID_RECORD',
    boundary: 'LOCAL_SOVEREIGN_NO_TRUST_X3_OWNER_GATED',
    missingState: 'LOCAL_STATUS_NOT_REPORTED',
    role: 'Separate IRONLINK3 and Stitch Brick memory ledgers for local evidence, timeline, authority, confidence, contradiction, recovery, and relationship strands.',
    candidates: SOVEREIGN_MEMORY_CANDIDATES,
    programs: ['SOVEREIGN_PAIRING_PROGRAM'],
  },
];

function ensureDataDir(storageFile) {
  const targetDir = path.dirname(storageFile);
  fs.mkdirSync(targetDir, { recursive: true });
}

function acquireLock(storageFile, timeout = 5000) {
  const lockFile = `${storageFile}.lock`;
  const startTime = Date.now();
  
  while (Date.now() - startTime < timeout) {
    try {
      fs.writeFileSync(lockFile, process.pid.toString(), { flag: 'wx' });
      return lockFile;
    } catch {
      // File exists, wait and retry
      const fd = fs.openSync(lockFile, 'r');
      fs.closeSync(fd);
    }
  }
  
  throw new Error('Could not acquire lock within timeout');
}

function releaseLock(lockFile) {
  try {
    fs.unlinkSync(lockFile);
  } catch {
    // Already unlocked or doesn't exist
  }
}

function readLedger(storageFile) {
  ensureDataDir(storageFile);
  if (!fs.existsSync(storageFile)) {
    return [];
  }

  try {
    const raw = fs.readFileSync(storageFile, 'utf8');
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeLedger(storageFile, ledger) {
  ensureDataDir(storageFile);
  fs.writeFileSync(storageFile, JSON.stringify(ledger, null, 2));
}

// Event hashing IS the spine (spine.js): the Python-canonical form
// (sorted keys, ", " and ": " separators, raw UTF-8), proven to match the
// Castle's canonical_hash byte for byte — see the cross-check in
// VERIFICATION.md. Pre-spine events keep verifying through the spine's
// legacy compact form (flagged legacy:true, never used for new events).
function createEventHash(event) {
  return spine.createEventHash(event);
}

function readJsonIfExists(filePath) {
  try {
    if (filePath && fs.existsSync(filePath) && fs.statSync(filePath).isFile()) {
      return JSON.parse(fs.readFileSync(filePath, 'utf8'));
    }
  } catch {
    return null;
  }
  return null;
}

function statPath(filePath) {
  try {
    if (!filePath || !fs.existsSync(filePath)) {
      return null;
    }
    const stat = fs.statSync(filePath);
    return {
      exists: true,
      kind: stat.isDirectory() ? 'directory' : 'file',
      bytes: stat.isFile() ? stat.size : null,
      modifiedAt: stat.mtime.toISOString(),
    };
  } catch (error) {
    return {
      exists: false,
      kind: 'inaccessible',
      bytes: null,
      modifiedAt: null,
      error: error.message,
    };
  }
}

function createPathEvidence(id, name, filePath) {
  const stat = statPath(filePath);
  return {
    id,
    name,
    path: filePath,
    exists: Boolean(stat?.exists),
    kind: stat?.kind || 'missing',
    bytes: stat?.bytes ?? null,
    modifiedAt: stat?.modifiedAt || null,
    error: stat?.error || null,
  };
}

function recordsFrom(value, key) {
  if (Array.isArray(value)) {
    return value;
  }
  if (value && Array.isArray(value[key])) {
    return value[key];
  }
  return [];
}

function isOneOf(value, expected) {
  if (typeof value !== 'string') {
    return false;
  }
  return expected.includes(value.toLowerCase());
}

function countBy(records, predicate) {
  return records.filter(predicate).length;
}

function duplicateIds(records) {
  const counts = new Map();
  for (const record of records) {
    if (record && record.id) {
      counts.set(record.id, (counts.get(record.id) || 0) + 1);
    }
  }
  return Array.from(counts.entries())
    .filter(([, count]) => count > 1)
    .map(([id, count]) => ({ id, count }));
}

function newestTimestamp(records, fields) {
  const values = [];
  for (const record of records) {
    for (const field of fields) {
      if (record && record[field]) {
        values.push(String(record[field]));
      }
    }
  }
  values.sort();
  return values[values.length - 1] || null;
}

function providerFlag(provider, keys) {
  return keys.some((key) => {
    const value = provider?.[key];
    if (value === true) {
      return true;
    }
    if (typeof value === 'string') {
      return ['true', 'enabled', 'active', 'live', 'online', 'yes'].includes(value.toLowerCase());
    }
    return false;
  });
}

function createConnectorSummary() {
  const registry = readJsonIfExists(OWNER_CONNECTIONS_FILE);
  const providers = recordsFrom(registry, 'Providers').length
    ? recordsFrom(registry, 'Providers')
    : recordsFrom(registry, 'providers');

  return {
    registry: OWNER_CONNECTIONS_FILE,
    exists: Boolean(registry),
    providers: providers.length,
    ownerApproved: countBy(providers, (provider) => providerFlag(provider, ['OwnerApproved', 'ownerApproved', 'owner_approved'])),
    sandboxVerified: countBy(providers, (provider) => providerFlag(provider, ['SandboxVerified', 'sandboxVerified', 'sandbox_verified'])),
    liveEnabled: countBy(providers, (provider) => providerFlag(provider, ['LiveEnabled', 'liveEnabled', 'live_enabled'])),
  };
}

function createBrickOneClipStatus() {
  const shiftWrapper = readJsonIfExists(BRICK_ONE_SHIFT_REPORTS_FILE);
  const intakeWrapper = readJsonIfExists(BRICK_ONE_INTAKE_FILE);
  const proofWrapper = readJsonIfExists(BRICK_ONE_PROOF_REGISTRY_FILE);
  const runtime = readJsonIfExists(BRICK_ONE_RUNTIME_FILE);
  const shiftReports = recordsFrom(shiftWrapper, 'reports');
  const intakeRequests = recordsFrom(intakeWrapper, 'requests');
  const proofEntries = recordsFrom(proofWrapper, 'entries');
  const connectorSummary = createConnectorSummary();
  const surfaceRoots = [
    createPathEvidence('BRICK_ONE_ENGINE', 'Brick One Engine', BRICK_ONE_ENGINE_ROOT),
    createPathEvidence('OASIS_BRICK_ONE_RUNTIME', 'OASIS Brick One Runtime', OASIS_BRICK_ONE_ROOT),
    createPathEvidence('OWNER_STUDIO_PROJECT', 'Owner Studio Project', OWNER_STUDIO_ROOT),
  ];
  const stateFiles = [
    createPathEvidence('RUNTIME', 'Runtime Snapshot', BRICK_ONE_RUNTIME_FILE),
    createPathEvidence('SHIFT_REPORTS', 'Shift Reports', BRICK_ONE_SHIFT_REPORTS_FILE),
    createPathEvidence('INTAKE_QUEUE', 'Intake Queue', BRICK_ONE_INTAKE_FILE),
    createPathEvidence('PROOF_REGISTRY', 'Proof Registry', BRICK_ONE_PROOF_REGISTRY_FILE),
    createPathEvidence('OWNER_CONNECTIONS', 'Owner Connections', OWNER_CONNECTIONS_FILE),
  ];
  const duplicateShiftIds = duplicateIds(shiftReports);
  const localEvidenceReady =
    surfaceRoots.some((surface) => surface.id === 'OASIS_BRICK_ONE_RUNTIME' && surface.exists) &&
    stateFiles.some((file) => file.id === 'SHIFT_REPORTS' && file.exists) &&
    stateFiles.some((file) => file.id === 'INTAKE_QUEUE' && file.exists) &&
    stateFiles.some((file) => file.id === 'PROOF_REGISTRY' && file.exists) &&
    proofEntries.length > 0;
  const allSurfaceRootsPresent = surfaceRoots.every((surface) => surface.exists);
  const liveActionsLocked = connectorSummary.liveEnabled === 0;
  const reviewItems = [];
  if (!allSurfaceRootsPresent) {
    reviewItems.push('One or more historical Brick One surface roots are missing from disk.');
  }
  if (duplicateShiftIds.length > 0) {
    reviewItems.push('Duplicate stale shift report ids remain and must be reconciled through owner-approved recovery.');
  }
  if (!liveActionsLocked) {
    reviewItems.push('One or more connectors report live enabled and require owner review before action.');
  }
  reviewItems.push('Fresh runtime API health must be verified before this becomes live production proof.');

  return {
    id: 'JGA_BRICK_ONE_CLIP',
    state: localEvidenceReady ? 'BRICK_ONE_CLIPPED_LOCAL_EVIDENCE' : 'BRICK_ONE_CLIP_REVIEW_REQUIRED',
    jgaCompletionState:
      localEvidenceReady && liveActionsLocked
        ? 'JGA_LOCAL_CONTROL_OWNER_GATED'
        : 'JGA_LOCAL_CONTROL_REVIEW_REQUIRED',
    localEvidenceReady,
    allSurfaceRootsPresent,
    productionProof: false,
    externalActionsEnabled: false,
    ownerApprovalRequiredForProduction: true,
    boundary: 'LOCAL_EVIDENCE_CLIP_ONLY_NO_PAYMENT_DELIVERY_DEPLOYMENT_OR_CONNECTOR_ACTION',
    runtimeSnapshot: runtime
      ? {
          url: runtime.url || null,
          port: runtime.port || null,
          startedUtc: runtime.started_utc || runtime.startedAt || null,
        }
      : null,
    shifts: {
      total: shiftReports.length,
      ownerApproved: countBy(shiftReports, (report) => isOneOf(report.status, ['owner_approved', 'approved'])),
      ownerReviewRequired: countBy(shiftReports, (report) => isOneOf(report.status, ['owner_review_required', 'review_required'])),
      pendingDecision: countBy(
        shiftReports,
        (report) => report.next_owner_decision && report.next_owner_decision !== 'none_pending'
      ),
      duplicateIds: duplicateShiftIds,
      newestCreatedUtc: newestTimestamp(shiftReports, ['created_utc', 'createdAt', 'timestamp']),
    },
    intake: {
      total: intakeRequests.length,
      approved: countBy(intakeRequests, (request) => isOneOf(request.status, ['approved', 'owner_approved'])),
      pending: countBy(intakeRequests, (request) => !isOneOf(request.status, ['approved', 'owner_approved', 'closed', 'rejected'])),
      approvedIds: intakeRequests
        .filter((request) => isOneOf(request.status, ['approved', 'owner_approved']))
        .map((request) => request.id)
        .filter(Boolean),
    },
    proof: {
      entries: proofEntries.length,
      newestLedgerTs: newestTimestamp(proofEntries, ['ledger_ts', 'created_utc', 'createdAt', 'timestamp']),
    },
    connectors: connectorSummary,
    surfaceRoots,
    stateFiles,
    reviewItems,
  };
}

function createUapReverseEngineeringStatus() {
  for (const candidate of UAP_STATUS_CANDIDATES) {
    const status = readJsonIfExists(candidate);
    if (status) {
      return {
        available: true,
        statusFile: candidate,
        boundary: 'LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK',
        externalActionsEnabled: false,
        inboundApiEnabled: false,
        status,
      };
    }
  }

  return {
    available: false,
    statusFile: null,
    boundary: 'LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK',
    externalActionsEnabled: false,
    inboundApiEnabled: false,
    message: 'UAP reverse-engineering Stitch Brick adapter has not reported an installed status yet.',
  };
}

function createLocalSubsystemStatus(candidates, missingMessage) {
  for (const candidate of candidates) {
    const status = readJsonIfExists(candidate);
    if (status) {
      return {
        available: true,
        statusFile: candidate,
        boundary: status.boundary || 'LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK',
        externalActionsEnabled: Boolean(status.external_actions_enabled),
        inboundApiEnabled: Boolean(status.inbound_api_enabled || status.public_listener_enabled),
        status,
      };
    }
  }

  return {
    available: false,
    statusFile: null,
    boundary: 'LOCAL_OBSERVATION_ONLY',
    externalActionsEnabled: false,
    inboundApiEnabled: false,
    message: missingMessage,
  };
}

function firstJsonStatus(candidates) {
  for (const candidate of candidates) {
    const status = readJsonIfExists(candidate);
    if (status) {
      return { statusFile: candidate, status };
    }
  }
  return { statusFile: null, status: null };
}

function statusState(status, fallback) {
  if (!status || typeof status !== 'object') {
    return fallback;
  }
  return (
    status.state ||
    status.State ||
    status.status ||
    status.status_text ||
    status.mode ||
    fallback
  );
}

function enabledFlag(status, keys) {
  if (!status || typeof status !== 'object') {
    return false;
  }
  return keys.some((key) => {
    const value = status[key];
    if (value === true) {
      return true;
    }
    if (typeof value === 'string') {
      return ['true', 'enabled', 'active', 'live', 'online'].includes(value.toLowerCase());
    }
    return false;
  });
}

function createRegisteredSubsystemStatus(entry) {
  const { statusFile, status } = firstJsonStatus(entry.candidates || []);
  const boundary =
    (status && (status.boundary || status.Boundary || status.mode_boundary)) ||
    entry.boundary;
  const externalActionsEnabled = enabledFlag(status, [
    'external_actions_enabled',
    'externalActionsEnabled',
    'connector_actions_enabled',
    'connectorActionsEnabled',
    'LiveEnabled',
    'live_enabled',
  ]);
  const inboundApiEnabled = enabledFlag(status, [
    'inbound_api_enabled',
    'inboundApiEnabled',
    'public_listener_enabled',
    'publicListenerEnabled',
  ]);

  return {
    id: entry.id,
    name: entry.name,
    action: entry.action,
    role: entry.role,
    boundary,
    state: statusState(status, entry.missingState),
    wired: true,
    available: Boolean(status),
    statusFile,
    externalActionsEnabled,
    inboundApiEnabled,
    localOnly: !externalActionsEnabled && !inboundApiEnabled,
    programs: entry.programs || [],
    status: status || undefined,
  };
}

function createProgramIndexStatus() {
  const staticRoot = path.resolve(STATIC_ROOT);
  const programs = PROGRAM_INDEX.map((program) => {
    const resolved = path.resolve(STATIC_ROOT, program.path);
    const insideRoot = resolved === staticRoot || resolved.startsWith(`${staticRoot}${path.sep}`);
    let exists = false;
    let kind = 'blocked';
    let bytes = null;
    if (insideRoot && fs.existsSync(resolved)) {
      const stat = fs.statSync(resolved);
      exists = true;
      kind = stat.isDirectory() ? 'directory' : 'file';
      bytes = stat.size;
    } else if (insideRoot) {
      kind = 'missing';
    }

    return {
      ...program,
      exists,
      kind,
      bytes,
      boundary: 'LOCAL_FILE_INVENTORY_ONLY',
    };
  });

  return {
    boundary: 'LOCAL_FILE_INVENTORY_ONLY',
    externalActionsEnabled: false,
    inboundApiEnabled: false,
    programs,
    present: programs.filter((program) => program.exists).length,
    total: programs.length,
  };
}

function loadSourceTopology() {
  return readJsonIfExists(TOPOLOGY_FILE) || {};
}

function createUnityStatus() {
  const subsystems = ROOM_STATUS_REGISTRY.map(createRegisteredSubsystemStatus);
  const programIndex = createProgramIndexStatus();
  const sourceTopology = loadSourceTopology();
  const wiredLocalOnly = subsystems.every((subsystem) => subsystem.wired && subsystem.localOnly);
  const allProgramsPresent = programIndex.present === programIndex.total;
  const reviewItems = [];
  if (!wiredLocalOnly) {
    reviewItems.push('One or more rooms reported an external or inbound action path.');
  }
  if (!allProgramsPresent) {
    reviewItems.push('One or more local programs are missing from the OASIS inventory.');
  }
  return {
    id: 'OASIS_UNITY_CONTROL_ROOM',
    name: 'OASIS Unity Control Room',
    state: wiredLocalOnly ? 'LOCAL_UNITY_WIRED' : 'LOCAL_UNITY_REVIEW_REQUIRED',
    boundary: 'LOCAL_CONTROL_VISIBILITY_ONLY_NO_EXTERNAL_ACTION',
    externalActionsEnabled: false,
    inboundApiEnabled: false,
    connectorActionsEnabled: false,
    ownerGateRequired: true,
    trustRule: 'NO_TRUST_WITHOUT_VERIFY_VALIDATE_CERTIFY_X3_AND_OWNER_SCOPE',
    connectedRooms: subsystems.filter((subsystem) => subsystem.wired).length,
    reportingRooms: subsystems.filter((subsystem) => subsystem.available).length,
    totalRooms: subsystems.length,
    readiness: {
      state: wiredLocalOnly && allProgramsPresent ? 'LOCAL_OASIS_FINISHED' : 'LOCAL_OASIS_REVIEW_REQUIRED',
      localComplete: wiredLocalOnly && allProgramsPresent,
      wiredLocalOnly,
      allProgramsPresent,
      productionProof: false,
      ownerApprovalRequiredForProduction: true,
      externalActionsEnabled: false,
      inboundApiEnabled: false,
      reviewItems,
    },
    subsystems,
    programIndex,
    sourceTopology: {
      name: sourceTopology.name || 'JGAOS2026-GIF Outside-OASIS Protection Node System',
      version: sourceTopology.version || 'unknown',
      roomUnity: sourceTopology.room_unity || null,
    },
  };
}

function cleanText(value, fallback = '', maxLength = 1800) {
  if (typeof value !== 'string') {
    return fallback;
  }
  return value.replace(/\s+/g, ' ').trim().slice(0, maxLength);
}

function splitSourceNotes(value) {
  if (Array.isArray(value)) {
    return value.map((item) => cleanText(String(item), '', 280)).filter(Boolean).slice(0, 10);
  }
  return cleanText(value, '', 1600)
    .split(/[,;\n]/)
    .map((item) => cleanText(item, '', 280))
    .filter(Boolean)
    .slice(0, 10);
}

function compactLocation(payload) {
  const parts = [
    cleanText(payload.town, '', 80),
    cleanText(payload.county, '', 80) ? `${cleanText(payload.county, '', 80)} County` : '',
    cleanText(payload.state, '', 40),
    cleanText(payload.zip, '', 20),
  ].filter(Boolean);
  return parts.join(', ') || 'target market';
}

function inferBrick2Needs(payload) {
  const industry = cleanText(payload.industry, 'business', 80);
  const combined = [
    payload.industry,
    payload.businessName,
    payload.onlineNotes,
    payload.pastNeeds,
    payload.presentNeeds,
    payload.futureNeeds,
  ].map((value) => cleanText(value, '', 1800).toLowerCase()).join(' ');
  const needs = [];

  const addNeed = (id, label, reason) => {
    if (!needs.some((need) => need.id === id)) {
      needs.push({ id, label, reason });
    }
  };

  if (/restaurant|retail|shop|store|salon|gym|wellness|clinic/.test(combined)) {
    addNeed('CUSTOMER_RECORDS', 'Customer and appointment record integrity', `${industry} teams can lose revenue when customer records, schedules, or receipts cannot be proven current.`);
  }
  if (/invoice|payment|stripe|quickbooks|bookkeeping|account|tax|payroll/.test(combined)) {
    addNeed('MONEY_RECORDS', 'Invoice, payment, and accounting proof', 'Financial records need dated, recoverable evidence before disputes, tax work, insurance review, or ownership handoff.');
  }
  if (/construction|contractor|manufacturing|warehouse|inventory|parts|equipment/.test(combined)) {
    addNeed('OPERATIONS_FILES', 'Job, inventory, and operations file control', 'Operations files need a clear owner, version, and restore path before teams can rely on them.');
  }
  if (/health|legal|insurance|audit|compliance|hipaa|policy|claim|license/.test(combined)) {
    addNeed('COMPLIANCE_BINDER', 'Compliance and audit evidence binder', 'Regulated or insurance-sensitive work needs proof that critical records are complete, dated, and recoverable.');
  }
  if (/move|growth|expand|new location|hiring|future|migration|software|ai|automation/.test(combined)) {
    addNeed('EXPANSION_READINESS', 'Expansion and migration readiness', 'Growth makes weak file ownership, backup age, and vendor access problems show up faster.');
  }
  if (/review|complaint|lost|missing|ransom|breach|hack|down|delete|corrupt|crash/.test(combined)) {
    addNeed('RECOVERY_PROOF', 'Recovery and tamper-evidence proof', 'Past loss, complaints, outages, or corruption signals justify a proof-first recovery plan.');
  }

  addNeed('BASELINE_HASH_PROOF', 'Critical file hash manifest', 'Brick 2 starts with a baseline so the business can prove what changed, when, and why.');
  addNeed('RESTORE_DRILL', 'Backup and restore drill evidence', 'A backup is not trusted until a restore has been tested and logged.');
  return needs.slice(0, 7);
}

function createBrick2ResearchPlan(payload) {
  const state = cleanText(payload.state, 'STATE', 40);
  const county = cleanText(payload.county, 'COUNTY', 80);
  const town = cleanText(payload.town, 'TOWN', 80);
  const zip = cleanText(payload.zip, 'ZIP', 20);
  const industry = cleanText(payload.industry, 'businesses', 90);
  const location = compactLocation(payload);
  const publicUrls = splitSourceNotes(payload.publicUrls);

  return {
    location,
    inputs: { state, county, town, zip, industry },
    sourceNotes: publicUrls,
    manualSourceChecklist: [
      'Secretary of State business search',
      'county clerk or assessor records',
      'town and county chamber directories',
      'business website and published service pages',
      'public review themes and local news',
      'job posts, expansion notices, vendor pages, and public insurance or compliance language',
    ],
    researchQueries: [
      `${industry} in ${town} ${state} ${zip}`,
      `${county} County ${state} ${industry} business directory`,
      `${town} ${state} chamber of commerce ${industry}`,
      `${zip} ${industry} data backup records compliance`,
      `${town} ${industry} cyber insurance backup restore proof`,
      `${county} County ${state} small business ransomware recovery files`,
    ],
    scanBoundary: 'Manual public research only. The local Brick 2 scan does not scrape websites or call businesses.',
  };
}

function recommendBrick2Tier(needs, payload) {
  const combined = [
    payload.industry,
    payload.onlineNotes,
    payload.pastNeeds,
    payload.presentNeeds,
    payload.futureNeeds,
  ].map((value) => cleanText(value, '', 1800).toLowerCase()).join(' ');
  let tierId = 'BRICK2_TIER_1_SEED';
  if (needs.length >= 4 || /invoice|payment|audit|insurance|migration|software/.test(combined)) {
    tierId = 'BRICK2_TIER_2_PROOF_BRAID';
  }
  if (needs.length >= 5 || /expand|multi|location|vendor|compliance|ai|automation|ransom|breach|recover/.test(combined)) {
    tierId = 'BRICK2_TIER_3_OPERATIONS_GUARD';
  }
  if (/enterprise|multiple locations|multi-location|department|franchise|chain|regulated|hipaa|legal/.test(combined)) {
    tierId = 'BRICK2_TIER_4_ENTERPRISE_SPINE';
  }
  return BRICK2_DATA_INTEGRITY_SYSTEM.leaseTiers.find((tier) => tier.id === tierId) || BRICK2_DATA_INTEGRITY_SYSTEM.leaseTiers[0];
}

function createBrick2Scripts(payload, needs, researchPlan, recommendedTier) {
  const businessName = cleanText(payload.businessName, 'your business', 120);
  const contactRole = cleanText(payload.contactRole, 'owner or operations lead', 100);
  const industry = cleanText(payload.industry, 'business', 90);
  const location = researchPlan.location;
  const strongestNeed = needs[0]?.label || 'data integrity proof';
  const past = cleanText(payload.pastNeeds, 'records, backups, or file ownership may not have been checked recently', 320);
  const present = cleanText(payload.presentNeeds, 'the business depends on customer, money, job, and vendor records today', 320);
  const future = cleanText(payload.futureNeeds, 'growth, insurance, audits, or system changes will need stronger proof', 320);
  const needLines = needs.slice(0, 4).map((need, index) => `${index + 1}. ${need.label}: ${need.reason}`);

  return {
    aToBPath: [
      `A: ${businessName} has business records that must be trusted before decisions, claims, handoffs, or recovery.`,
      `Bridge: Brick 2 leases a Stitch Brick tier that checks ownership, file integrity, backup age, restore proof, and evidence gaps with the same proof-first discipline as Brick One.`,
      `B: ${businessName} gets the ${recommendedTier.name}, delivered by local download or USB, with a dated proof packet and owner-reviewed action list.`,
    ],
    humanCallScript: [
      `Hi, is this the ${contactRole} for ${businessName}?`,
      `I am calling about leasing the Brick 2 Data Integrity Stitch Brick for ${industry} businesses in ${location}.`,
      `The reason I chose your business is this fit signal: ${strongestNeed}.`,
      `Past signal: ${past}.`,
      `Present signal: ${present}.`,
      `Future signal: ${future}.`,
      `The fit tier is ${recommendedTier.name}. It is a lease, not an automatic charge: download or USB delivery, proof packet, and owner-reviewed scope.`,
      `The offer is simple: we lease the Stitch Brick tier that proves what files matter, what changed, whether backups restore, and what needs owner approval.`,
      `Would it make sense to do a short integrity review and show you the proof packet before any lease starts?`,
    ].join('\n'),
    aiCallScript: [
      `Disclosure first: This is an AI-assisted call prepared for JGA/OASIS Brick 2 Data Integrity. Continue only where consent, do-not-call review, and owner approval are complete.`,
      `Opening: I am reaching out about a leased Stitch Brick Data Integrity tier for ${businessName}.`,
      `Reason: Public or provided information suggests ${strongestNeed.toLowerCase()} may matter for your next step.`,
      `Value: ${recommendedTier.name} creates a portable proof packet for critical files, backups, restore drills, access review, and future readiness.`,
      `Question: Who handles records, backups, and recovery proof for ${businessName}?`,
      `Next step: Offer a human follow-up and never collect payment, credentials, private files, or sensitive data on this call. Lease charge and delivery require owner approval.`,
    ].join('\n'),
    needBrief: needLines,
    leasePitch: `${recommendedTier.name}: ${recommendedTier.customerFit}`,
  };
}

function createBrick2Scan(payload) {
  const normalized = {
    businessName: cleanText(payload.businessName, 'Target Business', 120),
    contactRole: cleanText(payload.contactRole, 'owner or operations lead', 100),
    industry: cleanText(payload.industry, 'business', 90),
    state: cleanText(payload.state, '', 40),
    county: cleanText(payload.county, '', 80),
    town: cleanText(payload.town, '', 80),
    zip: cleanText(payload.zip, '', 20),
    publicUrls: splitSourceNotes(payload.publicUrls),
    onlineNotes: cleanText(payload.onlineNotes, '', 1400),
    pastNeeds: cleanText(payload.pastNeeds, '', 700),
    presentNeeds: cleanText(payload.presentNeeds, '', 700),
    futureNeeds: cleanText(payload.futureNeeds, '', 700),
  };
  const researchPlan = createBrick2ResearchPlan(normalized);
  const needs = inferBrick2Needs(normalized);
  const recommendedTier = recommendBrick2Tier(needs, normalized);
  const scripts = createBrick2Scripts(normalized, needs, researchPlan, recommendedTier);
  const createdAt = new Date().toISOString();

  return {
    id: `BRICK2-SCAN-${createdAt.replace(/[-:.TZ]/g, '').slice(0, 14)}`,
    createdAt,
    systemId: BRICK2_DATA_INTEGRITY_SYSTEM.id,
    state: 'LOCAL_SCAN_READY_FOR_OWNER_REVIEW',
    boundary: BRICK2_BOUNDARY,
    externalActionsEnabled: false,
    automaticCallsEnabled: false,
    automaticDialingEnabled: false,
    automaticLeaseChargeEnabled: false,
    automaticDeliveryEnabled: false,
    webScanPerformed: false,
    ownerGateRequired: true,
    normalized,
    researchPlan,
    needs,
    recommendedTier,
    scripts,
    downloadPacket: {
      filename: `BRICK2_DATA_INTEGRITY_${normalized.businessName.replace(/[^A-Za-z0-9]+/g, '_').replace(/^_|_$/g, '') || 'LEAD'}.json`,
      usbFolder: 'BRICK2_DATA_INTEGRITY_USB_KIT',
      includeSystem: ['brick2.html', 'scripts/brick2.js', 'styles/brick2.css', 'docs/BRICK2_DATA_INTEGRITY_LEASE_KIT.md', 'Build-Brick2UsbKit.ps1'],
    },
  };
}

// Re-hash every event in a ledger and re-check every prevHash link.
// Delegates to the spine (spine.js) — the same check /api/braid/verify
// and /api/spine/verify perform, reused here so admission CERTIFY earns
// its verdict. Returns { ok, checked, brokenIndices, legacyCount, links }.
function verifyLedgerChain(ledger) {
  return spine.verifyLedgerChain(ledger);
}

// Escape markup at the storage boundary (red-team finding, Nov 24):
// event fields are stored escaped, never verbatim, so a stored
// "<script>..." can never execute if a room ever renders ledger details
// as HTML. Rooms render via textContent today, so this is defence in
// depth — the stored form is the escaped form.
function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function sha256Hex(text) {
  return `sha256:${createHash('sha256').update(text).digest('hex')}`;
}

// X3 admission with REAL verification. Each pass re-runs its check against
// live state; a check that cannot be verified reports pass:false ("NOT
// VERIFIED") instead of passing. Output shape is unchanged for the pages
// (rule / requiredPasses / passes[{name, pass, method, hash}] / trustedAfter)
// plus a human-readable `detail` per pass and a top-level `allPassed`.
//   VERIFY   — the canonical payload itself: action/details types and
//              length limits, boundary constant, and a fresh SHA-256 of the
//              exact canonical bytes (never a length label).
//   VALIDATE — boundary is LOCAL_ONLY and the prevHash link re-checks: the
//              previous event's hash is recomputed from its stored fields
//              and must match both the stored hash and the prevHash this
//              event will carry (GENESIS + empty ledger for the first event).
//   CERTIFY  — the whole ledger chain the event joins is re-hashed link by
//              link; any broken hash or link fails the pass. Without a
//              ledger to check, the pass is NOT VERIFIED.
function createAdmission(action, details, context = {}) {
  const boundary = 'LOCAL_ONLY_NO_EXTERNAL_ACTION';
  const subject = {
    roomVersion: 'JGAOS2026-GIF-ONE-ROOM-V1',
    action,
    details,
    boundary,
  };
  const subjectText = spine.canonicalJson(subject);
  const subjectHash = sha256Hex(subjectText);

  const verifyOk =
    typeof action === 'string' &&
    action.trim().length > 0 &&
    action.length <= 200 &&
    typeof details === 'string' &&
    details.length <= 4000 &&
    subjectText.length > 0;
  const verifyPass = {
    name: 'VERIFY',
    pass: verifyOk,
    method: 'canonical_payload_rehashed',
    hash: subjectHash,
    detail: verifyOk
      ? 'Canonical payload present, within limits, and SHA-256 recomputed from its exact bytes.'
      : 'NOT VERIFIED: action must be a non-empty string (max 200 chars) and details a string (max 4000 chars).',
  };

  let validateOk = false;
  let validateHash = 'none';
  let validateDetail = '';
  const previous = context.previous || null;
  if (context.isGenesis) {
    validateHash = 'GENESIS';
    if (context.prevHash === 'GENESIS' && Array.isArray(context.ledger) && context.ledger.length === 0) {
      validateOk = true;
      validateDetail = 'Genesis event: prevHash GENESIS and the ledger is empty — no prior link to check.';
    } else {
      validateDetail = 'NOT VERIFIED: genesis requires prevHash GENESIS and an empty ledger.';
    }
  } else if (previous && typeof previous.hash === 'string' && context.prevHash) {
    const { hash: _prevStoredHash, ...prevRest } = previous;
    const recomputedPrevHash = createEventHash(prevRest);
    // A pre-spine head carries the legacy compact hash; accept either
    // form here, exactly as the spine chain verify does.
    const legacyPrevHash = spine.legacyEventHash(prevRest);
    validateHash = recomputedPrevHash;
    if ((recomputedPrevHash === previous.hash || legacyPrevHash === previous.hash) && context.prevHash === previous.hash) {
      validateOk = true;
      validateDetail = 'Previous event hash recomputed from its stored fields and matches; prevHash link confirmed.';
    } else {
      validateDetail = 'NOT VERIFIED: previous event hash does not recompute, or the prevHash link does not match it.';
    }
  } else {
    validateDetail = 'NOT VERIFIED: no previous event was supplied, so the prevHash link cannot be re-checked.';
  }
  const validatePass = {
    name: 'VALIDATE',
    pass: validateOk,
    method: 'boundary_and_prev_link_rechecked',
    hash: validateHash,
    detail: validateDetail,
  };

  let certifyOk = false;
  let certifyHash = 'none';
  let certifyDetail = '';
  if (Array.isArray(context.ledger)) {
    const chain = verifyLedgerChain(context.ledger);
    certifyHash = sha256Hex(context.ledger.map((event) => (event && event.hash) || '').join('|'));
    if (chain.ok) {
      certifyOk = true;
      certifyDetail = `Ledger chain re-hashed link by link: ${chain.checked} event(s) checked, 0 broken.`;
    } else {
      certifyDetail = `NOT VERIFIED: ledger chain re-hash found ${chain.brokenIndices.length} broken link(s) at index ${chain.brokenIndices.join(', ')}.`;
    }
  } else {
    certifyDetail = 'NOT VERIFIED: no ledger was supplied, so the chain cannot be re-hashed.';
  }
  const certifyPass = {
    name: 'CERTIFY',
    pass: certifyOk,
    method: 'ledger_chain_rehashed',
    hash: certifyHash,
    detail: certifyDetail,
  };

  return {
    rule: 'VERIFY_VALIDATE_CERTIFY_X3',
    requiredPasses: 3,
    passes: [verifyPass, validatePass, certifyPass],
    allPassed: verifyOk && validateOk && certifyOk,
    trustedAfter: 'VERIFY+VALIDATE+CERTIFY',
  };
}

function createGenesis(context = {}) {
  const createdAt = new Date().toISOString();
  const details = 'JGAOS2026-GIF One Room initialized with backend proof controls.';
  const event = {
    id: 'JGAOS-GENESIS-0001',
    roomVersion: 'JGAOS2026-GIF-ONE-ROOM-V1',
    createdAt,
    actor: 'System',
    action: 'GENESIS',
    boundary: 'LOCAL_ONLY_NO_EXTERNAL_ACTION',
    details,
    admission: createAdmission('GENESIS', details, {
      isGenesis: true,
      prevHash: 'GENESIS',
      ledger: Array.isArray(context.ledger) ? context.ledger : undefined,
    }),
    prevHash: 'GENESIS',
  };
  event.hash = createEventHash(event);
  return event;
}

function loadLedger(storageFile) {
  const ledger = readLedger(storageFile);
  if (ledger.length > 0) {
    return ledger;
  }

  const genesis = createGenesis({ ledger });
  writeLedger(storageFile, [genesis]);
  return [genesis];
}

function appendEvent(storageFile, action, details, actor, extraFields) {
  let lockFile = null;
  try {
    lockFile = acquireLock(storageFile);
    const ledger = loadLedger(storageFile);
    // Immune quarantine, fail-closed: a broken chain refuses new appends
    // until the ledger file is restored outside the server. Detection
    // runs on every append so a tamper is caught here, not just on read.
    const detection = immune.detect(ledger);
    if (detection.quarantined) {
      throw Object.assign(
        new Error(`Ledger is quarantined: spine verify failed (${detection.brokenCount} broken link(s)) — restore the ledger file before appending`),
        { code: 'LEDGER_QUARANTINED' }
      );
    }
    const previous = ledger[ledger.length - 1];
    const createdAt = new Date().toISOString();
    // Escape markup at the storage boundary, BEFORE admission + hashing,
    // so the admission covers exactly what is stored.
    const safeAction = escapeHtml(action);
    const safeDetails = escapeHtml(details || `${action} recorded by backend API.`);
    const safeActor = escapeHtml(actor || 'Owner');
    const admission = createAdmission(safeAction, safeDetails, {
      previous,
      prevHash: previous.hash,
      ledger,
    });
    const event = {
      id: `JGAOS-${createdAt.replace(/[-:.TZ]/g, '').slice(0, 14)}-${String(ledger.length + 1).padStart(4, '0')}`,
      roomVersion: 'JGAOS2026-GIF-ONE-ROOM-V1',
      createdAt,
      actor: safeActor,
      action: safeAction,
      boundary: 'LOCAL_ONLY_NO_EXTERNAL_ACTION',
      details: safeDetails,
      admission,
      prevHash: previous.hash,
    };
    // Optional attribution (AVA answers only): the caller supplies the
    // object; no other extra fields are accepted, so nothing here can
    // override the event's own id, hash, or prevHash.
    if (extraFields && typeof extraFields.attribution === 'object' && extraFields.attribution !== null) {
      event.attribution = extraFields.attribution;
    }
    event.hash = createEventHash(event);
    // Six-layer spine gate (spine.js, adapted from bct-reference gate.py):
    // a refused layer means the event is never written.
    const gate = spine.gateLedgerEvent(event, {
      headHash: previous.hash,
      knownIds: new Set(ledger.map((entry) => entry.id)),
    });
    if (!gate.ok) {
      throw Object.assign(
        new Error(`Spine gate refused append at layer ${gate.layer}: ${gate.reason}`),
        { code: 'SPINE_GATE_REFUSED' }
      );
    }
    const nextLedger = [...ledger, event];
    writeLedger(storageFile, nextLedger);
    return { event, ledger: nextLedger };
  } finally {
    if (lockFile) {
      releaseLock(lockFile);
    }
  }
}

const topology = {
  nodes: [
    {
      id: 'OASIS',
      name: 'OASIS',
      role: 'Main one-room OASIS surface for owner-gated proof controls, local runtime visibility, and evidence routing.',
      state: 'LOCAL_UNITY_NODE',
      command: true,
    },
    {
      id: 'OASIS_PRIME',
      name: 'OASIS Prime',
      role: 'Prime controller for owner gate, room-to-room coordination, and X3 data admission before trust.',
      state: 'PRIME_CONTROL_VISIBILITY',
      command: true,
    },
    {
      id: 'AVA_BRICKOS',
      name: 'AVA BrickOS',
      role: 'Open local owner communication surface for AVA conversation, notes, verify, quarantine, and proof capture.',
      state: 'OWNER_AVA_COMMUNICATION_OPEN_LOCAL',
      command: true,
    },
    {
      id: 'PHENOX_TRIO',
      name: 'Phenox Trio',
      role: 'Truth, Warrior, and Phoenix recovery trio for local-state verification, containment, restoration, and proof.',
      state: 'OWNER_GATED_RECOVERY_TRIO',
      command: true,
    },
    {
      id: 'STITCHBRIDGE',
      name: 'StitchBridge',
      role: 'Local bridge joining OASIS, OASIS Prime, AVA, IRONLINK3, Stitch Brick, Watch Room, hardening, UAP, and sovereign memory.',
      state: 'LOCAL_BRIDGE_WIRED',
      command: true,
    },
    {
      id: 'PHOENIX_MASTER',
      name: 'Phoenix Master Node',
      role: 'Master reporting node for Qubix pairs, Phoenix Patrol, and Phoenix Triad emergency flow.',
      state: 'MASTER_REPORTING',
      command: true,
    },
    {
      id: 'SBT800',
      name: 'SBT800 / T800 Command',
      role: 'Top command node for the outside-OASIS protection braid.',
      state: 'LEADS_CHAIN',
      command: true,
    },
    {
      id: 'SB688',
      name: 'SB688 Immune Spine',
      role: 'Sovereign cryptographic immune doctrine: verify before trust.',
      state: 'SOURCE_BACKED',
    },
    {
      id: 'SB689',
      name: 'SB689 Owner Sovereignty',
      role: 'Owner gate, quarantine, and no unverified state becomes trusted state.',
      state: 'SOURCE_BACKED',
    },
    {
      id: 'SB699',
      name: 'SB699 Lineage Bridge',
      role: 'Owner-named lineage node retained as source-pending until verified files are loaded.',
      state: 'SOURCE_PENDING',
    },
    {
      id: 'SB712',
      name: 'SB712 Runtime Spine',
      role: 'Ledger, health, checkpoints, rollback, recovery, and low-resource compatibility.',
      state: 'SOURCE_BACKED',
    },
    {
      id: 'SB-T-800',
      name: 'SB-T-800 NodeGuard',
      role: 'Defensive node commander for patrol, isolation, and proof capture.',
      state: 'LOCAL_STATUS_VERIFIED',
      command: true,
    },
    {
      id: 'IRONCLAW3',
      name: 'IRONCLAW3 Watchdog',
      role: 'Public label for the IRONLINK3 compatibility core and one-room proof path.',
      state: 'LOCAL_STATUS_VERIFIED',
    },
    {
      id: 'UAP_REVERSE_ENGINEERING',
      name: 'UAP Reverse-Engineering Adapter',
      role: 'Source-zip assessment, HMAC envelope admission, Stitch Brick checkpointing, quarantine, and proof mirror for local IRONLINK3 use.',
      state: 'LOCAL_ONLY_ADAPTER',
    },
    {
      id: 'IRONLINK3_HARDENING',
      name: 'IRONLINK3 Hardening Subsystem',
      role: 'Report-only hash verification, mirror checks, chain validation, and review item capture.',
      state: 'REPORT_ONLY_HARDENING',
    },
    {
      id: 'IRONLINK3_WATCH_ROOM',
      name: 'IRONLINK3 Watch Room',
      role: 'Own room for local observation, knowledge map, explanations, and hash-chained watch records.',
      state: 'LOCAL_OBSERVATION_ROOM',
    },
    {
      id: 'SOVEREIGN_PAIRING',
      name: 'IRONLINK3 / Stitch Brick Sovereign Pair',
      role: 'Paired sovereign systems bound by one constitution, one proof room, one control room, no-trust X3 admission, and owner gate.',
      state: 'SOVEREIGN_PAIR',
    },
    {
      id: 'SOVEREIGN_MEMORY_BRAIDS',
      name: 'Sovereign Memory Braids',
      role: 'Separate IRONLINK3 and Stitch Brick memory ledgers storing local evidence, timeline, authority, confidence, contradiction, recovery, and project relationship strands.',
      state: 'SEPARATE_MEMORY_BRAIDS',
    },
  ],
  pairs: [
    {
      pair: 'QUBIX-PAIR-01',
      nodes: ['CLEANER', 'COOLER'],
      mission: 'Cleaner clears owned temporary debris; Cooler watches resources and heat pressure.',
      reportsTo: 'PHOENIX_MASTER',
    },
    {
      pair: 'QUBIX-PAIR-02',
      nodes: ['FIXER', 'BUILDER'],
      mission: 'Fixer restores broken local state; Builder rebuilds approved dependencies and structure.',
      reportsTo: 'PHOENIX_MASTER',
    },
    {
      pair: 'QUBIX-PAIR-03',
      nodes: ['VERIFIER', 'CERTIFIER'],
      mission: 'Verifier checks evidence; Certifier admits only Verify → Validate → Certify X3 data.',
      reportsTo: 'PHOENIX_MASTER',
    },
    {
      pair: 'QUBIX-PAIR-04',
      nodes: ['WARRIOR', 'SETBACK'],
      mission: 'Warrior contains breaks; Setback performs owner-gated local rollback/reset only.',
      reportsTo: 'PHOENIX_MASTER',
    },
    {
      pair: 'QUBIX-PAIR-05',
      nodes: ['HUNTER', 'CHECKER'],
      mission: 'Hunter performs read-only discovery; Checker verifies findings and fails closed without X3 proof.',
      reportsTo: 'PHOENIX_MASTER',
    },
  ],
};

// JSON body limits — an unbounded body could exhaust memory, so every POST
// route reads through readJsonBody() and rejects oversized payloads with 413
// instead of accumulating them forever.
const MAX_JSON_BODY_BYTES = 1024 * 1024; // 1 MiB
const MAX_EVENT_ACTION_CHARS = 200;
const MAX_EVENT_DETAILS_CHARS = 4000;
const MAX_EVENT_ACTOR_CHARS = 120;
const MAX_AVA_MESSAGE_CHARS = 4000;
const MAX_RENTAL_BUSINESS_TYPE_CHARS = 200;
const MAX_RENTAL_EMAIL_CHARS = 254;

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    let settled = false;
    let tooLarge = false;
    req.on('data', (chunk) => {
      if (settled) return;
      if (tooLarge) return; // keep draining, but stop storing
      body += chunk;
      if (Buffer.byteLength(body, 'utf8') > MAX_JSON_BODY_BYTES) {
        tooLarge = true;
        body = '';
      }
    });
    req.on('end', () => {
      if (settled) return;
      settled = true;
      if (tooLarge) {
        reject(Object.assign(new Error('request body too large'), { code: 'BODY_TOO_LARGE' }));
        return;
      }
      if (!body) {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(body));
      } catch (_parseError) {
        reject(Object.assign(new Error('invalid json body'), { code: 'INVALID_JSON' }));
      }
    });
    req.on('error', (error) => {
      if (!settled) {
        settled = true;
        reject(error);
      }
    });
  });
}

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function createServer(options = {}) {
  const storageFile = options.storageFile ? path.resolve(__dirname, options.storageFile) : DEFAULT_STORAGE_FILE;
  const supabase = options.supabaseRepository || createSupabaseRepository({ env: options.env, client: options.supabaseClient });
  // Immune self-test runs once per process, in the background, on server
  // start. It never blocks startup: until it finishes, /api/health
  // reports it as "starting", then "ran" (64/64 expected) or "not-run"
  // with the reason. See immune.js.
  immune.startFabricSelfTest();

  // --- Supabase mirror: which backend is actually serving -----------------
  // servingState is the backend that served the most recent ledger read
  // or write: 'supabase' | 'local-json' | null (null = configured but no
  // ledger operation has served data yet; reachable/lastRead in the
  // backend status say whether the probe has checked). Unconfigured
  // servers can only serve local-json.
  let servingState = supabase.status().configured ? null : 'local-json';

  // Normalized backend status for /api/health and /api/backend-status:
  // the repository's facts plus the serving state owned here. Never
  // includes the Supabase URL or any key — the repository guarantees it,
  // and this merge adds no secret-bearing field.
  function backendStatus() {
    const raw = supabase.status() || {};
    return {
      provider: raw.provider || 'local-json',
      configured: Boolean(raw.configured),
      missing: Array.isArray(raw.missing) ? raw.missing : [],
      serviceRoleKeyServerOnly: true,
      table: raw.table || 'proof_events',
      serving: servingState,
      reachable: raw.reachable ?? null,
      lastWrite: raw.lastWrite ?? null,
      lastRead: raw.lastRead ?? null,
      mirrorBehind: Boolean(raw.mirrorBehind),
      mirrorSynced: Boolean(raw.mirrorSynced),
    };
  }

  // Mirror one already-gated local event to Supabase. Best-effort by
  // design: the local ledger is the record, so a mirror failure never
  // fails the request — it is reported in the returned status and in
  // health (backend.lastWrite / mirrorBehind), and the next write
  // backfills the missing events in ledger order first. Never throws.
  async function mirrorLedgerEvent(event, localLedger, userId) {
    if (!supabase.status().configured) {
      return { mirrored: false, error: null, skipped: true };
    }
    const attempt = (async () => {
      // Backfill first when the mirror is behind OR has never been
      // synced (fresh/empty table): the mirror must hold the genesis
      // and every earlier event, or a remote chain verify reports the
      // first link broken. The ledger slice excludes the event being
      // mirrored now — it is appended right after, never twice.
      if (
        (supabase.status().mirrorBehind || !supabase.status().mirrorSynced) &&
        typeof supabase.backfill === 'function'
      ) {
        await supabase.backfill(localLedger.slice(0, -1));
      }
      await supabase.appendEvent(event, userId || null);
      servingState = 'supabase';
      return { mirrored: true, error: null };
    })();
    try {
      const result = await Promise.race([
        attempt,
        new Promise((resolve) => setTimeout(
          () => resolve({ mirrored: false, error: 'mirror timed out', timedOut: true }),
          MIRROR_TIMEOUT_MS
        )),
      ]);
      if (result.timedOut) {
        // The attempt may still land afterwards; flag the mirror behind
        // either way so the next write backfills and reconciles.
        servingState = 'local-json';
        if (typeof supabase.markMirrorBehind === 'function') {
          supabase.markMirrorBehind('mirror timed out');
        }
        return result;
      }
      if (!result.mirrored) servingState = 'local-json';
      return result;
    } catch (error) {
      // A late success after a timeout can still flip servingState back
      // inside attempt(); the next operation reconciles the status.
      servingState = 'local-json';
      return { mirrored: false, error: String((error && error.message) || error).slice(0, 200) };
    }
  }

  // Read the ledger from whichever backend is actually serving it.
  // Supabase first when configured and the mirror is current; the local
  // JSON ledger when Supabase is unreachable, unconfigured, behind, or
  // returns an empty mirror (a fresh table has nothing yet — the local
  // ledger is the record, so an empty room is never served while local
  // events exist). Returns { ledger, source }.
  async function readServingLedger(storageFile) {
    if (
      supabase.status().configured &&
      !supabase.status().mirrorBehind &&
      typeof supabase.listEvents === 'function'
    ) {
      try {
        const remote = await supabase.listEvents();
        if (Array.isArray(remote) && remote.length > 0) {
          servingState = 'supabase';
          return { ledger: remote, source: 'supabase' };
        }
      } catch (_error) {
        // Fall through to the local ledger below.
      }
    }
    servingState = 'local-json';
    return { ledger: loadLedger(storageFile), source: 'local-json' };
  }

  // One background read at startup so /api/health reports the serving
  // backend from the start instead of null. Never blocks startup.
  readServingLedger(storageFile).catch(() => {});

  const server = http.createServer(async (req, res) => {
    // A malformed request target must be a 400, never a crash: without this
    // try/catch, `new URL` throwing inside the async handler would become an
    // unhandled rejection and take the server down.
    let url;
    try {
      url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
    } catch (_urlError) {
      res.writeHead(400, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'invalid request url' }));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/health') {
      // Immune detection refreshes on the local ledger file (read-only:
      // no genesis is created by a health check). When Supabase is the
      // event store, this verdict covers the local ledger file only.
      const localLedger = readLedger(storageFile);
      const detection = immune.detect(localLedger);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        ok: true,
        service: 'jgaos-control-room',
        uptime: process.uptime().toFixed(2),
        backend: backendStatus(),
        immune: immune.status(),
        spine: {
          source: 'local-ledger',
          verdict: detection.state === 'healthy' ? 'intact' : (detection.state === 'no-ledger' ? 'no-ledger' : 'broken'),
          eventCount: detection.eventCount,
          brokenCount: detection.brokenCount,
          quarantined: detection.quarantined,
        },
      }));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/immune/status') {
      const localLedger = readLedger(storageFile);
      const detection = immune.detect(localLedger);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ ...immune.status(), detection }));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/spine/verify') {
      try {
        const { ledger, source } = await readServingLedger(storageFile);
        if (!Array.isArray(ledger) || ledger.length === 0) {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ verdict: 'broken', eventCount: 0, links: [], brokenCount: 0, legacyCount: 0, source, message: 'No backend ledger data reported yet.' }));
          return;
        }
        const chain = verifyLedgerChain(ledger);
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
          verdict: chain.ok ? 'intact' : 'broken',
          eventCount: chain.checked,
          links: chain.links,
          brokenCount: chain.brokenIndices.length,
          legacyCount: chain.legacyCount,
          source,
        }));
      } catch (_error) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ verdict: 'broken', eventCount: 0, links: [], brokenCount: 0, legacyCount: 0, source: servingState, error: 'Ledger could not be verified' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/proof/run/trace') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ ...proofTrace, lineCount: proofTrace.lines.length }));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/backend-status') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(backendStatus()));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/brick-catalog') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ catalog: BRICK_CATALOG, rentalBoundary: 'REQUEST_ONLY_OWNER_APPROVAL_REQUIRED_NO_AUTOMATIC_CHARGE' }));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/brick2-data-integrity') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(BRICK2_DATA_INTEGRITY_SYSTEM));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/vr-manifest') {
      const origin = `http://${req.headers.host || '127.0.0.1:3000'}`;
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        id: 'OASIS_UNIVERSAL_BRAID',
        protocol: 'OASIS-WEBXR-1',
        worldUrl: `${origin}/vr.html`,
        apiBaseUrl: `${origin}/api`,
        transports: ['https', 'http-localhost'],
        capabilities: ['immersive-vr', 'phone-cardboard-vr', 'browser-2d-fallback', 'mobile-touch-fallback'],
        vendorLockIn: false,
        connectionRule: 'Open the worldUrl in the headset browser or an app-connected WebXR shell.',
        securityBoundary: 'LOCAL_OWNER_GATED_NO_EXTERNAL_ACTIONS',
      }));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/brick2-scan') {
      let payload;
      try {
        payload = await readJsonBody(req);
      } catch (error) {
        res.writeHead(error.code === 'BODY_TOO_LARGE' ? 413 : 400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: error.code === 'BODY_TOO_LARGE' ? 'request body too large' : 'invalid Brick 2 scan request' }));
        return;
      }
      if (!isPlainObject(payload)) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid Brick 2 scan request' }));
        return;
      }
      try {
        const hasLocation = ['state', 'county', 'town', 'zip'].some((field) => cleanText(payload[field], '', 90));
        if (!hasLocation || !cleanText(payload.businessName, '', 120)) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'businessName and at least one state/county/town/zip field are required' }));
          return;
        }
        res.writeHead(201, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify(createBrick2Scan(payload)));
      } catch (_error) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid Brick 2 scan request' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/auth/user') {
      const authorization = req.headers.authorization || '';
      const accessToken = authorization.startsWith('Bearer ') ? authorization.slice(7) : '';
      if (!accessToken || !supabase.status().configured) {
        res.writeHead(401, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'authenticated Supabase backend is required' }));
        return;
      }
      try {
        const user = await supabase.getUser(accessToken);
        res.writeHead(user ? 200 : 401, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify(user ? { user } : { error: 'invalid access token' }));
      } catch (_error) {
        res.writeHead(401, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid access token' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/topology') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(topology));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/subsystems') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(createUnityStatus()));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/program-index') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(createProgramIndexStatus()));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/brick-one-clip') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(createBrickOneClipStatus()));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/events') {
      try {
        const { ledger, source } = await readServingLedger(storageFile);
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ledger, source }));
      } catch (_error) {
        res.writeHead(503, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Ledger event store unavailable', source: servingState }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/uap-reverse-engineering') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(createUapReverseEngineeringStatus()));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/hardening') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(createLocalSubsystemStatus(
        HARDENING_STATUS_CANDIDATES,
        'IRONLINK3 hardening subsystem has not reported an installed status yet.'
      )));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/watch-room') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(createLocalSubsystemStatus(
        WATCH_ROOM_STATUS_CANDIDATES,
        'IRONLINK3 Watch Room has not reported an installed status yet.'
      )));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/sovereign-pairing') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(createLocalSubsystemStatus(
        SOVEREIGN_PAIRING_STATUS_CANDIDATES,
        'IRONLINK3 / Stitch Brick sovereign pairing has not reported an installed status yet.'
      )));
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/sovereign-memory') {
      for (const candidate of SOVEREIGN_MEMORY_CANDIDATES) {
        const status = readJsonIfExists(candidate);
        if (status) {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({
            available: true,
            statusFile: candidate,
            boundary: 'LOCAL_SOVEREIGN_NO_TRUST_X3_OWNER_GATED',
            externalActionsEnabled: false,
            inboundApiEnabled: false,
            status,
          }));
          return;
        }
      }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        available: false,
        statusFile: null,
        boundary: 'LOCAL_SOVEREIGN_NO_TRUST_X3_OWNER_GATED',
        externalActionsEnabled: false,
        inboundApiEnabled: false,
        message: 'Sovereign memory braids have not reported installed status yet.',
      }));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/events') {
      let payload;
      try {
        payload = await readJsonBody(req);
      } catch (error) {
        res.writeHead(error.code === 'BODY_TOO_LARGE' ? 413 : 400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: error.code === 'BODY_TOO_LARGE' ? 'request body too large' : 'invalid json body' }));
        return;
      }
      if (!isPlainObject(payload)) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid json body' }));
        return;
      }
      const { action, details, actor } = payload;
      // Reject missing/wrong-typed/oversized fields with 400 — arrays or
      // objects where strings belong are never stored, and nothing here can
      // crash the server.
      if (
        typeof action !== 'string' || !action.trim() || action.length > MAX_EVENT_ACTION_CHARS ||
        (details !== undefined && (typeof details !== 'string' || details.length > MAX_EVENT_DETAILS_CHARS)) ||
        (actor !== undefined && (typeof actor !== 'string' || actor.length > MAX_EVENT_ACTOR_CHARS))
      ) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'action is required (string, max 200 chars); details (max 4000 chars) and actor (max 120 chars) must be strings' }));
        return;
      }
      try {
        const authorization = req.headers.authorization || '';
        const accessToken = authorization.startsWith('Bearer ') ? authorization.slice(7) : '';
        // getUser throws on an invalid/expired token; that is an
        // authentication failure (401), not a ledger failure — without
        // this catch it fell into the generic handler below as a 409.
        // A TRANSPORT failure is different: when Supabase cannot be
        // reached at all, the auth check cannot run, and the local
        // write still proceeds (the mirror reports the outage) instead
        // of refusing writes while the cloud is down. An auth
        // rejection (AuthApiError, status 401) never takes this path.
        let user = null;
        let authUnreachable = false;
        try {
          user = supabase.status().configured ? await supabase.getUser(accessToken) : null;
        } catch (authError) {
          authUnreachable = isSupabaseUnreachable(authError);
          user = null;
        }
        if (supabase.status().configured && !user && !authUnreachable) {
          res.writeHead(401, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'valid Supabase bearer token is required' }));
          return;
        }
        const { event, ledger } = appendEvent(storageFile, action, details, actor);
        if (!event || !ledger) {
          throw new Error('Failed to append event or retrieve ledger');
        }
        // Mirror to Supabase best-effort: the local write above is the
        // record, so a mirror failure still returns 201 with the local
        // event — the mirror status says so honestly instead of the old
        // 409 'Ledger is locked or unavailable'.
        const mirror = await mirrorLedgerEvent(event, ledger, user ? user.id : null);
        res.writeHead(201, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ...event, ledger, supabase: mirror, supabaseAuthUnreachable: authUnreachable }));
      } catch (error) {
        if (error && error.code === 'LEDGER_QUARANTINED') {
          res.writeHead(503, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: error.message }));
          return;
        }
        if (error && error.code === 'SPINE_GATE_REFUSED') {
          res.writeHead(422, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: error.message }));
          return;
        }
        res.writeHead(409, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Ledger is locked or unavailable' }));
      }
      return;
    }

    // POST /api/ledger/reset — archive the current ledger, start a fresh
    // genesis. Added 2026-11-24: the old "Reset Local Room" button only
    // cleared the browser's localStorage copy, and ensureGenesis() then
    // re-downloaded the server ledger, so the button visibly did nothing.
    // This endpoint is the real reset. The old ledger is NEVER deleted:
    // it is written to ledger-archive-<timestamp>.json beside the ledger
    // file first, so the history survives as evidence. The Supabase
    // mirror (when configured) keeps the pre-reset history; the next
    // append's backfill dedupes by event id, so the mirror reports
    // behind until it is reconciled by hand. Body must be exactly
    // { "confirm": "RESET" }; anything else is a 400. The client also
    // asks window.confirm first. No auth beyond the room's existing
    // local-only design (same exposure as POST /api/events).
    if (req.method === 'POST' && url.pathname === '/api/ledger/reset') {
      let payload;
      try {
        payload = await readJsonBody(req);
      } catch (error) {
        res.writeHead(error.code === 'BODY_TOO_LARGE' ? 413 : 400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: error.code === 'BODY_TOO_LARGE' ? 'request body too large' : 'invalid json body' }));
        return;
      }
      if (!isPlainObject(payload) || payload.confirm !== 'RESET') {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'body must be { "confirm": "RESET" }' }));
        return;
      }
      try {
        const current = loadLedger(storageFile);
        let archived = null;
        if (current.length > 1) {
          const stamp = new Date().toISOString().replace(/[:.]/g, '-');
          const archiveName = 'ledger-archive-' + stamp + '.json';
          fs.writeFileSync(path.join(path.dirname(storageFile), archiveName), JSON.stringify(current, null, 2));
          archived = archiveName;
        }
        // Fresh genesis: remove the ledger file; loadLedger writes a new one.
        try { fs.unlinkSync(storageFile); } catch (_error) { /* already gone */ }
        const fresh = loadLedger(storageFile);
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
          reset: true,
          archived,
          events: fresh.length,
          mirrorNote: supabase.status().configured
            ? 'Supabase mirror keeps the pre-reset history and will report behind until reconciled.'
            : null,
        }));
      } catch (error) {
        res.writeHead(409, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Ledger is locked or unavailable' }));
      }
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/rentals') {
      let payload;
      try {
        payload = await readJsonBody(req);
      } catch (error) {
        res.writeHead(error.code === 'BODY_TOO_LARGE' ? 413 : 400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: error.code === 'BODY_TOO_LARGE' ? 'request body too large' : 'invalid rental request' }));
        return;
      }
      if (!isPlainObject(payload)) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid rental request' }));
        return;
      }
      try {
        const brick = BRICK_CATALOG.find((item) => item.id === payload.brickId);
        const requestedDays = Number(payload.requestedDays);
        const validEmail = typeof payload.contactEmail === 'string' && payload.contactEmail.length <= MAX_RENTAL_EMAIL_CHARS && /^\S+@\S+\.\S+$/.test(payload.contactEmail);
        if (!brick || !Number.isInteger(requestedDays) || requestedDays < 1 || requestedDays > 365 || typeof payload.businessType !== 'string' || !payload.businessType.trim() || payload.businessType.length > MAX_RENTAL_BUSINESS_TYPE_CHARS || !validEmail) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'brickId, businessType, contactEmail, and requestedDays are required' }));
          return;
        }
        const authorization = req.headers.authorization || '';
        const accessToken = authorization.startsWith('Bearer ') ? authorization.slice(7) : '';
        // getUser throws on an invalid/expired token; that is an
        // authentication failure (401), not a bad rental request.
        let user = null;
        try {
          user = supabase.status().configured ? await supabase.getUser(accessToken) : null;
        } catch (_authError) {
          user = null;
        }
        if (supabase.status().configured && !user) {
          res.writeHead(401, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'valid Supabase bearer token is required' }));
          return;
        }
        const request = { brick_id: brick.id, business_type: payload.businessType.trim(), requested_days: requestedDays, contact_email: payload.contactEmail.trim(), status: 'requested' };
        const rental = supabase.status().configured ? await supabase.createRentalRequest(request, user.id) : { id: `LOCAL-RENTAL-${Date.now()}`, ...request };
        res.writeHead(201, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ rental, brick }));
      } catch (_error) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid rental request' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/proof') {
      const evidenceFile = path.join(EVIDENCE_DIR, 'evidence.json');
      const manifestFile = path.join(EVIDENCE_DIR, 'manifest.json');
      if (!fs.existsSync(evidenceFile)) {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: false, message: 'No evidence package found' }));
        return;
      }
      try {
        const evidence = JSON.parse(fs.readFileSync(evidenceFile, 'utf8'));
        const manifest = fs.existsSync(manifestFile)
          ? JSON.parse(fs.readFileSync(manifestFile, 'utf8'))
          : null;
        const demos = (evidence.demonstrations || []).map((demo) => ({
          id: demo.id,
          title: demo.title,
          status: demo.status,
          verdict: demo.status,
          exitCode: demo.run ? demo.run.exit_code : null,
          startedUtc: demo.run ? demo.run.started_utc : null,
          finishedUtc: demo.run ? demo.run.finished_utc : null,
          seconds: demo.run ? demo.run.seconds : null,
          timedOut: demo.run ? demo.run.timed_out : null,
          verdictReason: demo.verdict_reason || null,
          evidenceFiles: demo.evidence_files || [],
        }));
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
          available: true,
          runId: evidence.run_id || null,
          runDate: evidence.generated_utc || null,
          overallVerdict: evidence.overall_result || null,
          demos,
          manifestSha256Count: evidence.manifest_sha256_count ?? null,
          manifestSha256: manifest,
          limits: evidence.unfinished_tests || [],
          source: 'Previously reported evidence from the build VM (Nov 23, 2026) — not an HP run.',
        }));
      } catch (_error) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: false, error: 'Evidence package could not be read' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/proof/prior') {
      // The shipped Test Room result: 27/27 PASS on the build VM (Nov 23).
      // Never an HP run — the JSON itself says where it ran.
      if (!fs.existsSync(PROOF_PRIOR_FILE)) {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: false, message: 'No prior proof result shipped' }));
        return;
      }
      try {
        const prior = JSON.parse(fs.readFileSync(PROOF_PRIOR_FILE, 'utf8'));
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: true, kind: 'prior', ...prior }));
      } catch (_error) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: false, error: 'Prior proof result could not be read' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/proof/live') {
      // The most recent live run on THIS machine (written by POST /api/proof/run).
      if (!fs.existsSync(PROOF_LIVE_FILE)) {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: false, message: 'No live proof run yet on this machine' }));
        return;
      }
      try {
        const live = JSON.parse(fs.readFileSync(PROOF_LIVE_FILE, 'utf8'));
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: true, kind: 'live', ...live }));
      } catch (_error) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: false, error: 'Live proof result could not be read' }));
      }
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/proof/run') {
      // Runs proof.py for real on this machine and reports what it did.
      // One run at a time; a second request gets 409, not a queue.
      // The body is read and validated FIRST (red-team finding, Nov 24):
      // malformed JSON gets 400 and the proof never runs on a bad body.
      // proof.py takes no parameters — a non-object body is also 400.
      let proofBody;
      try {
        proofBody = await readJsonBody(req);
      } catch (error) {
        res.writeHead(error.code === 'BODY_TOO_LARGE' ? 413 : 400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ok: false, error: error.code === 'BODY_TOO_LARGE' ? 'request body too large' : 'invalid json body' }));
        return;
      }
      if (!isPlainObject(proofBody)) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ok: false, error: 'proof run takes no parameters: send an empty object body' }));
        return;
      }
      if (proofRunInFlight) {
        res.writeHead(409, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ok: false, error: 'A proof run is already in progress' }));
        return;
      }
      if (!fs.existsSync(PROOF_SCRIPT)) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ok: false, error: 'proof.py is not installed' }));
        return;
      }
      proofRunInFlight = true;
      proofTrace = { status: 'running', startedAt: new Date().toISOString(), finishedAt: null, lines: [], result: null, error: null };
      const isWindows = process.platform === 'win32';
      const command = isWindows ? 'py' : 'python3';
      // -u = unbuffered: proof.py already flushes every line, and -u makes
      // the stream live even if a future edit drops a flush. The trace is
      // built from these stdout lines as they arrive (spawn, not execFile,
      // so lines stream instead of arriving only at the end).
      const args = isWindows ? ['-3', '-u', PROOF_SCRIPT] : ['-u', PROOF_SCRIPT];
      const child = spawn(command, args, { cwd: PROOF_DIR, timeout: 120000 });
      let stdoutTail = '';
      let stderrTail = '';
      let stdoutBuffer = '';
      let responded = false;
      let timedOut = false;
      const runTimer = setTimeout(() => {
        timedOut = true;
        try { child.kill(); } catch (_killError) { /* already finished */ }
      }, 120000);
      const finishRun = async (exitCode, spawnError) => {
        if (responded) return;
        responded = true;
        clearTimeout(runTimer);
        proofRunInFlight = false;
        let result = null;
        try {
          result = JSON.parse(fs.readFileSync(PROOF_LIVE_FILE, 'utf8'));
        } catch (_readError) {
          result = null;
        }
        // The proof result is evidence: record it in the local ledger
        // (the record) and mirror it to Supabase when configured. The
        // old code recorded nothing at all when Supabase was configured.
        let ledgerRecorded = false;
        let supabaseMirrored = null;
        if (result) {
          try {
            const { event, ledger } = appendEvent(storageFile, 'PROOF_TEST_RUN',
              `Test Room proof ${result.overall} ${result.passed}/${result.total} on this machine.`,
              'Owner');
            ledgerRecorded = true;
            if (supabase.status().configured) {
              try {
                const mirror = await mirrorLedgerEvent(event, ledger, null);
                supabaseMirrored = mirror.mirrored;
              } catch (_mirrorError) {
                supabaseMirrored = false;
              }
            }
          } catch (_ledgerError) {
            ledgerRecorded = false;
            supabaseMirrored = false;
          }
        }
        const ok = exitCode === 0 && result != null;
        proofTrace = {
          ...proofTrace,
          status: ok ? 'done' : 'error',
          finishedAt: new Date().toISOString(),
          result,
          error: spawnError ? String(spawnError.message || spawnError) : (ok ? null : 'proof run did not produce a result'),
        };
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
          ok,
          exitCode,
          timedOut,
          error: spawnError && !result ? String(spawnError.message || spawnError) : null,
          stderrTail: stderrTail ? String(stderrTail).slice(-2000) : '',
          stdoutTail: stdoutTail ? String(stdoutTail).slice(-2000) : '',
          ledgerRecorded,
          supabaseMirrored,
          result,
        }));
      };
      child.stdout.setEncoding('utf8');
      child.stdout.on('data', (chunk) => {
        stdoutTail += chunk;
        stdoutBuffer += chunk;
        let newlineIndex = stdoutBuffer.indexOf('\n');
        while (newlineIndex !== -1) {
          const line = stdoutBuffer.slice(0, newlineIndex).replace(/\r$/, '');
          stdoutBuffer = stdoutBuffer.slice(newlineIndex + 1);
          if (line.length > 0) {
            proofTrace.lines.push({ t: new Date().toISOString(), text: line });
          }
          newlineIndex = stdoutBuffer.indexOf('\n');
        }
      });
      child.stderr.setEncoding('utf8');
      child.stderr.on('data', (chunk) => {
        stderrTail += chunk;
      });
      child.on('error', (spawnError) => finishRun(1, spawnError));
      child.on('close', (exitCode) => {
        if (stdoutBuffer.length > 0) {
          proofTrace.lines.push({ t: new Date().toISOString(), text: stdoutBuffer.replace(/\r$/, '') });
          stdoutBuffer = '';
        }
        finishRun(typeof exitCode === 'number' ? exitCode : 1, null);
      });
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/bct-state') {
      // The BCT Computer three-room state, via the repo's own build_state().
      // Needs the BCT Computer installed (BCT_COMPUTER_HOME) and Python.
      // Never invents state: without it, available:false.
      const bctHome = process.env.BCT_COMPUTER_HOME
        || (process.platform === 'win32' ? 'C:\\JGA-BCTComputer\\repo' : null);
      if (!bctHome || !fs.existsSync(path.join(bctHome, 'bct_computer', 'rooms_server.py'))) {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
          available: false,
          message: 'BCT Computer is not installed on this machine yet. Run Install-BCTComputer-HP.ps1 first.',
        }));
        return;
      }
      const helper = path.join(__dirname, 'scripts', 'bct_state.py');
      const isWindows = process.platform === 'win32';
      const command = isWindows ? 'py' : 'python3';
      const args = isWindows ? ['-3', helper] : [helper];
      execFile(command, args, {
        cwd: bctHome,
        timeout: 30000,
        maxBuffer: 2 * 1024 * 1024,
        env: { ...process.env, BCT_COMPUTER_HOME: bctHome, PYTHONPATH: bctHome },
      }, (error, stdout, stderr) => {
        if (error) {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ available: false, error: 'BCT state could not be read', detail: String(error.message || error).slice(0, 300), stderr: String(stderr || '').slice(-500) }));
          return;
        }
        try {
          const state = JSON.parse(stdout);
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ available: true, ...state }));
        } catch (_parseError) {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ available: false, error: 'BCT state was not valid JSON', stdout: String(stdout).slice(0, 300) }));
        }
      });
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/braid') {
      try {
        const { ledger, source } = await readServingLedger(storageFile);
        if (!Array.isArray(ledger) || ledger.length === 0) {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ available: false, events: [], source, message: 'No backend ledger data reported yet.' }));
          return;
        }
        const events = ledger.map((event) => ({
          id: event.id,
          createdAt: event.createdAt,
          actor: event.actor,
          action: event.action,
          details: event.details,
          hash: event.hash,
          prevHash: event.prevHash,
        }));
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: true, eventCount: events.length, events, source }));
      } catch (_error) {
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ available: false, events: [], source: servingState, message: 'No backend ledger data reported yet.' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/braid/verify') {
      try {
        const { ledger, source } = await readServingLedger(storageFile);
        if (!Array.isArray(ledger) || ledger.length === 0) {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ verdict: 'broken', eventCount: 0, links: [], brokenCount: 0, legacyCount: 0, source, message: 'No backend ledger data reported yet.' }));
          return;
        }
        // The spine verifies the chain (spine.js); links flagged legacy
        // are pre-spine events whose hash is the old compact form.
        const chain = verifyLedgerChain(ledger);
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({
          verdict: chain.ok ? 'intact' : 'broken',
          eventCount: chain.checked,
          links: chain.links,
          brokenCount: chain.brokenIndices.length,
          legacyCount: chain.legacyCount,
          source,
        }));
      } catch (_error) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ verdict: 'broken', eventCount: 0, links: [], brokenCount: 0, legacyCount: 0, source: servingState, error: 'Ledger could not be verified' }));
      }
      return;
    }

    if (req.method === 'GET' && url.pathname === '/api/ava/status') {
      let available = false;
      try {
        require('./ava.js');
        available = true;
      } catch (_error) {
        available = false;
      }
      const gemini = Boolean(process.env.GEMINI_API_KEY);
      // Booleans only — no key material, no fingerprint, nothing that
      // could identify the key value. The AVA identity key is loaded
      // from AVA_IDENTITY_KEY in .env; see .env.example.
      const identityKeyLoaded = Boolean(process.env.AVA_IDENTITY_KEY);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ available, gemini, identityKeyLoaded, mode: gemini ? 'gemini' : 'local' }));
      return;
    }

    if (req.method === 'POST' && url.pathname === '/api/ava') {
      let payload;
      try {
        payload = await readJsonBody(req);
      } catch (error) {
        res.writeHead(error.code === 'BODY_TOO_LARGE' ? 413 : 400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: error.code === 'BODY_TOO_LARGE' ? 'request body too large' : 'invalid json body', grounded: false }));
        return;
      }
      if (!isPlainObject(payload)) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid json body', grounded: false }));
        return;
      }
      try {
        const message = typeof payload.message === 'string' ? payload.message.trim() : '';
        if (!message) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'message is required', grounded: false }));
          return;
        }
        if (message.length > MAX_AVA_MESSAGE_CHARS) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'message is too long (max 4000 characters)', grounded: false }));
          return;
        }
        let answerAva;
        try {
          ({ answerAva } = require('./ava'));
        } catch (_error) {
          res.writeHead(503, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'AVA module not installed yet', grounded: false }));
          return;
        }
        if (typeof answerAva !== 'function') {
          res.writeHead(503, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'AVA module not installed yet', grounded: false }));
          return;
        }
        try {
          const result = await answerAva(message, {
            geminiKey: process.env.GEMINI_API_KEY,
            model: 'gemini-3.5-flash',
          });
          // Every AVA answer — grounded, Gemini-grounded, or refusal —
          // is recorded as a hash-chained ledger event under the AVA
          // identity, through the spine gate. The answer is returned
          // even if recording fails; the spine block says so honestly
          // instead of pretending it was recorded.
          const identityKeyLoaded = Boolean(process.env.AVA_IDENTITY_KEY);
          const answerText = typeof result.answer === 'string' ? result.answer : '';
          const recordDetails =
            `Q: ${message.slice(0, 400)} | A: ${answerText.slice(0, 1000)} | ` +
            `citation: ${result.citation || 'none'} | source: ${result.source || 'unknown'} | ` +
            `refusal: ${result.refusal === true}`;
          let spineRecord = { recorded: false, eventId: null, reason: null, supabase: { mirrored: false, error: null } };
          try {
            const { event, ledger } = appendEvent(storageFile, 'AVA_ANSWER', recordDetails, 'AVA', {
              attribution: {
                identity: 'AVA',
                identityKeyLoaded,
                fingerprint: spine.fingerprintIdentityKey(process.env.AVA_IDENTITY_KEY),
              },
            });
            const mirror = await mirrorLedgerEvent(event, ledger, null);
            spineRecord = { recorded: true, eventId: event.id, reason: null, supabase: mirror };
          } catch (recordError) {
            spineRecord = { recorded: false, eventId: null, reason: String((recordError && recordError.message) || recordError).slice(0, 300), supabase: { mirrored: false, error: null } };
          }
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ ...result, spine: spineRecord }));
        } catch (_error) {
          res.writeHead(502, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'AVA module failed', grounded: false }));
        }
      } catch (_error) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid json body', grounded: false }));
      }
      return;
    }

    if (req.method === 'GET') {
      const normalizedPath = url.pathname === '/' ? '/index.html' : url.pathname;
      // URL-decode first: an encoded traversal (%2e%2e%2f, %252e, ...) must be
      // caught by the same containment check as a plain one.
      let decodedPath;
      try {
        decodedPath = decodeURIComponent(normalizedPath);
      } catch (_decodeError) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'invalid path' }));
        return;
      }
      const filePath = path.join(STATIC_ROOT, decodedPath);

      // Resolve both paths to absolute, normalized form to prevent traversal attacks
      const resolvedStatic = path.resolve(STATIC_ROOT);
      const resolvedFile = path.resolve(filePath);

      // Containment check, separator-aware: a sibling such as /app2 must not
      // pass as being inside /app.
      const insideRoot = (candidate, root) =>
        candidate === root || candidate.startsWith(`${root}${path.sep}`);
      if (!insideRoot(resolvedFile, resolvedStatic)) {
        res.writeHead(404, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'not found' }));
        return;
      }
      // Symlink escape: the real path must also stay inside the app root.
      let realStatic;
      let realFile;
      try {
        realStatic = fs.realpathSync(resolvedStatic);
        realFile = fs.realpathSync(resolvedFile);
        if (!insideRoot(realFile, realStatic)) {
          res.writeHead(404, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'not found' }));
          return;
        }
      } catch (_realpathError) {
        res.writeHead(404, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'not found' }));
        return;
      }
      if (!fs.existsSync(realFile) || !fs.statSync(realFile).isFile()) {
        res.writeHead(404, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'not found' }));
        return;
      }
      const ext = path.extname(realFile);
      const base = path.basename(realFile);
      const relative = path.relative(realStatic, realFile);
      const firstSegment = relative.split(path.sep)[0];
      // Never serve code, scripts, env files, backend source, or the local
      // data store over HTTP — rooms and evidence only. (The proof runner
      // reads them from disk, not the web.)
      if (
        ext === '.py' || ext === '.ps1' || ext === '.sqlite3' ||
        base.startsWith('.') ||
        base === 'server.js' || base === 'supabase.js' || base === 'ava.js' ||
        base === 'spine.js' || base === 'immune.js' ||
        firstSegment === 'data' || firstSegment === 'node_modules' || firstSegment === 'supabase'
      ) {
        res.writeHead(404, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'not found' }));
        return;
      }
      try {
        res.writeHead(200, { 'Content-Type': MIME_TYPES[ext] || 'application/octet-stream' });
        res.end(fs.readFileSync(realFile));
      } catch (_readError) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'could not read file' }));
      }
      return;
    }

    res.writeHead(404, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ error: 'not found' }));
  });

  server.request = async function request(pathname, options = {}) {
    const body = options.body || '';
    const headers = options.headers || {};

    if (!this.listening) {
      await new Promise((resolve) => {
        this.listen(0, '127.0.0.1', resolve);
      });
    }

    return new Promise((resolve, reject) => {
      const requestOptions = {
        hostname: '127.0.0.1',
        port: this.address().port,
        path: pathname,
        method: options.method || 'GET',
        headers: {
          ...headers,
          ...(body ? { 'Content-Type': 'application/json' } : {}),
        },
      };

      const req = http.request(requestOptions, (res) => {
        let data = '';
        res.setEncoding('utf8');
        res.on('data', (chunk) => {
          data += chunk;
        });
        res.on('end', () => resolve({ statusCode: res.statusCode, body: data }));
      });

      req.on('error', reject);
      if (body) {
        req.write(body);
      }
      req.end();
    });
  };

  return server;
}

if (require.main === module) {
  const server = createServer();
  // Refuse to start a second server on the same port: if another One Room
  // server is already listening, log a clear message and exit non-zero
  // instead of silently sharing the port or killing the other server.
  server.on('error', (error) => {
    if (error && error.code === 'EADDRINUSE') {
      console.error(
        `One Room server could not start: port ${DEFAULT_PORT} is already in use — another server is already running there. ` +
          'Refusing to start a second server. Stop the running server first (Stop-JGAOneRoom.ps1) and try again.'
      );
    } else {
      console.error(`One Room server failed to start: ${error && error.message ? error.message : String(error)}`);
    }
    process.exit(1);
  });
  server.listen(DEFAULT_PORT, () => {
    console.log(`JGAOS control room backend listening on http://127.0.0.1:${DEFAULT_PORT}`);
  });
}

module.exports = { createServer, topology, createGenesis, createUnityStatus, createProgramIndexStatus };
