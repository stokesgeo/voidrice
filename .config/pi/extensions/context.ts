import * as path from 'node:path';
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';
import { Type } from 'typebox';
import { openPack } from '../context-pack.mjs';

const packRoot = path.resolve(__dirname, '..');
const escapeDisplay = (value: string) => value.replace(/[\u007f-\u009f\u2028-\u202e\u2066-\u2069]/g, c => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`);
const reply = (value: unknown, error = false) => ({ content: [{ type: 'text' as const, text: escapeDisplay(JSON.stringify(value)) }], details: value, ...(error ? { isError: true } : {}) });

export default function (pi: ExtensionAPI) {
  pi.registerTool({
    name: 'context_search', label: 'Search local context',
    description: 'Search the packaged allowlisted plaintext user/OpenBSD/workflow context, with exact source paths, line excerpts and SHA256. Lexical only, not personal corpus or web. No implicit source execution.',
    parameters: Type.Object({ query: Type.String({ minLength: 1, maxLength: 200 }) }),
    async execute(_id, params) {
      try { return reply({ coverage: 'packaged allowlist only; lexical ranked top 8, not exhaustive corpus search', results: openPack(packRoot).search(params.query) }); }
      catch (error) { return reply({ error: error.message }, true); }
    },
  });
  pi.registerTool({
    name: 'context_read', label: 'Read local context',
    description: 'Read one exact context manifest path with SHA256 verification. Search first for paths; unconfigured external services remain unavailable.',
    parameters: Type.Object({ path: Type.String({ minLength: 1, maxLength: 300 }) }),
    async execute(_id, params) {
      try { return reply(openPack(packRoot).read(params.path)); }
      catch (error) { return reply({ error: error.message }, true); }
    },
  });
}
