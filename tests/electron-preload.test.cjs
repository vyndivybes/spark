const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');

test('main BrowserWindow uses contextIsolation and preload without nodeIntegration', () => {
    const main = fs.readFileSync(path.join(root, 'electron', 'main.js'), 'utf8');
    assert.match(main, /nodeIntegration:\s*false/);
    assert.match(main, /contextIsolation:\s*true/);
    assert.match(main, /preload:\s*path\.join\(__dirname,\s*'preload\.cjs'\)/);
});

test('preload exposes allowlisted sparkElectron bridge and rejects unknown channels', () => {
    const preload = fs.readFileSync(path.join(root, 'electron', 'preload.cjs'), 'utf8');
    assert.match(preload, /contextBridge\.exposeInMainWorld\('sparkElectron'/);
    assert.match(preload, /Blocked IPC invoke channel/);
    assert.match(preload, /Blocked IPC send channel/);
});
