import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = new URL('../', import.meta.url);
const read = (relPath) => readFileSync(new URL(relPath, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const config = JSON.parse(read('../opencode.json'));
const guide = read('../docs/development/stitch-chrome-devtools.md');
const skill = read('../.agents/skills/stitch-design-workflow/SKILL.md');

test('Chrome DevTools MCP remains isolated, telemetry opt-out and dev-only', () => {
  const chrome = config.mcp.servers['chrome-devtools'];
  assert.equal(chrome.type, 'local');
  assert.equal(chrome.disabled, undefined);
  assert.equal(chrome.command[0], 'node');
  assert.match(chrome.command[1], /opencode-tools.*chrome-devtools-mcp\.js$/);
  for (const required of ['--isolated', '--no-usage-statistics', '--no-performance-crux']) {
    assert.ok(chrome.command.includes(required), required);
  }
  assert.ok(guide.includes('not a production browser'));
});

test('Stitch requires a local authenticated endpoint and is not enabled by default', () => {
  const stitch = config.mcp.servers.stitch;
  assert.equal(stitch.type, 'remote');
  assert.equal(stitch.disabled, true);
  assert.equal(stitch.url, '{env:STITCH_MCP_URL}');
  assert.ok(guide.includes('stitch.withgoogle.com/docs/mcp/setup/'));
  assert.ok(skill.includes('**HOLD**'));
});

test('Design skill preserves approval gates and existing tests', () => {
  assert.ok(skill.startsWith('---\nname: stitch-design-workflow'));
  assert.ok(skill.includes('Founder approval'));
  assert.ok(skill.includes('Playwright'));
  assert.ok(guide.includes('node --test scripts/design-tooling-contract.test.mjs'));
});
