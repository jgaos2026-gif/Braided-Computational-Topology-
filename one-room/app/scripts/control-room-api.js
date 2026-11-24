(function () {
  const defaultApiBase = '/api';
  const fallbackApiBase = 'http://127.0.0.1:3000/api';

  function getApiBases() {
    const bases = [defaultApiBase];
    if (window.location.port !== '3000') {
      bases.push(fallbackApiBase);
    }
    return bases;
  }

  async function requestJson(pathname, options = {}) {
    const requestOptions = {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    };

    const errors = [];
    for (const apiBase of getApiBases()) {
      try {
        const response = await fetch(`${apiBase}${pathname}`, requestOptions);
        const responseText = await response.text();
        let data = null;
        if (responseText) {
          try {
            data = JSON.parse(responseText);
          } catch (_error) {
            data = null;
          }
        }

        if (response.ok) {
          // For POST requests, ensure we got valid data back
          if (options.method === 'POST' && (!data || typeof data !== 'object')) {
            errors.push('Server returned invalid response for POST request');
            continue;
          }
          return data;
        }

        errors.push(data?.error || response.statusText || 'Request failed');
      } catch (error) {
        errors.push(error?.message || 'Request failed');
      }
    }

    throw new Error(errors[errors.length - 1] || 'Request failed');
  }

  window.jgaosApi = {
    async health() {
      return requestJson('/health');
    },
    async getTopology() {
      return requestJson('/topology');
    },
    async getSubsystems() {
      return requestJson('/subsystems');
    },
    async getProgramIndex() {
      return requestJson('/program-index');
    },
    async getBrickOneClip() {
      return requestJson('/brick-one-clip');
    },
    async getEvents() {
      return requestJson('/events');
    },
    async getUapReverseEngineering() {
      return requestJson('/uap-reverse-engineering');
    },
    async getHardening() {
      return requestJson('/hardening');
    },
    async getWatchRoom() {
      return requestJson('/watch-room');
    },
    async getSovereignPairing() {
      return requestJson('/sovereign-pairing');
    },
    async getSovereignMemory() {
      return requestJson('/sovereign-memory');
    },
    async createEvent(payload) {
      return requestJson('/events', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
    },
  };
})();
