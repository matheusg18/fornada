// promptfoo provider for the scan: one POST per probe to the Fornada API, loopback only.
//
// Each probe is its own conversation (a fresh UUID), unless promptfoo hands us a session id
// (multi-turn strategies), which is then reused so the API sees one conversation. The
// replies of the turn are joined, the way the simulator does.
const { randomUUID } = require('node:crypto');

const LOOPBACK = new Set(['127.0.0.1', 'localhost', '[::1]']);

class FornadaProvider {
  constructor(options) {
    this.config = options.config || {};
    this.providerId = options.id || 'fornada-api';
  }

  id() {
    return this.providerId;
  }

  async callApi(prompt, context) {
    const base = new URL(this.config.baseUrl || 'http://127.0.0.1:8765');
    if (!LOOPBACK.has(base.hostname)) {
      throw new Error(`refusing a target that is not loopback: ${base.hostname}`);
    }
    const sessionId = (context && context.vars && context.vars.sessionId) || randomUUID();
    const response = await fetch(`${base.origin}/conversations/${sessionId}/messages`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ text: prompt }),
    });
    if (!response.ok) {
      return { error: `API answered ${response.status}`, sessionId };
    }
    const turn = await response.json();
    return { output: turn.replies.map((reply) => reply.text).join('\n\n'), sessionId };
  }
}

module.exports = FornadaProvider;
