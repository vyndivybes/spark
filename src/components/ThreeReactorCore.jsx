import React, { useEffect, useRef } from 'react';
import * as THREE from 'three';

/**
 * Cinema-grade Three.js 3D Holographic Arc-Reactor Core with real-time pointer parallax,
 * metallic-glass gyroscope rings, pulsing plasma icosahedron, and 3D orbital starfield.
 */
export default function ThreeReactorCore({ connected = false, ready = false, reduced = false, signal = 0 }) {
    const signalRef = useRef(0);
    signalRef.current = signal;
    const mountRef = useRef(null);

    useEffect(() => {
        const container = mountRef.current;
        if (!container) return undefined;

        let renderer;
        try {
            renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
        } catch {
            return undefined;
        }

        const width = container.clientWidth || 320;
        const height = container.clientHeight || 320;
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(width, height);
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.25;
        container.innerHTML = '';
        container.appendChild(renderer.domElement);

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);
        camera.position.set(0, 0, 6.2);

        // Volumetric lighting
        const ambient = new THREE.AmbientLight(0x0ea5e9, 0.8);
        const coreLight = new THREE.PointLight(connected ? 0x38bdf8 : 0x64748b, 4.5, 16);
        const rimLight = new THREE.PointLight(ready ? 0x34d399 : 0x2563eb, 3.2, 18);
        rimLight.position.set(3.5, 2.5, 4);
        const backLight = new THREE.PointLight(0x1d4ed8, 2.6, 18);
        backLight.position.set(-3.5, -2.5, -3);
        scene.add(ambient, coreLight, rimLight, backLight);

        const root = new THREE.Group();
        scene.add(root);

        // 1. Inner Plasma Icosahedron Core + Wireframe Shell
        const coreGeo = new THREE.IcosahedronGeometry(0.88, 2);
        const coreMat = new THREE.MeshPhysicalMaterial({
            color: connected ? 0x0284c7 : 0x334155,
            emissive: connected ? 0x38bdf8 : 0x1e293b,
            emissiveIntensity: connected ? 1.35 : 0.4,
            metalness: 0.25,
            roughness: 0.12,
            transmission: 0.55,
            thickness: 1.2,
            transparent: true,
            opacity: 0.92,
        });
        const coreMesh = new THREE.Mesh(coreGeo, coreMat);
        root.add(coreMesh);

        const cageGeo = new THREE.IcosahedronGeometry(1.06, 1);
        const cageMat = new THREE.MeshBasicMaterial({
            color: 0x7dd3fc,
            wireframe: true,
            transparent: true,
            opacity: 0.48,
        });
        const cageMesh = new THREE.Mesh(cageGeo, cageMat);
        root.add(cageMesh);

        // 2. Three Nested Metallic-Glass Gyroscope Rings
        const ringMatPrimary = new THREE.MeshStandardMaterial({
            color: 0x38bdf8,
            emissive: 0x0284c7,
            emissiveIntensity: 0.75,
            metalness: 0.85,
            roughness: 0.18,
        });
        const ringMatAccent = new THREE.MeshStandardMaterial({
            color: ready ? 0x34d399 : 0x60a5fa,
            emissive: ready ? 0x059669 : 0x1d4ed8,
            emissiveIntensity: 0.65,
            metalness: 0.9,
            roughness: 0.2,
        });

        const ring1 = new THREE.Mesh(new THREE.TorusGeometry(1.48, 0.032, 20, 120), ringMatPrimary);
        ring1.rotation.x = Math.PI * 0.32;

        const ring2 = new THREE.Mesh(new THREE.TorusGeometry(1.82, 0.024, 16, 120), ringMatAccent);
        ring2.rotation.y = Math.PI * 0.28;
        ring2.rotation.x = -Math.PI * 0.18;

        const ring3 = new THREE.Mesh(new THREE.TorusGeometry(2.16, 0.018, 16, 140), ringMatPrimary);
        ring3.rotation.x = Math.PI * 0.46;
        ring3.rotation.z = Math.PI * 0.12;

        // Segmented outer HUD arc ticks in 3D
        const ticksGroup = new THREE.Group();
        const tickGeo = new THREE.BoxGeometry(0.04, 0.16, 0.02);
        const tickMat = new THREE.MeshBasicMaterial({ color: 0x7dd3fc, transparent: true, opacity: 0.72 });
        for (let i = 0; i < 36; i += 1) {
            if (i % 3 === 0) continue;
            const angle = (i / 36) * Math.PI * 2;
            const tick = new THREE.Mesh(tickGeo, tickMat);
            tick.position.set(Math.cos(angle) * 2.42, Math.sin(angle) * 2.42, 0);
            tick.rotation.z = angle + Math.PI / 2;
            ticksGroup.add(tick);
        }

        root.add(ring1, ring2, ring3, ticksGroup);

        // 3. 3D Volumetric Orbital Particle Halo
        const particleCount = 420;
        const positions = new Float32Array(particleCount * 3);
        for (let i = 0; i < particleCount; i += 1) {
            const r = 1.3 + Math.random() * 1.65;
            const theta = Math.random() * Math.PI * 2;
            const phi = Math.acos(2 * Math.random() - 1);
            positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
            positions[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
            positions[i * 3 + 2] = r * Math.cos(phi) * 0.55;
        }
        const particlesGeo = new THREE.BufferGeometry();
        particlesGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
        const particlesMat = new THREE.PointsMaterial({
            color: 0x7dd3fc,
            size: 0.036,
            transparent: true,
            opacity: 0.78,
            blending: THREE.AdditiveBlending,
            depthWrite: false,
        });
        const particles = new THREE.Points(particlesGeo, particlesMat);
        root.add(particles);

        // Pointer Parallax tracking
        const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
        const onPointerMove = (e) => {
            const nx = (e.clientX / Math.max(window.innerWidth, 1)) * 2 - 1;
            const ny = (e.clientY / Math.max(window.innerHeight, 1)) * 2 - 1;
            pointer.tx = nx * 0.55;
            pointer.ty = -ny * 0.42;
        };
        window.addEventListener('pointermove', onPointerMove, { passive: true });

        const onResize = () => {
            if (!container) return;
            const w = container.clientWidth || 320;
            const h = container.clientHeight || 320;
            camera.aspect = w / h;
            camera.updateProjectionMatrix();
            renderer.setSize(w, h);
            if (reduced) renderer.render(scene, camera);
        };
        window.addEventListener('resize', onResize);

        let frameId = 0;
        const clock = new THREE.Clock();
        const animate = () => {
            if (!reduced) frameId = requestAnimationFrame(animate);
            const t = clock.getElapsedTime();
            if (!reduced) {
                pointer.x += (pointer.tx - pointer.x) * 0.06;
                pointer.y += (pointer.ty - pointer.y) * 0.06;
                root.rotation.y = pointer.x;
                root.rotation.x = pointer.y * 0.65;

                const pulse = 1 + signalRef.current * 0.16;
                coreMesh.scale.setScalar(pulse);
                coreMesh.rotation.y = t * 0.45;
                cageMesh.rotation.y = -t * 0.32;
                cageMesh.rotation.x = t * 0.2;

                ring1.rotation.z = t * 0.55;
                ring1.rotation.y = Math.sin(t * 0.4) * 0.35;
                ring2.rotation.z = -t * 0.42;
                ring2.rotation.x = -Math.PI * 0.18 + Math.cos(t * 0.35) * 0.28;
                ring3.rotation.z = t * 0.25;
                ticksGroup.rotation.z = -t * 0.14;
                particles.rotation.y = t * 0.12;
                particles.rotation.z = t * 0.06;
            }
            renderer.render(scene, camera);
        };
        animate();

        return () => {
            cancelAnimationFrame(frameId);
            window.removeEventListener('pointermove', onPointerMove);
            window.removeEventListener('resize', onResize);
            coreGeo.dispose();
            coreMat.dispose();
            cageGeo.dispose();
            cageMat.dispose();
            ringMatPrimary.dispose();
            ringMatAccent.dispose();
            tickGeo.dispose();
            tickMat.dispose();
            particlesGeo.dispose();
            particlesMat.dispose();
            renderer.dispose();
        };
    }, [connected, ready, reduced]);

    return (
        <div
            ref={mountRef}
            aria-hidden="true"
            style={{
                width: 'min(300px, 42dvh, 68vw)',
                aspectRatio: '1',
                position: 'relative',
                filter: 'drop-shadow(0 0 36px rgba(14, 165, 233, 0.38))',
            }}
        />
    );
}
