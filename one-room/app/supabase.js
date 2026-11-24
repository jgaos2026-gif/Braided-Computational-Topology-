const { randomUUID } = require('node:crypto');

function readSupabaseConfig(env = process.env) {
  const url = env.SUPABASE_URL || '';
  const serviceRoleKey = env.SUPABASE_SERVICE_ROLE_KEY || '';
  const anonKey = env.SUPABASE_ANON_KEY || '';
  return {
    configured: Boolean(url && serviceRoleKey),
    url,
    serviceRoleKey,
    anonKey,
    missing: [!url && 'SUPABASE_URL', !serviceRoleKey && 'SUPABASE_SERVICE_ROLE_KEY'].filter(Boolean),
  };
}

function createSupabaseRepository(options = {}) {
  const config = readSupabaseConfig(options.env);
  let client = options.client || null;

  if (!client && config.configured) {
    let createClient;
    try {
      ({ createClient } = require('@supabase/supabase-js'));
    } catch (_error) {
      throw new Error('Supabase is configured but @supabase/supabase-js is not installed');
    }
    client = createClient(config.url, config.serviceRoleKey, {
      auth: { autoRefreshToken: false, persistSession: false },
    });
  }

  const enabled = Boolean(client && config.configured) || Boolean(options.client);
  return {
    status() {
      return { provider: enabled ? 'supabase' : 'local-json', configured: enabled, missing: enabled ? [] : config.missing, serviceRoleKeyServerOnly: true };
    },
    async getUser(accessToken) {
      if (!enabled || !accessToken) return null;
      const result = await client.auth.getUser(accessToken);
      if (result.error) throw result.error;
      return result.data.user || null;
    },
    async listEvents() {
      if (!enabled) return null;
      const result = await client.from('proof_events').select('event').order('created_at', { ascending: true });
      if (result.error) throw result.error;
      return (result.data || []).map((row) => row.event);
    },
    async appendEvent(event, userId = null) {
      if (!enabled) return null;
      const result = await client.from('proof_events').insert({ id: randomUUID(), user_id: userId, action: event.action, created_at: event.createdAt, event });
      if (result.error) throw result.error;
      return event;
    },
    async createRentalRequest(request, userId = null) {
      if (!enabled) return null;
      const result = await client.from('rental_requests').insert({ ...request, user_id: userId });
      if (result.error) throw result.error;
      return result.data && result.data[0] ? result.data[0] : request;
    },
  };
}

module.exports = { createSupabaseRepository, readSupabaseConfig };