import React, { useEffect, useRef } from 'react';
import {
    createAntigravityField,
    resizeAntigravityField,
    stepAntigravityField,
    drawAntigravityField,
} from '../utils/antigravityPointerField.mjs';

export default function AntigravityBackdrop() {
    const canvasRef = useRef(null);

    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas) return undefined;
        const ctx = canvas.getContext('2d', { alpha: true });
        if (!ctx) return undefined;

        const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
        const field = createAntigravityField(380, window.innerWidth || 1280, window.innerHeight || 720);
        const cursor = { x: 0, y: 0, vx: 0, vy: 0, active: false };
        let w = 1;
        let h = 1;
        let frame = 0;
        let last = 0;
        let elapsed = 0;

        const resize = () => {
            w = Math.max(1, window.innerWidth);
            h = Math.max(1, window.innerHeight);
            const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
            canvas.width = Math.round(w * dpr);
            canvas.height = Math.round(h * dpr);
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            resizeAntigravityField(field, w, h);
        };
        resize();
        window.addEventListener('resize', resize);

        const onMove = (e) => {
            cursor.vx = e.clientX - cursor.x;
            cursor.vy = e.clientY - cursor.y;
            cursor.x = e.clientX;
            cursor.y = e.clientY;
            cursor.active = true;
        };
        const onLeave = () => {
            cursor.active = false;
            cursor.vx = 0;
            cursor.vy = 0;
        };
        window.addEventListener('pointermove', onMove, { passive: true });
        window.addEventListener('pointerleave', onLeave);

        const draw = (now) => {
            frame = requestAnimationFrame(draw);
            if (document.hidden || now - last < 16) return;
            const dt = Math.min((now - last) / 1000 || 0.016, 0.05);
            last = now;
            if (!reduced.matches) elapsed += dt;

            stepAntigravityField(field, cursor, dt, elapsed, { reducedMotion: reduced.matches });
            cursor.vx *= 0.82;
            cursor.vy *= 0.82;

            ctx.clearRect(0, 0, w, h);
            ctx.globalCompositeOperation = 'lighter';
            drawAntigravityField(ctx, field, cursor);
        };
        frame = requestAnimationFrame(draw);

        return () => {
            cancelAnimationFrame(frame);
            window.removeEventListener('resize', resize);
            window.removeEventListener('pointermove', onMove);
            window.removeEventListener('pointerleave', onLeave);
        };
    }, []);

    return (
        <canvas
            ref={canvasRef}
            aria-hidden="true"
            className="fixed inset-0 w-full h-full pointer-events-none z-[1]"
        />
    );
}
