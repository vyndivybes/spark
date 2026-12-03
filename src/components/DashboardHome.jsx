import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
    Activity,
    AudioLines,
    Cpu,
    Mic,
    MicOff,
    Power,
    ShieldCheck,
    Sliders,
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
    background: 'linear-gradient(160deg, rgba(4, 16, 36, 0.84), rgba(2, 8, 20, 0.92))',
    border: '1px solid rgba(56, 189, 248, 0.34)',
    borderRadius: 14,
    padding: '12px 14px',
    backdropFilter: 'blur(20px)',
    boxShadow: '0 0 28px rgba(14, 165, 233, 0.12), inset 0 0 20px rgba(56, 189, 248, 0.06)',
};

const hudTitle = {
    fontSize: 10,
    letterSpacing: '0.2em',
    textTransform: 'uppercase',
    color: '#38bdf8',
    fontWeight: 700,
    marginBottom: 8,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
};

const INITIAL_BRIDGES = {
    vaos: { label: 'VAOS', enabled: true },
    vyndi_os: { label: 'VYNDI OS', enabled: true },
    vedm: { label: 'VEDM', enabled: true },
    whatsapp: { label: 'WhatsApp', enabled: true },
    telegram: { label: 'Telegram', enabled: true },
    signal: { label: 'Signal', enabled: true },
    gmail: { label: 'Gmail', enabled: true },
    gdrive: { label: 'G Drive', enabled: true },
    graphiti: { label: 'Graphiti', enabled: true },
    graphify: { label: 'Graphify', enabled: true },
    obsidian: { label: 'Obsidian', enabled: true },
    langgraph: { label: 'LangGraph', enabled: true },
    llm_wiki: { label: 'LLM-Wiki', enabled: true },
    holo_files: { label: 'Holo PC Files', enabled: true },
    brain_graph: { label: 'Brain Graph', enabled: true },
    pc_optimization: { label: 'PC Optimization', enabled: true },
    autonomy: { label: 'Autonomy', enabled: true },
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
    onCockpit,
    onTools,
}) {
    const reduced = useReducedMotion();
    const motionRoot = useRef(null);
    const [now, setNow] = useState(() => new Date());
    const [bridges, setBridges] = useState(INITIAL_BRIDGES);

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
                if (data?.ok && data.bridges) {
                    setBridges((prev) => ({ ...prev, ...data.bridges }));
                }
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
            if (data?.ok && data.bridges) {
                setBridges((prev) => ({ ...prev, ...data.bridges }));
            }
        } catch {
            // Keep optimistic toggle while backend reconnects
        }
    };

    const host = diagnostics?.host || {};
    const cpuPct = connected ? pctNum(host.cpu_percent) : 0;
    const ramPct = connected ? pctNum(host.ram_percent) : 0;
    const graphCount = brainGraph?.totalNodes ?? brainGraph?.nodes?.length;
    const provider = diagnostics?.ai_provider || (ready ? 'NEURAL READY' : 'STANDBY');
    const latest = messages?.length ? messages[messages.length - 1] : null;

    const commsIds = ['whatsapp', 'telegram', 'signal', 'gmail', 'gdrive'];
    const knowledgeIds = ['graphify', 'graphiti', 'obsidian', 'langgraph', 'llm_wiki'];
    const enterpriseIds = ['vaos', 'vyndi_os', 'vedm', 'holo_files', 'brain_graph'];
    const systemIds = ['pc_optimization', 'autonomy'];

    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const dateStr = now.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase();

    const renderSwitchGrid = (ids, cols = 2) => (
        <div style={{ display: 'grid', gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`, gap: 6 }}>
            {ids.map((id) => {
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
                            padding: '6px 9px',
                            borderRadius: 9,
                            border: item.enabled
                                ? '1px solid rgba(56, 189, 248, 0.38)'
                                : '1px solid rgba(248, 113, 113, 0.38)',
                            background: item.enabled
                                ? 'rgba(14, 165, 233, 0.13)'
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
    );

    return (
        <div
            ref={motionRoot}
            className="sd-home"
            style={{
                position: 'relative',
                minHeight: 'calc(100vh - 58px)',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                padding: '12px 18px 18px',
                gap: 14,
                overflow: 'hidden',
                background:
                    'radial-gradient(ellipse 68% 58% at 50% 48%, rgba(14, 165, 233, 0.2), rgba(7, 15, 32, 0.94) 55%, #020617 100%)',
            }}
        >
            {/* Holographic HUD Grid */}
            <div
                aria-hidden="true"
                style={{
                    position: 'absolute',
                    inset: 0,
                    pointerEvents: 'none',
                    backgroundImage:
                        'linear-gradient(rgba(56, 189, 248, 0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.05) 1px, transparent 1px)',
                    backgroundSize: '40px 40px',
                    maskImage: 'radial-gradient(circle at 50% 50%, black 35%, transparent 82%)',
                }}
            />

            {/* TOP JARVIS VISOR HEADER */}
            <header
                aria-label="JARVIS Visor"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: '1fr auto 1fr',
                    alignItems: 'center',
                    padding: '8px 16px',
                    borderRadius: 16,
                    background: 'rgba(3, 10, 24, 0.78)',
                    border: '1px solid rgba(56, 189, 248, 0.3)',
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
                    <div style={{ fontSize: 10, letterSpacing: '0.3em', color: '#38bdf8', fontWeight: 700 }}>
                        SPARK 2.0
                    </div>
                    <div style={{ fontSize: 22, fontWeight: 700, color: '#f8fafc', fontFamily: 'monospace', lineHeight: 1.05 }}>
                        {timeStr}
                    </div>
                    <div style={{ fontSize: 10, letterSpacing: '0.16em', color: '#94a3b8' }}>{dateStr}</div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 10, fontSize: 12 }}>
                    <span
                        style={{
                            width: 8,
                            height: 8,
                            borderRadius: '50%',
                            background: connected ? '#38bdf8' : '#f87171',
                            boxShadow: connected ? '0 0 12px #38bdf8' : 'none',
                        }}
                    />
                    <span style={{ color: '#e2e8f0', fontFamily: 'monospace', textTransform: 'uppercase' }}>{provider}</span>
                </div>
            </header>

            {/* 3-COLUMN SYMMETRICAL JARVIS HUD (NO DUPLICATE NAVIGATION BUTTONS) */}
            <main
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: 'minmax(250px, 310px) minmax(280px, 1fr) minmax(250px, 310px)',
                    alignItems: 'center',
                    gap: 16,
                    flex: 1,
                }}
            >
                {/* LEFT WING: TELEMETRY + COMMS + KNOWLEDGE */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                    <section style={hudPanel} aria-label="System Telemetry">
                        <div style={hudTitle}>
                            <span>SYSTEM STATUS</span>
                            <Activity size={13} />
                        </div>
                        {[
                            ['CPU', cpuPct, connected ? percentage(host.cpu_percent) : '—'],
                            ['MEMORY', ramPct, connected ? percentage(host.ram_percent) : '—'],
                        ].map(([label, val, text]) => (
                            <div key={label} style={{ marginBottom: 8 }}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: '#cbd5e1', marginBottom: 3 }}>
                                    <span>{label}</span>
                                    <span style={{ fontFamily: 'monospace', color: '#38bdf8' }}>{text}</span>
                                </div>
                                <div style={{ height: 5, borderRadius: 99, background: 'rgba(148,163,184,0.16)', overflow: 'hidden' }}>
                                    <div
                                        style={{
                                            width: `${val}%`,
                                            height: '100%',
                                            background: 'linear-gradient(90deg, #0284c7, #38bdf8)',
                                            boxShadow: '0 0 10px rgba(56,189,248,0.65)',
                                        }}
                                    />
                                </div>
                            </div>
                        ))}
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, color: '#94a3b8' }}>
                            <ShieldCheck size={13} color="#34d399" />
                            <span>
                                {typeof graphCount === 'number'
                                    ? `${graphCount.toLocaleString()} neural nodes`
                                    : brainError || 'Local-first privacy'}
                            </span>
                        </div>
                    </section>

                    <section style={hudPanel} aria-label="Communications">
                        <div style={hudTitle}>
                            <span>COMMUNICATIONS</span>
                            <Power size={12} />
                        </div>
                        {renderSwitchGrid(commsIds, 2)}
                    </section>

                    <section style={hudPanel} aria-label="Knowledge & Memory">
                        <div style={hudTitle}>
                            <span>KNOWLEDGE &amp; GRAPHS</span>
                            <Cpu size={12} />
                        </div>
                        {renderSwitchGrid(knowledgeIds, 2)}
                    </section>
                </div>

                {/* CENTER VOLUMETRIC JARVIS RETICLE */}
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
                            padding: 24,
                            borderRadius: '50%',
                            border: '2px solid rgba(56, 189, 248, 0.35)',
                            boxShadow:
                                '0 0 70px rgba(14, 165, 233, 0.28), inset 0 0 45px rgba(56, 189, 248, 0.14)',
                        }}
                    >
                        <div
                            style={{
                                padding: 10,
                                borderRadius: '50%',
                                border: '1px dashed rgba(56, 189, 248, 0.45)',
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
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                        <motion.button
                            onClick={onCockpit}
                            whileHover={reduced ? {} : { scale: 1.04 }}
                            whileTap={reduced ? {} : { scale: 0.97 }}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 10,
                                padding: '12px 26px',
                                borderRadius: 999,
                                border: '1px solid rgba(56, 189, 248, 0.7)',
                                background: 'linear-gradient(135deg, rgba(14, 165, 233, 0.92), rgba(29, 78, 216, 0.9))',
                                color: '#ffffff',
                                fontSize: 13,
                                fontWeight: 700,
                                letterSpacing: '0.08em',
                                cursor: 'pointer',
                                boxShadow: '0 0 32px rgba(14, 165, 233, 0.5)',
                            }}
                        >
                            <AudioLines size={17} />
                            OPEN WORKBENCH
                        </motion.button>
                        <motion.button
                            onClick={onTools}
                            whileHover={reduced ? {} : { scale: 1.04 }}
                            whileTap={reduced ? {} : { scale: 0.97 }}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 7,
                                padding: '12px 18px',
                                borderRadius: 999,
                                border: '1px solid rgba(56, 189, 248, 0.35)',
                                background: 'rgba(6, 18, 38, 0.75)',
                                color: '#e2e8f0',
                                fontSize: 12,
                                fontWeight: 600,
                                cursor: 'pointer',
                            }}
                        >
                            <Sliders size={15} />
                            ALL TOOLS
                        </motion.button>
                    </div>

                    {latest && (
                        <div
                            style={{
                                maxWidth: 420,
                                padding: '7px 14px',
                                borderRadius: 999,
                                background: 'rgba(6, 18, 38, 0.75)',
                                border: '1px solid rgba(56, 189, 248, 0.24)',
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

                {/* RIGHT WING: ENTERPRISE REPOS + SPATIAL + PC OPTIMIZATION & AUTONOMY */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                    <section style={hudPanel} aria-label="Enterprise & Spatial Bridges">
                        <div style={hudTitle}>
                            <span>REPOS &amp; SPATIAL DECK</span>
                            <Power size={12} />
                        </div>
                        {renderSwitchGrid(enterpriseIds, 1)}
                    </section>

                    <section style={hudPanel} aria-label="PC Optimization & Autonomy">
                        <div style={hudTitle}>
                            <span>PC OPTIMIZATION &amp; AUTONOMY</span>
                            <ShieldCheck size={12} />
                        </div>
                        {renderSwitchGrid(systemIds, 1)}
                    </section>
                </div>
            </main>
        </div>
    );
}
