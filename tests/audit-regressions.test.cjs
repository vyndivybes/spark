'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const esbuild = require('esbuild');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const root = path.resolve(__dirname, '..');

test('Search Knowledge mission preset uses runtime-supported search_documents step', () => {
    const src = fs.readFileSync(path.join(root, 'src/components/IntelligenceConsole.jsx'), 'utf8');
    assert.match(src, /setTitle\('Search project knowledge'\);setPlan\(JSON\.stringify\(\[\{action:'search_documents',args:\{query:'summary'\},depends:\[\]\}\]/);
    assert.doesNotMatch(src, /setPlan\([^)]*memory_search/);
});

test('IntegrationSyncPanel distinguishes stale, failed, waiting, setup, and kill-switch disabled states', () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'spark-sync-panel-test-'));
    try {
        const outfile = path.join(dir, 'sync-panel.cjs');
        esbuild.buildSync({
            entryPoints: [path.join(root, 'src/components/IntegrationSyncPanel.jsx')],
            outfile,
            bundle: true,
            platform: 'node',
            format: 'cjs',
            external: ['react'],
            logLevel: 'silent',
        });
        const src = fs.readFileSync(path.join(root, 'src/components/IntegrationSyncPanel.jsx'), 'utf8');
        assert.doesNotMatch(src, /Needs Sign-In/);
        for (const label of [
            'Up to date',
            'Stale snapshot',
            'Sync failed',
            'Waiting for first sync',
            'Setup required',
            'Disabled by kill switch',
            'Next retry',
        ]) {
            assert.ok(src.includes(label), `Expected IntegrationSyncPanel to include "${label}"`);
        }
        const Module = require('node:module');
        const mod = new Module(outfile, module);
        mod.filename = outfile;
        mod.paths = module.paths;
        mod._compile(fs.readFileSync(outfile, 'utf8'), outfile);
        const html = renderToStaticMarkup(React.createElement(mod.exports.default, { socket: { connected: false } }));
        assert.match(html, /Automatic synchronization/);
    } finally {
        fs.rmSync(dir, { recursive: true, force: true });
    }
});

test('Electron main process enforces assertBridgeEnabled on Jarvis, experiences, spatial, and node IPC', () => {
    const main = fs.readFileSync(path.join(root, 'electron/main.js'), 'utf8');
    assert.match(main, /function assertBridgeEnabled\(target\)/);
    assert.match(main, /case 'open-portal':\s*assertBridgeEnabled\(request\.portal\)/);
    assert.match(main, /case 'open':\s*assertBridgeEnabled\('vaos'\)/);
    assert.match(main, /ipcMain\.handle\('spark:open-experience'[\s\S]*?assertBridgeEnabled\(name\)/);
    assert.match(main, /ipcMain\.handle\('spark:spatial-launch'[\s\S]*?assertBridgeEnabled\(mode\)/);
    assert.match(main, /ipcMain\.handle\('spark:cockpit-nodes'[\s\S]*?assertBridgeEnabled\(request\?\.source \|\| 'graphify'\)/);
});
