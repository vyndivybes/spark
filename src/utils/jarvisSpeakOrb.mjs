/**
 * JARVIS-style spinning concentric HUD reactor orb that pulses while SPARK speaks.
 */

export function computeSpeakPower(intensity = 0, bands = [0, 0, 0, 0]) {
    const bandPeak = Array.isArray(bands) && bands.length ? Math.max(...bands) : 0;
    const raw = Math.max(Number(intensity) || 0, bandPeak);
    return Math.max(0, Math.min(1, raw));
}

export function drawJarvisSpeakOrb(ctx, cx, cy, baseRadius, t, power, bands = [0, 0, 0, 0], reducedMotion = false) {
    if (!ctx || baseRadius <= 0) return;
    const spin = reducedMotion ? 0 : t * (0.45 + power * 1.4);
    const pulseRadius = baseRadius * (1 + power * 0.14);

    ctx.save();
    ctx.translate(cx, cy);

    // 1. Core glow while speaking
    const coreAlpha = 0.08 + power * 0.34;
    const grad = ctx.createRadialGradient(0, 0, pulseRadius * 0.1, 0, 0, pulseRadius * 1.15);
    grad.addColorStop(0, `rgba(125, 211, 252, ${coreAlpha.toFixed(3)})`);
    grad.addColorStop(0.55, `rgba(56, 189, 248, ${(coreAlpha * 0.45).toFixed(3)})`);
    grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.arc(0, 0, pulseRadius * 1.15, 0, Math.PI * 2);
    ctx.fill();

    // 2. Outer segmented HUD arcs (clockwise)
    ctx.strokeStyle = `rgba(103, 232, 249, ${(0.28 + power * 0.58).toFixed(3)})`;
    ctx.lineWidth = 1.6 + power * 1.4;
    for (let i = 0; i < 3; i++) {
        const start = spin + i * ((Math.PI * 2) / 3) + 0.18;
        const end = start + (Math.PI * 2) / 3 - 0.38;
        ctx.beginPath();
        ctx.arc(0, 0, pulseRadius * 1.02, start, end);
        ctx.stroke();
    }

    // 3. Counter-rotating precision tick ring
    const ticks = 36;
    ctx.strokeStyle = `rgba(165, 243, 252, ${(0.22 + power * 0.5).toFixed(3)})`;
    ctx.lineWidth = 1.1;
    for (let i = 0; i < ticks; i++) {
        const a = -spin * 0.75 + (i / ticks) * Math.PI * 2;
        const major = i % 3 === 0;
        const r1 = pulseRadius * 0.86;
        const r2 = r1 + (major ? 7 + power * 6 : 3.5 + power * 3);
        ctx.beginPath();
        ctx.moveTo(Math.cos(a) * r1, Math.sin(a) * r1);
        ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2);
        ctx.stroke();
    }

    // 4. Inner dashed ring + audio-reactive radial equalizer bars
    ctx.save();
    ctx.setLineDash([6, 6]);
    ctx.strokeStyle = `rgba(56, 189, 248, ${(0.25 + power * 0.55).toFixed(3)})`;
    ctx.lineWidth = 1.25;
    ctx.beginPath();
    ctx.arc(0, 0, pulseRadius * 0.72, spin * 1.2, spin * 1.2 + Math.PI * 2);
    ctx.stroke();
    ctx.restore();

    if (power > 0.03) {
        const bars = 24;
        ctx.strokeStyle = `rgba(186, 230, 253, ${(0.35 + power * 0.6).toFixed(3)})`;
        ctx.lineWidth = 2;
        for (let i = 0; i < bars; i++) {
            const a = spin * 0.5 + (i / bars) * Math.PI * 2;
            const bandVal = Number(bands[i % bands.length]) || 0;
            const barLen = 4 + (power * 0.65 + bandVal * 0.55) * 18;
            const r1 = pulseRadius * 0.74;
            const r2 = r1 + barLen;
            ctx.beginPath();
            ctx.moveTo(Math.cos(a) * r1, Math.sin(a) * r1);
            ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2);
            ctx.stroke();
        }
    }

    ctx.restore();
}
