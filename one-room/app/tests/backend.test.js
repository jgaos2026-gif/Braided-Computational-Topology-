const test = require('node:test');
const assert = require('node:assert/strict');
const { createServer } = require('../server');

function createTestServer() {
  return createServer({ storageFile: 'data/test-ledger.json' });
}

function closeServer(server) {
  return new Promise((resolve, reject) => {
    server.close((error) => (error ? reject(error) : resolve()));
  });
}

test('health endpoint reports service status', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/health');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.ok, true);
    assert.equal(payload.service, 'jgaos-control-room');
  } finally {
    await closeServer(server);
  }
});

test('backend status reports local JSON when Supabase is not configured', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/backend-status');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.provider, 'local-json');
    assert.equal(payload.configured, false);
    assert.equal(payload.serviceRoleKeyServerOnly, true);
  } finally {
    await closeServer(server);
  }
});

test('auth endpoint rejects missing credentials', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/auth/user');
    assert.equal(response.statusCode, 401);
    assert.match(JSON.parse(response.body).error, /Supabase bearer token|backend/);
  } finally {
    await closeServer(server);
  }
});

test('configured Supabase repository authenticates and stores events', async () => {
  const storedEvents = [];
  const repository = {
    status: () => ({ provider: 'supabase', configured: true, missing: [], serviceRoleKeyServerOnly: true }),
    getUser: async (token) => (token === 'valid-token' ? { id: 'user-1', email: 'owner@example.test' } : null),
    listEvents: async () => storedEvents,
    appendEvent: async (event, userId) => storedEvents.push({ ...event, userId }),
  };
  const server = createServer({ storageFile: 'data/test-ledger.json', supabaseRepository: repository });
  try {
    const unauthorized = await server.request('/api/events', {
      method: 'POST',
      body: JSON.stringify({ action: 'OWNER_DECISION' }),
    });
    assert.equal(unauthorized.statusCode, 401);

    const authorized = await server.request('/api/events', {
      method: 'POST',
      headers: { Authorization: 'Bearer valid-token' },
      body: JSON.stringify({ action: 'OWNER_DECISION', details: 'Supabase test' }),
    });
    assert.equal(authorized.statusCode, 201);
    assert.equal(storedEvents.length, 1);
    assert.equal(storedEvents[0].userId, 'user-1');

    const listed = await server.request('/api/events');
    assert.equal(listed.statusCode, 200);
    assert.equal(JSON.parse(listed.body).ledger.length, 1);
  } finally {
    await closeServer(server);
  }
});

test('topology endpoint returns node topology data', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/topology');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.ok(Array.isArray(payload.nodes));
    assert.ok(payload.nodes.some((node) => node.id === 'PHOENIX_MASTER'));
    assert.ok(payload.nodes.some((node) => node.id === 'OASIS'));
    assert.ok(payload.nodes.some((node) => node.id === 'OASIS_PRIME'));
    assert.ok(payload.nodes.some((node) => node.id === 'AVA_BRICKOS'));
    assert.ok(payload.nodes.some((node) => node.id === 'PHENOX_TRIO'));
    assert.ok(payload.nodes.some((node) => node.id === 'STITCHBRIDGE'));
    assert.ok(Array.isArray(payload.pairs));
  } finally {
    await closeServer(server);
  }
});

test('subsystems endpoint wires OASIS unity rooms locally', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/subsystems');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    const ids = payload.subsystems.map((subsystem) => subsystem.id);
    assert.equal(payload.id, 'OASIS_UNITY_CONTROL_ROOM');
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.inboundApiEnabled, false);
    assert.ok(ids.includes('OASIS'));
    assert.ok(ids.includes('OASIS_PRIME'));
    assert.ok(ids.includes('AVA_BRICKOS'));
    assert.ok(ids.includes('PHENOX_TRIO'));
    assert.ok(ids.includes('STITCHBRIDGE'));
    assert.ok(payload.subsystems.every((subsystem) => subsystem.wired === true));
    assert.ok(payload.subsystems.every((subsystem) => subsystem.localOnly === true));
    assert.equal(payload.readiness.state, 'LOCAL_OASIS_FINISHED');
    assert.equal(payload.readiness.localComplete, true);
    assert.equal(payload.readiness.productionProof, false);
    assert.equal(payload.readiness.ownerApprovalRequiredForProduction, true);
    assert.equal(payload.readiness.externalActionsEnabled, false);
  } finally {
    await closeServer(server);
  }
});

test('program index endpoint reports local pages and programs', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/program-index');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    const ids = payload.programs.map((program) => program.id);
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.inboundApiEnabled, false);
    assert.ok(ids.includes('CONTROL_ROOM_PAGE'));
    assert.ok(ids.includes('BACKEND_API'));
    assert.ok(ids.includes('VR_FRONTEND'));
    assert.ok(ids.includes('BRICK2_DATA_INTEGRITY_PAGE'));
    assert.ok(ids.includes('BRICK2_BROWSER_JS'));
    assert.ok(ids.includes('BRICK2_USB_BUILDER'));
    assert.ok(ids.includes('WATCHDOG_PROGRAM'));
    assert.ok(ids.includes('PROTECTION_NODE_PROGRAM'));
    assert.ok(payload.programs.find((program) => program.id === 'CONTROL_ROOM_PAGE').exists);
    assert.ok(payload.programs.find((program) => program.id === 'BACKEND_API').exists);
    assert.ok(payload.programs.find((program) => program.id === 'BRICK2_DATA_INTEGRITY_PAGE').exists);
  } finally {
    await closeServer(server);
  }
});

test('VR frontend is served and references the backend topology flow', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/vr.html');
    assert.equal(response.statusCode, 200);
    assert.match(response.body, /OASIS VR Node Deck/);
    assert.match(response.body, /scripts\/vr\.js/);
  } finally {
    await closeServer(server);
  }
});

test('brick catalog lists rentable modular business spaces', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/brick-catalog');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.ok(payload.catalog.length >= 4);
    assert.ok(payload.catalog.some((brick) => brick.business === 'Retail'));
    assert.match(payload.rentalBoundary, /REQUEST_ONLY/);
  } finally {
    await closeServer(server);
  }
});

test('Brick 2 data integrity endpoint exposes owner-gated lease tiers', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/brick2-data-integrity');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.id, 'BRICK2_DATA_INTEGRITY');
    assert.equal(payload.leaseModel, 'Tiered Stitch Brick leasing');
    assert.ok(payload.leaseTiers.length >= 4);
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.automaticCallsEnabled, false);
    assert.equal(payload.automaticLeaseChargeEnabled, false);
    assert.equal(payload.automaticDeliveryEnabled, false);
    assert.match(payload.leaseBoundary, /NO_AUTOMATIC_LEASE_CHARGE/);
    assert.ok(payload.sameIdeasAsBrickOne.some((item) => /Verify, validate, certify/i.test(item)));
  } finally {
    await closeServer(server);
  }
});

test('Brick 2 scan creates a local lease-tier plan and call scripts', async () => {
  const server = createTestServer();
  try {
    const invalid = await server.request('/api/brick2-scan', {
      method: 'POST',
      body: JSON.stringify({ town: 'Grand Rapids' }),
    });
    assert.equal(invalid.statusCode, 400);

    const response = await server.request('/api/brick2-scan', {
      method: 'POST',
      body: JSON.stringify({
        businessName: 'Arenz Test Shop',
        contactRole: 'owner',
        industry: 'retail invoices and customer records',
        state: 'MI',
        county: 'Kent',
        town: 'Grand Rapids',
        zip: '49503',
        onlineNotes: 'public website mentions invoices, online orders, expansion, and backup concerns',
        pastNeeds: 'old files were missing during a software move',
        presentNeeds: 'customer records and invoices need proof',
        futureNeeds: 'expanding to a second location with AI automation',
      }),
    });
    assert.equal(response.statusCode, 201);
    const payload = JSON.parse(response.body);
    assert.equal(payload.systemId, 'BRICK2_DATA_INTEGRITY');
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.automaticCallsEnabled, false);
    assert.equal(payload.automaticLeaseChargeEnabled, false);
    assert.equal(payload.webScanPerformed, false);
    assert.match(payload.recommendedTier.name, /Lease/);
    assert.ok(payload.researchPlan.researchQueries.some((query) => query.includes('Grand Rapids')));
    assert.match(payload.scripts.humanCallScript, /leasing the Brick 2 Data Integrity Stitch Brick/);
    assert.match(payload.scripts.aiCallScript, /never collect payment/);
  } finally {
    await closeServer(server);
  }
});

test('VR manifest exposes a vendor-neutral universal braid connection', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/vr-manifest');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.id, 'OASIS_UNIVERSAL_BRAID');
    assert.equal(payload.protocol, 'OASIS-WEBXR-1');
    assert.equal(payload.vendorLockIn, false);
    assert.ok(payload.capabilities.includes('immersive-vr'));
    assert.ok(payload.capabilities.includes('phone-cardboard-vr'));
    assert.match(payload.worldUrl, /\/vr\.html$/);
  } finally {
    await closeServer(server);
  }
});

test('VR launcher is included for local network headset access', async () => {
  const response = await require('node:fs').promises.readFile(require('node:path').join(__dirname, '..', 'Start-OasisVR.ps1'), 'utf8');
  assert.match(response, /Headset on local network/);
  assert.match(response, /HTTPS reverse proxy/);
});

test('rental endpoint validates and accepts a modular brick request', async () => {
  const server = createTestServer();
  try {
    const invalid = await server.request('/api/rentals', { method: 'POST', body: JSON.stringify({ brickId: 'missing' }) });
    assert.equal(invalid.statusCode, 400);
    const response = await server.request('/api/rentals', {
      method: 'POST',
      body: JSON.stringify({ brickId: 'BRICK_RETAIL_HUB', businessType: 'Retail', contactEmail: 'owner@example.test', requestedDays: 30 }),
    });
    assert.equal(response.statusCode, 201);
    const payload = JSON.parse(response.body);
    assert.equal(payload.rental.brick_id, 'BRICK_RETAIL_HUB');
    assert.equal(payload.rental.requested_days, 30);
    assert.equal(payload.rental.status, 'requested');
  } finally {
    await closeServer(server);
  }
});

test('brick one clip endpoint reports local evidence with production locked', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/brick-one-clip');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.id, 'JGA_BRICK_ONE_CLIP');
    assert.equal(payload.productionProof, false);
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.ownerApprovalRequiredForProduction, true);
    assert.equal(payload.boundary, 'LOCAL_EVIDENCE_CLIP_ONLY_NO_PAYMENT_DELIVERY_DEPLOYMENT_OR_CONNECTOR_ACTION');
    assert.ok(Array.isArray(payload.surfaceRoots));
    assert.ok(Array.isArray(payload.stateFiles));
    assert.ok(payload.surfaceRoots.some((surface) => surface.id === 'OASIS_BRICK_ONE_RUNTIME'));
    assert.ok(payload.connectors.liveEnabled >= 0);
  } finally {
    await closeServer(server);
  }
});

test('events endpoint stores a new ledger event', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/events', {
      method: 'POST',
      body: JSON.stringify({ action: 'OWNER_DECISION', details: 'Test approval' }),
    });

    assert.equal(response.statusCode, 201);
    const payload = JSON.parse(response.body);
    assert.equal(payload.action, 'OWNER_DECISION');
    assert.ok(payload.hash);
    assert.ok(Array.isArray(payload.ledger));
  } finally {
    await closeServer(server);
  }
});

test('uap reverse-engineering endpoint remains local only', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/uap-reverse-engineering');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.boundary, 'LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK');
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.inboundApiEnabled, false);
  } finally {
    await closeServer(server);
  }
});

test('hardening endpoint remains report only', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/hardening');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.inboundApiEnabled, false);
  } finally {
    await closeServer(server);
  }
});

test('watch room endpoint remains observation only', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/watch-room');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.inboundApiEnabled, false);
  } finally {
    await closeServer(server);
  }
});

test('sovereign pairing endpoint remains owner gated', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/sovereign-pairing');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.inboundApiEnabled, false);
  } finally {
    await closeServer(server);
  }
});

test('sovereign memory endpoint remains local only', async () => {
  const server = createTestServer();
  try {
    const response = await server.request('/api/sovereign-memory');
    assert.equal(response.statusCode, 200);
    const payload = JSON.parse(response.body);
    assert.equal(payload.boundary, 'LOCAL_SOVEREIGN_NO_TRUST_X3_OWNER_GATED');
    assert.equal(payload.externalActionsEnabled, false);
    assert.equal(payload.inboundApiEnabled, false);
  } finally {
    await closeServer(server);
  }
});
