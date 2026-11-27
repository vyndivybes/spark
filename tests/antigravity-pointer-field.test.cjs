const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

test('antigravityPointerField forms oriented ring around trailing cursor and respects reducedMotion', async () => {
    const mod = await import(
        pathToFileURL(path.resolve(__dirname, '../src/utils/antigravityPointerField.mjs')).href
    );
    const field = mod.createAntigravityField(120, 800, 500);
    const cursor = { x: 400, y: 250, vx: 0, vy: 0, active: true };

    // Step multiple frames so ringPos trails to cursor and ring particles swell
    for (let i = 0; i < 12; i++) {
        mod.stepAntigravityField(field, cursor, 0.016, i * 0.016);
    }

    assert.ok(Math.hypot(field.ringX - 400, field.ringY - 250) < 25);
    const ringRadius = 500 * 0.22; // 110
    const onRing = field.particles.filter(
        (p) => Math.abs(Math.hypot(p.homeX - 400, p.homeY - 250) - ringRadius) < 20
    );
    const far = field.particles.filter(
        (p) => Math.hypot(p.homeX - 400, p.homeY - 250) > 250
    );
    assert.ok(onRing.length > 0 && far.length > 0);
    const avgRingScale = onRing.reduce((s, p) => s + p.scale, 0) / onRing.length;
    const avgFarScale = far.reduce((s, p) => s + p.scale, 0) / far.length;
    assert.ok(avgRingScale > avgFarScale, 'particles on the ring should swell larger than far particles');

    const snapshot = field.particles[0].x;
    mod.stepAntigravityField(field, cursor, 0.016, 1.0, { reducedMotion: true });
    assert.equal(field.particles[0].x, snapshot);
});
