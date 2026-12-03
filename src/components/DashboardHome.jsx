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
    Workflow,
} from 'lucide-react';
import HolographicCore from './HolographicCore';
import { mountScrollCraft } from '../motion/scrollCraft.mjs';

const pctNum = (value) =>
    typeof value === 'number' && Number.isFinite(value) ? Math.min(100, Math.max(0, Math.round(value))) : 0;

const percentage = (value) =>
    typeof value === 'number' && Number.isFinite(value) ? `${value.toFixed(0)}%` : '—';

const senderName = (sender) =>
    ['user', 'User', 'You'].includes(sender)
        ? 'You'
        : ['SPARK', 'Spark', 'assistant'].includes(sender)
            ? 'SPARK'
            : sender || 'SPARK';

const hudPanel = {
    background: 'linear-gradient(160deg, rgba(6, 18, 38, 0.78), rgba(4, 10, 24, 0.88))',
    border: '1px solid rgba(56, 189, 248, 0.28)',
    borderRadius: 16,
    padding: '14px 16px',
    backdropFilter: 'blur(18px)',
    boxShadow: '0 10px 34px rgba(0, 0, 0, 0.45), inset 0 0 18px rgba(56, 189, 248, 0.06)',
};

const hudTitle = {
    fontSize: 10,
    letterSpacing: '0.18em',
    textTransform: 'uppercase',
    color: '#38bdf8',
    fontWeight: 700,
    marginBottom: 10,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
};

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
    const [now, setNow] = useState(() => new Date());
    const [bridges, setBridges] = useState({
        vaos: { label: 'VAOS', group: 'enterprise', enabled: true },
        vyndi_os: { label: 'VYNDI OS', group: 'enterprise', enabled: true },
        vedm: { label: 'VEDM', group: 'enterprise', enabled: true },
        whatsapp: { label: 'WhatsApp', group: 'comms', enabled: true },
        telegram: { label: 'Telegram', group: 'comms', enabled: true },
        gmail: { label: 'Gmail', group: 'google', enabled: true },
        gdrive: { label: 'Google Drive', group: 'google', enabled: true },
        graphiti: { label: 'Graphiti', group: 'knowledge', enabled: true },
        graphify: { label: 'Graphify', group: 'knowledge', enabled: true },
        holo_files: { label: 'Holo PC Files', group: 'spatial', enabled: true },
        brain_graph: { label: 'Brain Graph', group: 'spatial', enabled: true },
    });

    useEffect(() => {
        const t = setInterval(() => setNow(new Date()), 15000);
        return () => clearInterval(t);
    }, []);

    useEffect(() => {
        if (!motionRoot.current || !scrollRef?.current) return undefined;
        const craft = mountScrollCraft(motionRoot.current, scrollRef.current);
        return () => craft.destroy();
    }, [scrollRef]);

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
            // Keep optimistic toggle if backend is restarting
        }
    };

    const host = diagnostics?.host || {};
    const cpuPct = connected ? pctNum(host.cpu_percent) : 0;
    const ramPct = connected ? pctNum(host.ram_percent) : 0;
    const graphCount = brainGraph?.totalNodes ?? brainGraph?.nodes?.length;
    const provider = diagnostics?.ai_provider || (ready ? 'NEURAL READY' : 'STANDBY');
    const latest = messages?.length ? messages[messages.length - 1] : null;

    const leftBridgeIds = ['gmail', 'gdrive', 'whatsapp', 'telegram', 'graphiti', 'graphify'];
    const rightBridgeIds = ['vaos', 'vyndi_os', 'vedm', 'holo_files', 'brain_graph'];

    const dockItems = [
        { label: 'VOICE', icon: AudioLines, action: onCockpit, primary: true },
        { label: 'KNOWLEDGE', icon: BookOpen, action: () => navigate('Knowledge') },
        { label: 'MISSIONS', icon: Workflow, action: () => navigate('Missions') },
        { label: 'DEVICES', icon: Network, action: () => navigate('Connections') },
        { label: 'ALL TOOLS', icon: LayoutGrid, action: onTools },
    ];

    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const dateStr = now.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase();

    return (
        <div
            ref={motionRoot}
            className="sd-home"
            style={{
                position: 'relative',
                minHeight: 'calc(100vh - 56px)',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                padding: '16px 20px 20px',
                gap: 16,
                overflow: 'hidden',
                background:
                    'radial-gradient(ellipse 65% 55% at 50% 48%, rgba(14, 165, 233, 0.18), rgba(15, 23, 42, 0.92) 55%, #020617 100%)',
            }}
        >
            {/* Subtle HUD Grid */}
            <div
                aria-hidden="true"
                style={{
                    position: 'absolute',
                    inset: 0,
                    pointerEvents: 'none',
                    backgroundImage:
                        'linear-gradient(rgba(56, 189, 248, 0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.045) 1px, transparent 1px)',
                    backgroundSize: '42px 42px',
                    maskImage: 'radial-gradient(circle at 50% 50%, black 30%, transparent 80%)',
                }}
            />

            {/* TOP VISOR BAR */}
            <header
                aria-label="HUD Visor"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: '1fr auto 1fr',
                    alignItems: 'center',
                    gap: 12,
                    padding: '8px 18px',
                    borderRadius: 18,
                    background: 'rgba(4, 12, 28, 0.72)',
                    border: '1px solid rgba(56, 189, 248, 0.25)',
                    backdropFilter: 'blur(16px)',
                }}
            >
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 12 }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: muted ? '#94a3b8' : '#34d399' }}>
                        {muted ? <MicOff size={14} /> : <Mic size={14} />}
                        <strong>{muted ? 'VOICE STANDBY' : 'VOICE ACTIVE'}</strong>
                    </span>
                </div>

                <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: 10, letterSpacing: '0.28em', color: '#38bdf8', fontWeight: 700 }}>
                        SPARK 2.0 HUD
                    </div>
                    <div style={{ fontSize: 22, fontWeight: 600, color: '#f8fafc', fontFamily: 'monospace', lineHeight: 1.1 }}>
                        {timeStr}
                    </div>
                    <div style={{ fontSize: 10, letterSpacing: '0.14em', color: '#94a3b8' }}>{dateStr}</div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 10, fontSize: 12 }}>
                    <span
                        style={{
                            width: 8,
                            height: 8,
                            borderRadius: '50%',
                            background: connected ? '#38bdf8' : '#f87171',
                            boxShadow: connected ? '0 0 10px #38bdf8' : 'none',
                        }}
                    />
                    <span style={{ color: '#e2e8f0', fontFamily: 'monospace' }}>{provider}</span>
                </div>
            </header>

            {/* 3-COLUMN SYMMETRICAL JARVIS HUD STAGE */}
            <main
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: 'minmax(240px, 300px) minmax(280px, 1fr) minmax(240px, 300px)',
                    alignItems: 'center',
                    gap: 18,
                    flex: 1,
                }}
            >
                {/* LEFT HUD WING: TELEMETRY + PERSONAL COMMS & KNOWLEDGE */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                    <section style={hudPanel} aria-label="System Telemetry">
                        <div style={hudTitle}>
                            <span>SYSTEM STATUS</span>
                            <Activity size={13} />
                        </div>
                        {[
                            ['CPU', cpuPct, connected ? percentage(host.cpu_percent) : '—'],
                            ['MEMORY', ramPct, connected ? percentage(host.ram_percent) : '—'],
                        ].map(([label, val, text]) => (
                            <div key={label} style={{ marginBottom: 10 }}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: '#cbd5e1', marginBottom: 4 }}>
                                    <span>{label}</span>
                                    <span style={{ fontFamily: 'monospace', color: '#38bdf8' }}>{text}</span>
                                </div>
                                <div style={{ height: 5, borderRadius: 99, background: 'rgba(148,163,184,0.16)', overflow: 'hidden' }}>
                                    <div
                                        style={{
                                            width: `${val}%`,
                                            height: '100%',
                                            background: 'linear-gradient(90deg, #0284c7, #38bdf8)',
                                            boxShadow: '0 0 10px rgba(56,189,248,0.6)',
                                        }}
                                    />
                                </div>
                            </div>
                        ))}
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, color: '#94a3b8', marginTop: 4 }}>
                            <ShieldCheck size={13} color="#34d399" />
                            <span>
                                {typeof graphCount === 'number'
                                    ? `${graphCount.toLocaleString()} neural nodes`
                                    : brainError || 'Local-first privacy'}
                            </span>
                        </div>
                    </section>

                    <section style={hudPanel} aria-label="Personal Comms & Knowledge">
                        <div style={hudTitle}>
                            <span>COMMS &amp; KNOWLEDGE</span>
                            <Power size={12} />
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 7 }}>
                            {leftBridgeIds.map((id) => {
                                const item = bridges[id];
                                if (!item) return null;
                                return (
                                    <button
                                        key={id}
                                        onClick={() => toggleBridge(id)}
                                        style={{
                                            display: 'flex',
                                            alignItems: 'center',
                                            justifyContent: 'space-between',
                                            padding: '7px 9px',
                                            borderRadius: 10,
                                            border: item.enabled
                                                ? '1px solid rgba(56, 189, 248, 0.35)'
                                                : '1px solid rgba(248, 113, 113, 0.35)',
                                            background: item.enabled
                                                ? 'rgba(14, 165, 233, 0.12)'
                                                : 'rgba(239, 68, 68, 0.1)',
                                            color: '#f8fafc',
                                            fontSize: 11,
                                            cursor: 'pointer',
                                        }}
                                    >
                                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                            {item.label}
                                        </span>
                                        <span style={{ color: item.enabled ? '#34d399' : '#f87171', fontWeight: 700, fontSize: 10 }}>
                                            {item.enabled ? 'ON' : 'OFF'}
                                        </span>
                                    </button>
                                );
                            })}
                        </div>
                    </section>
                </div>

                {/* CENTER VOLUMETRIC RETICLE & PRIMARY CTA */}
                <section
                    aria-label="Neural Core"
                    style={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: 16,
                    }}
                >
                    <div
                        style={{
                            position: 'relative',
                            padding: 22,
                            borderRadius: '50%',
                            border: '1px dashed rgba(56, 189, 248, 0.35)',
                            boxShadow: '0 0 60px rgba(14, 165, 233, 0.22), inset 0 0 40px rgba(56, 189, 248, 0.1)',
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

                    <motion.button
                        onClick={onCockpit}
                        whileHover={reduced ? {} : { scale: 1.04 }}
                        whileTap={reduced ? {} : { scale: 0.97 }}
                        style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 10,
                            padding: '13px 28px',
                            borderRadius: 999,
                            border: '1px solid rgba(56, 189, 248, 0.65)',
                            background: 'linear-gradient(135deg, rgba(14, 165, 233, 0.92), rgba(29, 78, 216, 0.88))',
                            color: '#ffffff',
                            fontSize: 14,
                            fontWeight: 600,
                            letterSpacing: '0.06em',
                            cursor: 'pointer',
                            boxShadow: '0 0 32px rgba(14, 165, 233, 0.45)',
                        }}
                    >
                        <AudioLines size={18} />
                        TALK TO SPARK
                    </motion.button>

                    {latest && (
                        <div
                            style={{
                                maxWidth: 420,
                                padding: '7px 14px',
                                borderRadius: 999,
                                background: 'rgba(6, 18, 38, 0.72)',
                                border: '1px solid rgba(56, 189, 248, 0.2)',
                                fontSize: 12,
                                color: '#cbd5e1',
                                whiteSpace: 'nowrap',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                            }}
                        >
                            <strong style={{ color: '#38bdf8', marginRight: 6 }}>
                                {senderName(latest.sender || latest.role)}:
                            </strong>
                            {String(latest.text || latest.content || '')}
                        </div>
                    )}
                </section>

                {/* RIGHT HUD WING: EXPERIENCE DECK & ENTERPRISE BRIDGES */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                    <section style={hudPanel} aria-label="Enterprise & Spatial Bridges">
                        <div style={hudTitle}>
                            <span>EXPERIENCE DECK &amp; REPOS</span>
                            <Power size={12} />
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
                            {rightBridgeIds.map((id) => {
                                const item = bridges[id];
                                if (!item) return null;
                                return (
                                    <button
                                        key={id}
                                        onClick={() => toggleBridge(id)}
                                        style={{
                                            display: 'flex',
                                            alignItems: 'center',
                                            justifyContent: 'space-between',
                                            padding: '8px 11px',
                                            borderRadius: 10,
                                            border: item.enabled
                                                ? '1px solid rgba(52, 211, 153, 0.38)'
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
                                        <strong style={{ color: item.enabled ? '#34d399' : '#f87171', fontSize: 10 }}>
                                            {item.enabled ? 'CONNECTED' : 'KILLED'}
                                        </strong>
                                    </button>
                                );
                            })}
                        </div>
                    </section>
                </div>
            </main>

            {/* BOTTOM ANGLED VISOR DOCK */}
            <nav
                aria-label="Primary HUD Dock"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'flex',
                    flexWrap: 'wrap',
                    justifyContent: 'center',
                    gap: 10,
                    padding: '10px 16px',
                    borderRadius: 20,
                    background: 'rgba(4, 12, 28, 0.78)',
                    border: '1px solid rgba(56, 189, 248, 0.3)',
                    backdropFilter: 'blur(20px)',
                    boxShadow: '0 12px 40px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(56, 189, 248, 0.18)',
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
                            padding: '9px 16px',
                            borderRadius: 14,
                            border: primary
                                ? '1px solid rgba(56, 189, 248, 0.6)'
                                : '1px solid rgba(56, 189, 248, 0.2)',
                            background: primary ? 'rgba(14, 165, 233, 0.22)' : 'rgba(15, 23, 42, 0.6)',
                            color: primary ? '#38bdf8' : '#e2e8f0',
                            fontSize: 11,
                            fontWeight: 700,
                            letterSpacing: '0.1em',
                            cursor: 'pointer',
                        }}
                    >
                        <Icon size={15} />
                        {label}
                    </motion.button>
                ))}
            </nav>
        </div>
    );
}
