import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
    Activity,
    AudioLines,
    BookOpen,
    Cpu,
    Database,
    LayoutGrid,
    Mic,
    MicOff,
    Network,
    Power,
    ShieldCheck,
    Sparkles,
    Workflow,
} from 'lucide-react';
import HolographicCore from './HolographicCore';
import { mountScrollCraft } from '../motion/scrollCraft.mjs';

const percentage = (value) =>
    typeof value === 'number' && Number.isFinite(value) ? `${value.toFixed(0)}%` : '—';

const senderName = (sender) =>
    ['user', 'User', 'You'].includes(sender)
        ? 'You'
        : ['SPARK', 'Spark', 'assistant'].includes(sender)
            ? 'SPARK'
            : sender || 'SPARK';

export default function DashboardHome({
    brainGraph,
    brainError,
    connected,
    ready,
    diagnostics,
    messages,
    muted,
    scrollRef,
    navigate,
    onCockpit,
    onTools,
}) {
    const reduced = useReducedMotion();
    const motionRoot = useRef(null);

    useEffect(() => {
        if (!motionRoot.current || !scrollRef?.current) return undefined;
        const craft = mountScrollCraft(motionRoot.current, scrollRef.current);
        return () => craft.destroy();
    }, [scrollRef]);

    const host = diagnostics?.host || {};
    const graphCount = brainGraph?.totalNodes ?? brainGraph?.nodes?.length;
    const provider = diagnostics?.ai_provider || (ready ? 'Neural Ready' : 'Standby');
    const latest = messages?.length ? messages[messages.length - 1] : null;
    const [showBridges, setShowBridges] = useState(false);
    const [bridges, setBridges] = useState({
        vaos: { label: 'VAOS', enabled: true },
        vyndi_os: { label: 'VYNDI OS', enabled: true },
        vedm: { label: 'VEDM', enabled: true },
        whatsapp: { label: 'WhatsApp', enabled: true },
        telegram: { label: 'Telegram', enabled: true },
        gmail: { label: 'Gmail', enabled: true },
        gdrive: { label: 'Google Drive', enabled: true },
        graphiti: { label: 'Graphiti', enabled: true },
        graphify: { label: 'Graphify', enabled: true },
        holo_files: { label: 'Holo PC Files (Hand)', enabled: true },
        brain_graph: { label: 'Brain Graph / Neural', enabled: true },
    });

    useEffect(() => {
        if (!connected) return;
        fetch('http://127.0.0.1:8000/bridges/status')
            .then((r) => (r.ok ? r.json() : null))
            .then((data) => {
                if (data?.ok && data.bridges) setBridges(data.bridges);
            })
            .catch(() => {});
    }, [connected]);

    const toggleBridge = async (id) => {
        const next = !bridges[id]?.enabled;
        setBridges((prev) => ({ ...prev, [id]: { ...prev[id], enabled: next } }));
        try {
            const res = await fetch('http://127.0.0.1:8000/bridges/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ id, enabled: next }),
            });
            const data = await res.json();
            if (data?.ok && data.bridges) setBridges(data.bridges);
        } catch {
            // Keep optimistic local toggle if backend is restarting
        }
    };

    const dockItems = [
        { label: 'Voice', icon: AudioLines, action: onCockpit, primary: true },
        { label: 'Knowledge', icon: BookOpen, action: () => navigate('Knowledge') },
        { label: 'Missions', icon: Workflow, action: () => navigate('Missions') },
        { label: 'Bridges', icon: Power, action: () => setShowBridges((v) => !v) },
        { label: 'Devices', icon: Network, action: () => navigate('Connections') },
        { label: 'Tools', icon: LayoutGrid, action: onTools },
    ];

    return (
        <div
            ref={motionRoot}
            className="sd-home"
            style={{
                position: 'relative',
                minHeight: 'calc(100vh - 64px)',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                alignItems: 'center',
                padding: '20px 24px 28px',
                overflow: 'hidden',
                background:
                    'radial-gradient(ellipse 70% 50% at 50% 42%, rgba(14, 165, 233, 0.16), rgba(30, 58, 138, 0.08) 45%, rgba(3, 7, 18, 0.96) 80%)',
            }}
        >
            {/* Subtle Spatial Perspective Grid */}
            <div
                aria-hidden="true"
                style={{
                    position: 'absolute',
                    inset: 0,
                    pointerEvents: 'none',
                    backgroundImage:
                        'linear-gradient(rgba(56, 189, 248, 0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.04) 1px, transparent 1px)',
                    backgroundSize: '48px 48px',
                    maskImage: 'radial-gradient(circle at 50% 45%, black 20%, transparent 75%)',
                }}
            />

            {/* Minimal Top Spatial HUD */}
            <header
                aria-label="System HUD"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    width: '100%',
                    maxWidth: 960,
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 10,
                    padding: '10px 18px',
                    borderRadius: 999,
                    background: 'rgba(6, 12, 26, 0.62)',
                    border: '1px solid rgba(56, 189, 248, 0.2)',
                    backdropFilter: 'blur(20px)',
                    boxShadow: '0 8px 32px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.06)',
                }}
            >
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 12 }}>
                    <span
                        style={{
                            width: 8,
                            height: 8,
                            borderRadius: '50%',
                            background: connected ? '#38bdf8' : '#64748b',
                            boxShadow: connected ? '0 0 12px #38bdf8' : 'none',
                        }}
                    />
                    <strong style={{ letterSpacing: '0.14em', color: '#f8fafc' }}>SPARK 2.0</strong>
                    <span style={{ color: '#38bdf8', opacity: 0.9 }}>• {provider}</span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 16, fontSize: 12, color: '#94a3b8', fontFamily: 'monospace' }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                        <Cpu size={13} color="#38bdf8" />
                        {connected ? percentage(host.cpu_percent) : '—'}
                    </span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                        <Database size={13} color="#38bdf8" />
                        {connected ? percentage(host.ram_percent) : '—'}
                    </span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                        <ShieldCheck size={13} color="#34d399" />
                        {typeof graphCount === 'number' ? `${graphCount.toLocaleString()} nodes` : brainError ? 'Local' : 'Protected'}
                    </span>
                </div>

                <span
                    style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 6,
                        fontSize: 12,
                        color: muted ? '#94a3b8' : '#34d399',
                    }}
                >
                    {muted ? <MicOff size={13} /> : <Mic size={13} />}
                    {muted ? 'Muted' : 'Listening'}
                </span>
            </header>

            {/* Center Volumetric Focal Stage */}
            <main
                aria-labelledby="sd-hero-title"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    textAlign: 'center',
                    gap: 18,
                    margin: '16px 0',
                }}
            >
                <div
                    style={{
                        position: 'relative',
                        padding: 20,
                        borderRadius: '50%',
                        background: 'radial-gradient(circle, rgba(56, 189, 248, 0.14) 0%, transparent 68%)',
                    }}
                >
                    <HolographicCore
                        connected={connected}
                        ready={ready}
                        graphCount={graphCount}
                        cpu={percentage(host.cpu_percent)}
                        memory={percentage(host.ram_percent)}
                        provider={diagnostics?.ai_provider}
                    />
                </div>

                <h1
                    id="sd-hero-title"
                    style={{
                        margin: 0,
                        fontSize: 'clamp(26px, 3.6vw, 40px)',
                        fontWeight: 500,
                        letterSpacing: '-0.02em',
                        color: '#f8fafc',
                        textShadow: '0 0 28px rgba(56, 189, 248, 0.25)',
                    }}
                >
                    How can I help you?
                </h1>

                <motion.button
                    onClick={onCockpit}
                    whileHover={reduced ? {} : { scale: 1.03 }}
                    whileTap={reduced ? {} : { scale: 0.98 }}
                    style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 10,
                        padding: '14px 30px',
                        borderRadius: 999,
                        border: '1px solid rgba(56, 189, 248, 0.55)',
                        background: 'linear-gradient(135deg, rgba(14, 165, 233, 0.9), rgba(37, 99, 235, 0.85))',
                        color: '#ffffff',
                        fontSize: 15,
                        fontWeight: 600,
                        cursor: 'pointer',
                        boxShadow: '0 0 32px rgba(14, 165, 233, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.28)',
                    }}
                >
                    <AudioLines size={18} />
                    Talk to SPARK
                </motion.button>

                {latest && (
                    <div
                        style={{
                            maxWidth: 560,
                            padding: '8px 16px',
                            borderRadius: 999,
                            background: 'rgba(15, 23, 42, 0.6)',
                            border: '1px solid rgba(148, 163, 184, 0.16)',
                            fontSize: 12,
                            color: '#cbd5e1',
                            whiteSpace: 'nowrap',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                        }}
                    >
                        <strong style={{ color: '#38bdf8', marginRight: 8 }}>
                            {senderName(latest.sender || latest.role)}:
                        </strong>
                        {String(latest.text || latest.content || '')}
                    </div>
                )}
                {showBridges && (
                    <div
                        aria-label="Bridges and kill switches"
                        style={{
                            width: '100%',
                            maxWidth: 780,
                            padding: '14px 16px',
                            borderRadius: 20,
                            background: 'rgba(6, 12, 26, 0.82)',
                            border: '1px solid rgba(56, 189, 248, 0.25)',
                            backdropFilter: 'blur(18px)',
                            display: 'grid',
                            gridTemplateColumns: 'repeat(auto-fit, minmax(165px, 1fr))',
                            gap: 8,
                            marginTop: 6,
                        }}
                    >
                        {Object.entries(bridges).map(([id, item]) => (
                            <button
                                key={id}
                                onClick={() => toggleBridge(id)}
                                style={{
                                    display: 'flex',
                                    alignItems: 'center',
                                    justifyContent: 'space-between',
                                    padding: '8px 12px',
                                    borderRadius: 12,
                                    border: item.enabled
                                        ? '1px solid rgba(52, 211, 153, 0.4)'
                                        : '1px solid rgba(248, 113, 113, 0.35)',
                                    background: item.enabled
                                        ? 'rgba(16, 185, 129, 0.12)'
                                        : 'rgba(239, 68, 68, 0.1)',
                                    color: '#f8fafc',
                                    fontSize: 12,
                                    cursor: 'pointer',
                                }}
                            >
                                <span>{item.label}</span>
                                <strong style={{ color: item.enabled ? '#34d399' : '#f87171', fontSize: 11 }}>
                                    {item.enabled ? 'ON' : 'KILLED'}
                                </strong>
                            </button>
                        ))}
                    </div>
                )}
            </main>

            {/* VisionOS-Style Floating Glass Dock */}
            <nav
                aria-label="Primary controls"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'flex',
                    flexWrap: 'wrap',
                    justifyContent: 'center',
                    gap: 8,
                    padding: '8px 12px',
                    borderRadius: 24,
                    background: 'rgba(8, 15, 32, 0.72)',
                    border: '1px solid rgba(56, 189, 248, 0.2)',
                    backdropFilter: 'blur(22px)',
                    boxShadow: '0 16px 48px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.08)',
                }}
            >
                {dockItems.map(({ label, icon: Icon, action, primary }) => (
                    <motion.button
                        key={label}
                        onClick={action}
                        whileHover={reduced ? {} : { y: -3 }}
                        whileTap={reduced ? {} : { scale: 0.96 }}
                        style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 8,
                            padding: '10px 18px',
                            borderRadius: 16,
                            border: primary
                                ? '1px solid rgba(56, 189, 248, 0.45)'
                                : '1px solid rgba(148, 163, 184, 0.14)',
                            background: primary
                                ? 'rgba(14, 165, 233, 0.2)'
                                : 'rgba(15, 23, 42, 0.55)',
                            color: primary ? '#38bdf8' : '#e2e8f0',
                            fontSize: 13,
                            fontWeight: 500,
                            cursor: 'pointer',
                        }}
                    >
                        <Icon size={16} />
                        {label}
                    </motion.button>
                ))}
            </nav>
        </div>
    );
}
