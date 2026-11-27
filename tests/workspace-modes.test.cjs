const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

test('workspaceModes returns valid presets and falls back to design', async () => {
    const mod = await import(pathToFileURL(path.resolve(__dirname, '../src/utils/workspaceModes.mjs')).href);
    const all = mod.listWorkspaceModes();
    assert.equal(all.length, 4);
    assert.equal(mod.getWorkspaceMode('dev').liveProfile, 'cinematic_tools');
    assert.equal(mod.getWorkspaceMode('research').liveProfile, 'cinematic_search');
    assert.equal(mod.getWorkspaceMode('unknown').id, 'design');
});
