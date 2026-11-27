const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

test('jarvisSpeakOrb computes bounded speech power and draws concentric HUD rings', async () => {
    const mod = await import(
        pathToFileURL(path.resolve(__dirname, '../src/utils/jarvisSpeakOrb.mjs')).href
    );
    assert.equal(mod.computeSpeakPower(0, [0, 0, 0, 0]), 0);
    assert.equal(mod.computeSpeakPower(1.5, [0.2, 0.3]), 1);
    assert.equal(mod.computeSpeakPower(0.2, [0.6, 0.1, 0, 0]), 0.6);

    let arcs = 0;
    const fakeCtx = {
        save() {},
        restore() {},
        translate() {},
        beginPath() {},
        arc() { arcs += 1; },
        moveTo() {},
        lineTo() {},
        stroke() {},
        fill() {},
        setLineDash() {},
        createRadialGradient() { return { addColorStop() {} }; },
    };
    mod.drawJarvisSpeakOrb(fakeCtx, 300, 200, 90, 1.2, 0.7, [0.5, 0.4, 0.3, 0.2], false);
    assert.ok(arcs >= 4);
});
