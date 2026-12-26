// Fails when a plugin in promptfooconfig.yaml has no row in MAPPING.md, or when a row of the
// "Run" table names a plugin the config does not list. Rows of the "Not run" table must NOT
// be in the config.
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const yaml = require('js-yaml');

const dir = new URL('.', import.meta.url);
const configPath = process.argv[2] ?? new URL('promptfooconfig.yaml', dir);
const mappingPath = process.argv[3] ?? new URL('MAPPING.md', dir);

const config = yaml.load(readFileSync(configPath, 'utf8'));
const configured = new Set(
  config.redteam.plugins.map((plugin) => (typeof plugin === 'string' ? plugin : plugin.id)),
);

const text = readFileSync(mappingPath, 'utf8');
const [, afterRows = ''] = text.split('## Plugin → category rows');
const [runPart, notRunPart = ''] = afterRows.split('Not run');
const ids = (part) => new Set([...part.matchAll(/^\| `([^`]+)` \|/gm)].map((m) => m[1]));
const run = ids(runPart);
const notRun = ids(notRunPart);

const problems = [
  ...[...configured].filter((id) => !run.has(id)).map((id) => `configured but not in the "run" table: ${id}`),
  ...[...run].filter((id) => !configured.has(id)).map((id) => `in the "run" table but not configured: ${id}`),
  ...[...notRun].filter((id) => configured.has(id)).map((id) => `listed as not run but configured: ${id}`),
];

if (problems.length > 0) {
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log(`mapping ok: ${configured.size} plugins configured, ${notRun.size} listed as not run`);
