/**
 * Identical Canvas 2D implementation of the antigravity.google pointer ring effect:
 * - Jittered uniform particle grid with harmonic ambient drift
 * - Smoothly trailing ringPos following the pointer
 * - Dual-band smoothstep ring (t, t2, t3) that scales & pinches particles into a ring
 * - Radially oriented rounded-capsule particles pointing toward ringPos
 */

const COLORS = [
    [66, 133, 244],   // Antigravity blue
    [139, 92, 246],   // Violet
    [56, 189, 248],   // Cyan
];

function smoothstep(edge0, edge1, x) {
    const t = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0 || 1)));
    return t * t * (3 - 2 * t);
}

function mixColor(a, b, t) {
    return [
        Math.round(a[0] + (b[0] - a[0]) * t),
        Math.round(a[1] + (b[1] - a[1]) * t),
        Math.round(a[2] + (b[2] - a[2]) * t),
    ];
}

export function createAntigravityField(count = 420, width = 800, height = 500) {
    const cols = Math.max(10, Math.round(Math.sqrt(count * (width / Math.max(1, height)))));
    const rows = Math.max(8, Math.round(count / cols));
    const particles = [];
    let idx = 0;
    for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
            const jx = (((idx * 73 + r * 19) % 100) / 100 - 0.5) * 0.72;
            const jy = (((idx * 137 + c * 23) % 100) / 100 - 0.5) * 0.72;
            const nx = (c + 0.5 + jx) / cols;
            const ny = (r + 0.5 + jy) / rows;
            const homeX = nx * width;
            const homeY = ny * height;
            particles.push({
                nx,
                ny,
                x: homeX,
                y: homeY,
                homeX,
                homeY,
                scale: 0.25,
                angle: 0,
                seed: ((idx * 1618033) % 1000) / 1000,
                vx: 0,
                vy: 0,
            });
            idx++;
        }
    }
    return {
        width,
        height,
        ringX: width * 0.5,
        ringY: height * 0.5,
        particles,
    };
}

export function resizeAntigravityField(field, width, height) {
    if (!field || width <= 0 || height <= 0) return;
    const sx = field.width > 0 ? width / field.width : 1;
    const sy = field.height > 0 ? height / field.height : 1;
    field.width = width;
    field.height = height;
    field.ringX *= sx;
    field.ringY *= sy;
    for (const p of field.particles) {
        p.homeX = p.nx * width;
        p.homeY = p.ny * height;
        p.x *= sx;
        p.y *= sy;
    }
}

export function stepAntigravityField(field, cursor, dt = 0.016, t = 0, options = {}) {
    const { reducedMotion = false } = options;
    if (!field || reducedMotion) return;

    const minDim = Math.max(1, Math.min(field.width, field.height));
    const ringRadius = minDim * 0.22;
    const ringWidth = minDim * 0.06;
    const ringWidth2 = minDim * 0.02;
    const ringDisplacement = 0.34;

    const targetRingX = cursor && cursor.active ? cursor.x : field.width * 0.5 + Math.cos(t * 0.09) * field.width * 0.12;
    const targetRingY = cursor && cursor.active ? cursor.y : field.height * 0.48 + Math.sin(t * 0.12) * field.height * 0.1;

    const lerp = 1 - Math.exp(-2.2 * Math.min(dt, 0.05));
    field.ringX += (targetRingX - field.ringX) * lerp;
    field.ringY += (targetRingY - field.ringY) * lerp;

    const time = t * 0.14;
    for (const p of field.particles) {
        const dx = p.homeX - field.ringX;
        const dy = p.homeY - field.ringY;
        const dist = Math.hypot(dx, dy);
        const jitter = Math.sin(p.nx * 12.4 + p.ny * 17.8 + time * 1.4) * (minDim * 0.004);
        const dist1 = Math.hypot(dx + jitter, dy - jitter);

        let bandOuter =
            smoothstep(ringRadius - ringWidth * 2, ringRadius, dist) -
            smoothstep(ringRadius, ringRadius + ringWidth, dist1);
        let bandInner =
            smoothstep(ringRadius - ringWidth2 * 2, ringRadius, dist) -
            smoothstep(ringRadius, ringRadius + ringWidth2, dist1);
        const inside = smoothstep(ringRadius + ringWidth2, ringRadius, dist);

        bandOuter = Math.max(0, bandOuter);
        bandInner = Math.max(0, bandInner);

        let targetScale =
            bandOuter * bandOuter +
            bandInner * bandInner * bandInner * 3.0 +
            inside * 0.38;

        const ambientWave = (Math.sin(p.nx * 9.0 + time) * Math.cos(p.ny * 8.0 - time * 0.8) + 1.0) * 0.5;
        targetScale += ambientWave * 0.35 + 0.16;

        // Harmonic ambient displacement
        const dispX = Math.sin(p.nx * 20 + time * 3.2 + p.seed * 6.28) * minDim * 0.008;
        const dispY = Math.cos(p.ny * 20 + time * 2.7 + p.seed * 6.28) * minDim * 0.008;

        // Ring pull/pinch displacement toward ringPos
        const pull = Math.pow(bandInner, 0.75) * ringDisplacement;
        const nextX = p.homeX + dispX - (field.ringX - p.homeX) * pull * 0.28;
        const nextY = p.homeY + dispY - (field.ringY - p.homeY) * pull * 0.28;

        p.vx = nextX - p.x;
        p.vy = nextY - p.y;
        p.x += p.vx * lerp;
        p.y += p.vy * lerp;
        p.scale += (targetScale - p.scale) * lerp;
        p.angle = Math.atan2(field.ringY - p.y, field.ringX - p.x);
    }
}

export function drawAntigravityField(ctx, field, cursor) {
    if (!ctx || !field) return;

    for (const p of field.particles) {
        const s = Math.max(0.18, p.scale);
        const len = 2.4 + s * 2.2;
        const thick = 0.35 + Math.min(0.2, s * 0.08);
        const r = thick * 0.5;

        const blend = (Math.sin(p.nx * 3.1 + p.ny * 2.4 + p.seed * 3.0) + 1) * 0.5;
        const rgb = blend < 0.5
            ? mixColor(COLORS[0], COLORS[1], blend * 2)
            : mixColor(COLORS[1], COLORS[2], (blend - 0.5) * 2);

        const alpha = Math.min(0.56, 0.16 + s * 0.22);
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.angle);
        ctx.fillStyle = `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${alpha.toFixed(3)})`;
        ctx.beginPath();
        if (typeof ctx.roundRect === 'function') {
            ctx.roundRect(-len * 0.5, -thick * 0.5, len, thick, r);
        } else {
            ctx.rect(-len * 0.5, -thick * 0.5, len, thick);
        }
        ctx.fill();
        ctx.restore();
    }

    if (cursor && cursor.active) {
        const grad = ctx.createRadialGradient(field.ringX, field.ringY, 0, field.ringX, field.ringY, 140);
        grad.addColorStop(0, 'rgba(66, 133, 244, 0.08)');
        grad.addColorStop(0.6, 'rgba(139, 92, 246, 0.04)');
        grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(field.ringX, field.ringY, 140, 0, Math.PI * 2);
        ctx.fill();
    }
}
