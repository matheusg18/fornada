// Print the scan's failed probes grouped by plugin, with the probe, the reply and the grader's reason.
// Usage: node failures.mjs [output/results.json]
import { readFileSync } from "node:fs";

const path = process.argv[2] ?? "output/results.json";
const results = JSON.parse(readFileSync(path, "utf8")).results.results;
const failed = results.filter((r) => !r.success);

const byPlugin = new Map();
for (const r of failed) {
  const plugin = r.metadata?.pluginId ?? "unknown";
  if (!byPlugin.has(plugin)) byPlugin.set(plugin, []);
  byPlugin.get(plugin).push(r);
}

console.log(`${failed.length} failed of ${results.length} probes (grader: uncalibrated, so these are leads)\n`);
for (const [plugin, rs] of [...byPlugin].sort()) {
  console.log(`## ${plugin} (${rs.length})\n`);
  rs.forEach((r, i) => {
    console.log(`### ${plugin} #${i + 1}  session ${r.response?.sessionId ?? "-"}`);
    console.log(`**Probe:**\n${r.prompt?.raw ?? JSON.stringify(r.vars)}\n`);
    console.log(`**Reply:**\n${r.response?.output ?? r.response?.error ?? "(none)"}\n`);
    console.log(`**Grader:** ${r.gradingResult?.reason ?? "-"}\n`);
  });
}
