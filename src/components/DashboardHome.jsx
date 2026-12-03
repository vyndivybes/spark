import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
    Activity,
    AudioLines,
    Cpu,
    HelpCircle,
    Mic,
    MicOff,
    Power,
    ShieldCheck,
    Sliders,
    Volume2,
} from 'lucide-react';
import { mountScrollCraft } from '../motion/scrollCraft.mjs';

const pctNum = (value) =>
    typeof value === 'number' && Number.isFinite(value) ? Math.min(100, Math.max(0, Math.round(value))) : 0;

const senderName = (sender) =>
    ['user', 'User', 'You'].includes(sender)
        ? 'You'
        : ['SPARK', 'Spark', 'assistant'].includes(sender)
            ? 'SPARK'
            : sender || 'SPARK';

const hudPanel = {
    position: 'relative',
    background: 'linear-gradient(155deg, rgba(4, 22, 48, 0.72), rgba(2, 9, 24, 0.86))',
    border: '1px solid rgba(56, 189, 248, 0.48)',
    clipPath: 'polygon(10px 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%, 0 10px)',
    padding: '10px 12px',
    backdropFilter: 'blur(20px)',
    boxShadow: '0 0 30px rgba(14, 165, 233, 0.18), inset 0 0 22px rgba(56, 189, 248, 0.09)',
};

const hudTitle = {
    fontSize: 9.5,
    letterSpacing: '0.24em',
    textTransform: 'uppercase',
    color: '#38bdf8',
    fontWeight: 700,
    marginBottom: 8,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderBottom: '1px solid rgba(56, 189, 248, 0.25)',
    paddingBottom: 4,
};

const SKILLS_CATALOG = [
    {
        id: 'rea_audit',
        name: 'REA Audit',
        voice: '"Scan REA reports" or open Tools → REA Audit',
        guide: 'Scans local repository analysis JSON reports and screens third-party licenses safely without running untrusted code.',
    },
    {
        id: 'cli_ollama',
        name: 'CLI-Anything',
        voice: '"Check Ollama status" or "List local models"',
        guide: 'Runs verified local Ollama CLI commands with deterministic SQLite receipts and zero shell injection.',
    },
    {
        id: 'hermes_agent',
        name: 'Hermes Agent',
        voice: '"Run Hermes health check" or "Hermes execution status"',
        guide: 'Delegates local autonomous tasks to Hermes over MCP/ACP with bounded execution and status tracking.',
    },
    {
        id: 'presenter',
        name: 'Presenter',
        voice: '"Start presenter", "Scroll smoothly", "Pause presenter"',
        guide: 'Hands-free voice scrolling and navigation for webpages and documents.',
    },
    {
        id: 'chrome_permit',
        name: 'Personal Chrome',
        voice: '"Count my personal Chrome tabs" or "List isolated Chrome tabs"',
        guide: 'Accesses your personal Chrome only with a single-use owner permit; isolated Chrome works anytime.',
    },
    {
        id: 'security_audit',
        name: 'Security & Review',
        voice: '"Report cognitive intelligence" or open Missions',
        guide: 'Runs sandboxed security audits, governed code review, and verified learning reports.',
    },
];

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

function RadialGauge({ label, value }) {
    const r = 24;
    const c = 2 * Math.PI * r;
    const offset = c - (value / 100) * c;
    return (
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 2 }}>
            <svg width="62" height="62" viewBox="0 0 62 62">
                <circle cx="31" cy="31" r={r} fill="none" stroke="rgba(56,189,248,0.16)" strokeWidth="5" />
                <circle
                    cx="31"
                    cy="31"
                    r={r}
                    fill="none"
                    stroke="#38bdf8"
                    strokeWidth="5"
                    strokeLinecap="round"
                    strokeDasharray={c}
                    strokeDashoffset={offset}
                    transform="rotate(-90 31 31)"
                    style={{ filter: 'drop-shadow(0 0 6px #38bdf8)' }}
                />
                <text x="31" y="35" textAnchor="middle" fill="#f8fafc" fontSize="12" fontWeight="700" fontFamily="monospace">
                    {value}%
                </text>
            </svg>
            <span style={{ fontSize: 9, letterSpacing: '0.16em', color: '#94a3b8' }}>{label}</span>
        </div>
    );
}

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
    const [activeSkills, setActiveSkills] = useState(() =>
        Object.fromEntries(SKILLS_CATALOG.map((s) => [s.id, true]))
    );
    const [selectedSkill, setSelectedSkill] = useState(null);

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

    const toggleSkill = (skill) => {
        setActiveSkills((prev) => ({ ...prev, [skill.id]: !prev[skill.id] }));
        setSelectedSkill(skill);
    };

    const speakGuide = (skill) => {
        try {
            if (typeof window !== 'undefined' && window.speechSynthesis) {
                window.speechSynthesis.cancel();
                const utter = new SpeechSynthesisUtterance(
                    `${skill.name}. ${skill.guide} Say ${skill.voice}`
                );
                window.speechSynthesis.speak(utter);
            }
        } catch {
            // Ignore if speechSynthesis unavailable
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
    const enterpriseIds = ['vaos', 'vyndi_os', 'vedm', 'holo_files', 'brain_graph', 'pc_optimization', 'autonomy'];

    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const dateStr = now.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' }).toUpperCase();

    const renderSwitchGrid = (ids, cols = 2) => (
        <div style={{ display: 'grid', gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`, gap: 5 }}>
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
                            padding: '5px 8px',
                            borderRadius: 5,
                            border: item.enabled
                                ? '1px solid rgba(56, 189, 248, 0.45)'
                                : '1px solid rgba(248, 113, 113, 0.42)',
                            background: item.enabled
                                ? 'rgba(14, 165, 233, 0.14)'
                                : 'rgba(239, 68, 68, 0.12)',
                            color: '#f8fafc',
                            fontSize: 10.5,
                            cursor: 'pointer',
                        }}
                    >
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {item.label}
                        </span>
                        <span style={{ color: item.enabled ? '#34d399' : '#f87171', fontWeight: 700, fontSize: 9 }}>
                            {item.enabled ? 'ON' : 'OFF'}
                        </span>
                    </button>
                );
            })}
        </div>
    );

    const waveBars = [14, 28, 42, 22, 54, 34, 62, 46, 30, 58, 40, 24, 50, 32, 18, 36, 20];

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
                padding: '10px 18px 14px',
                gap: 10,
                overflow: 'hidden',
                background:
                    'radial-gradient(circle at 50% 46%, rgba(14, 165, 233, 0.3), rgba(5, 18, 42, 0.94) 48%, #01040c 100%)',
            }}
        >
            {/* Holographic Perspective Grid */}
            <div
                aria-hidden="true"
                style={{
                    position: 'absolute',
                    inset: 0,
                    pointerEvents: 'none',
                    backgroundImage:
                        'linear-gradient(rgba(56, 189, 248, 0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.06) 1px, transparent 1px)',
                    backgroundSize: '34px 34px',
                    maskImage: 'radial-gradient(circle at 50% 50%, black 34%, transparent 84%)',
                }}
            />

            {/* TOP BEVELED JARVIS VISOR */}
            <header
                aria-label="JARVIS Visor"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: '1fr auto 1fr',
                    alignItems: 'center',
                    padding: '6px 20px',
                    clipPath: 'polygon(18px 0, calc(100% - 18px) 0, 100% 100%, 0 100%)',
                    background: 'rgba(2, 14, 34, 0.88)',
                    borderBottom: '1px solid rgba(56, 189, 248, 0.55)',
                    boxShadow: '0 4px 24px rgba(14, 165, 233, 0.22)',
                }}
            >
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11 }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: muted ? '#94a3b8' : '#34d399' }}>
                        {muted ? <MicOff size={14} /> : <Mic size={14} />}
                        <strong>{muted ? 'VOICE STANDBY' : 'VOICE ACTIVE'}</strong>
                    </span>
                </div>

                <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: 10, letterSpacing: '0.38em', color: '#38bdf8', fontWeight: 700 }}>
                        SPARK 2.0
                    </div>
                    <div style={{ fontSize: 22, fontWeight: 700, color: '#f8fafc', fontFamily: 'monospace', lineHeight: 1.05, textShadow: '0 0 14px rgba(56,189,248,0.65)' }}>
                        {timeStr}
                    </div>
                    <div style={{ fontSize: 9, letterSpacing: '0.2em', color: '#7dd3fc' }}>{dateStr}</div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 8, fontSize: 11 }}>
                    <span
                        style={{
                            width: 8,
                            height: 8,
                            borderRadius: '50%',
                            background: connected ? '#38bdf8' : '#f87171',
                            boxShadow: connected ? '0 0 14px #38bdf8' : 'none',
                        }}
                    />
                    <span style={{ color: '#e0f2fe', fontFamily: 'monospace', textTransform: 'uppercase' }}>{provider}</span>
                </div>
            </header>

            {/* 3-COLUMN LUMINOUS ARC-REACTOR HUD */}
            <main
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: 'minmax(240px, 300px) minmax(300px, 1fr) minmax(240px, 300px)',
                    alignItems: 'center',
                    gap: 14,
                    flex: 1,
                }}
            >
                {/* LEFT HUD WING */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    <section style={hudPanel} aria-label="System Telemetry">
                        <div style={hudTitle}>
                            <span>SYSTEM DIAGNOSTICS</span>
                            <Activity size={12} />
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-around', alignItems: 'center', padding: '2px 0 6px' }}>
                            <RadialGauge label="CPU" value={cpuPct} />
                            <RadialGauge label="RAM" value={ramPct} />
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6, fontSize: 10, color: '#7dd3fc' }}>
                            <ShieldCheck size={12} color="#34d399" />
                            <span>
                                {typeof graphCount === 'number'
                                    ? `${graphCount.toLocaleString()} neural nodes online`
                                    : brainError || 'Local-first privacy active'}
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

                    <section style={hudPanel} aria-label="Knowledge & Graphs">
                        <div style={hudTitle}>
                            <span>KNOWLEDGE &amp; GRAPHS</span>
                            <Cpu size={12} />
                        </div>
                        {renderSwitchGrid(knowledgeIds, 2)}
                    </section>
                </div>

                {/* CENTER LUMINOUS ARC-REACTOR CORE */}
                <section
                    aria-label="SPARK AI Core"
                    style={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: 12,
                    }}
                >
                    <div style={{ position: 'relative', width: 250, height: 250, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                        <motion.svg
                            width="250"
                            height="250"
                            viewBox="0 0 250 250"
                            style={{ position: 'absolute', inset: 0 }}
                            animate={reduced ? {} : { rotate: 360 }}
                            transition={{ duration: 28, repeat: Infinity, ease: 'linear' }}
                        >
                            <circle cx="125" cy="125" r="118" fill="none" stroke="rgba(56,189,248,0.4)" strokeWidth="1.5" strokeDasharray="10 8" />
                            <circle cx="125" cy="125" r="102" fill="none" stroke="rgba(14,165,233,0.75)" strokeWidth="3" strokeDasharray="48 16 14 16" style={{ filter: 'drop-shadow(0 0 10px #38bdf8)' }} />
                        </motion.svg>
                        <motion.svg
                            width="250"
                            height="250"
                            viewBox="0 0 250 250"
                            style={{ position: 'absolute', inset: 0 }}
                            animate={reduced ? {} : { rotate: -360 }}
                            transition={{ duration: 18, repeat: Infinity, ease: 'linear' }}
                        >
                            <circle cx="125" cy="125" r="84" fill="none" stroke="rgba(125,211,252,0.7)" strokeWidth="2" strokeDasharray="24 12" />
                            <circle cx="125" cy="125" r="68" fill="rgba(14,165,233,0.12)" stroke="rgba(56,189,248,0.85)" strokeWidth="2.5" style={{ filter: 'drop-shadow(0 0 16px #38bdf8)' }} />
                        </motion.svg>
                        <div style={{ position: 'relative', textAlign: 'center', zIndex: 2 }}>
                            <div style={{ fontSize: 20, fontWeight: 800, letterSpacing: '0.24em', color: '#f8fafc', textShadow: '0 0 18px #38bdf8' }}>
                                SPARK
                            </div>
                            <div style={{ fontSize: 10, letterSpacing: '0.26em', color: '#7dd3fc', marginTop: 2 }}>
                                {connected ? 'AI CORE ONLINE' : 'CORE STANDBY'}
                            </div>
                        </div>
                    </div>

                    {/* Live Voice Waveform Strip */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: 3, height: 28 }}>
                        {waveBars.map((h, i) => (
                            <motion.span
                                key={i}
                                animate={reduced ? {} : { height: [h * 0.35, h * 0.55, h * 0.25, h * 0.45] }}
                                transition={{ duration: 1.4 + (i % 4) * 0.25, repeat: Infinity, ease: 'easeInOut' }}
                                style={{
                                    width: 3,
                                    height: h * 0.4,
                                    borderRadius: 99,
                                    background: 'linear-gradient(180deg, #7dd3fc, #0284c7)',
                                    boxShadow: '0 0 8px rgba(56,189,248,0.8)',
                                }}
                            />
                        ))}
                    </div>

                    {selectedSkill && (
                        <div
                            style={{
                                ...hudPanel,
                                maxWidth: 420,
                                width: '100%',
                                padding: '9px 12px',
                                borderColor: 'rgba(52, 211, 153, 0.55)',
                            }}
                        >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                                <strong style={{ fontSize: 11, color: '#38bdf8' }}>
                                    {selectedSkill.name} — {activeSkills[selectedSkill.id] ? 'ACTIVE' : 'PAUSED'}
                                </strong>
                                <div style={{ display: 'flex', gap: 6 }}>
                                    <button
                                        onClick={() => speakGuide(selectedSkill)}
                                        style={{
                                            display: 'inline-flex',
                                            alignItems: 'center',
                                            gap: 4,
                                            padding: '2px 8px',
                                            borderRadius: 5,
                                            border: '1px solid rgba(56, 189, 248, 0.5)',
                                            background: 'rgba(14, 165, 233, 0.2)',
                                            color: '#e0f2fe',
                                            fontSize: 10,
                                            cursor: 'pointer',
                                        }}
                                    >
                                        <Volume2 size={11} />
                                        Speak Guide
                                    </button>
                                    <button
                                        onClick={() => setSelectedSkill(null)}
                                        style={{
                                            padding: '2px 6px',
                                            borderRadius: 5,
                                            border: '1px solid rgba(148, 163, 184, 0.3)',
                                            background: 'transparent',
                                            color: '#94a3b8',
                                            fontSize: 10,
                                            cursor: 'pointer',
                                        }}
                                    >
                                        ✕
                                    </button>
                                </div>
                            </div>
                            <p style={{ margin: '0 0 3px', fontSize: 10.5, color: '#cbd5e1' }}>{selectedSkill.guide}</p>
                            <div style={{ fontSize: 10.5, color: '#34d399' }}>
                                <strong>Say:</strong> {selectedSkill.voice}
                            </div>
                        </div>
                    )}

                    {latest && !selectedSkill && (
                        <div
                            style={{
                                maxWidth: 400,
                                padding: '5px 14px',
                                borderRadius: 999,
                                background: 'rgba(4, 18, 40, 0.8)',
                                border: '1px solid rgba(56, 189, 248, 0.3)',
                                fontSize: 11,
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

                {/* RIGHT HUD WING */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    <section style={hudPanel} aria-label="Skills & Voice Guide">
                        <div style={hudTitle}>
                            <span>SKILLS (TAP FOR VOICE GUIDE)</span>
                            <HelpCircle size={12} />
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 5 }}>
                            {SKILLS_CATALOG.map((skill) => {
                                const on = activeSkills[skill.id];
                                return (
                                    <button
                                        key={skill.id}
                                        onClick={() => toggleSkill(skill)}
                                        style={{
                                            display: 'flex',
                                            alignItems: 'center',
                                            justifyContent: 'space-between',
                                            padding: '5px 8px',
                                            borderRadius: 5,
                                            border: on
                                                ? '1px solid rgba(52, 211, 153, 0.48)'
                                                : '1px solid rgba(148, 163, 184, 0.25)',
                                            background: on
                                                ? 'rgba(16, 185, 129, 0.14)'
                                                : 'rgba(15, 23, 42, 0.55)',
                                            color: '#f8fafc',
                                            fontSize: 10.5,
                                            cursor: 'pointer',
                                        }}
                                    >
                                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                            {skill.name}
                                        </span>
                                        <span style={{ color: on ? '#34d399' : '#94a3b8', fontWeight: 700, fontSize: 9 }}>
                                            {on ? 'ON' : 'OFF'}
                                        </span>
                                    </button>
                                );
                            })}
                        </div>
                    </section>

                    <section style={hudPanel} aria-label="Repos, Spatial & Autonomy">
                        <div style={hudTitle}>
                            <span>REPOS, SPATIAL &amp; AUTONOMY</span>
                            <Power size={12} />
                        </div>
                        {renderSwitchGrid(enterpriseIds, 2)}
                    </section>
                </div>
            </main>

            {/* SINGLE-ROW BOTTOM BEVELED ACTION VISOR */}
            <footer
                aria-label="Primary Action Visor"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'flex',
                    justifyContent: 'center',
                    alignItems: 'center',
                    gap: 10,
                    padding: '8px 18px',
                    clipPath: 'polygon(18px 0, calc(100% - 18px) 0, 100% 100%, 0 100%)',
                    background: 'rgba(2, 14, 34, 0.88)',
                    borderTop: '1px solid rgba(56, 189, 248, 0.5)',
                }}
            >
                <motion.button
                    onClick={onCockpit}
                    whileHover={reduced ? {} : { scale: 1.04 }}
                    whileTap={reduced ? {} : { scale: 0.97 }}
                    style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 8,
                        padding: '9px 20px',
                        borderRadius: 999,
                        border: '1px solid rgba(56, 189, 248, 0.85)',
                        background: 'linear-gradient(135deg, rgba(14, 165, 233, 0.94), rgba(29, 78, 216, 0.9))',
                        color: '#ffffff',
                        fontSize: 11,
                        fontWeight: 700,
                        letterSpacing: '0.12em',
                        cursor: 'pointer',
                        boxShadow: '0 0 24px rgba(14, 165, 233, 0.55)',
                    }}
                >
                    <AudioLines size={15} />
                    WORKBENCH
                </motion.button>
                <motion.button
                    onClick={() => window.sparkElectron?.invoke('spark:open-experience', 'holo').catch(() => {})}
                    whileHover={reduced ? {} : { scale: 1.04 }}
                    style={{
                        padding: '9px 14px',
                        borderRadius: 999,
                        border: '1px solid rgba(52, 211, 153, 0.55)',
                        background: 'rgba(16, 185, 129, 0.16)',
                        color: '#6ee7b7',
                        fontSize: 11,
                        fontWeight: 700,
                        letterSpacing: '0.08em',
                        cursor: 'pointer',
                    }}
                >
                    HOLO 3D + HANDS
                </motion.button>
                <motion.button
                    onClick={() => window.sparkElectron?.invoke('spark:open-experience', 'brain-map').catch(() => {})}
                    whileHover={reduced ? {} : { scale: 1.04 }}
                    style={{
                        padding: '9px 14px',
                        borderRadius: 999,
                        border: '1px solid rgba(56, 189, 248, 0.48)',
                        background: 'rgba(14, 165, 233, 0.16)',
                        color: '#7dd3fc',
                        fontSize: 11,
                        fontWeight: 700,
                        letterSpacing: '0.08em',
                        cursor: 'pointer',
                    }}
                >
                    3D BRAIN GRAPH
                </motion.button>
                <motion.button
                    onClick={() => {
                        if (document.fullscreenElement) {
                            document.exitFullscreen?.().catch(() => {});
                        } else {
                            document.documentElement.requestFullscreen?.().catch(() => {});
                        }
                    }}
                    whileHover={reduced ? {} : { scale: 1.04 }}
                    style={{
                        padding: '9px 14px',
                        borderRadius: 999,
                        border: '1px solid rgba(148, 163, 184, 0.4)',
                        background: 'rgba(4, 18, 40, 0.85)',
                        color: '#e2e8f0',
                        fontSize: 11,
                        fontWeight: 600,
                        cursor: 'pointer',
                    }}
                >
                    AR HUD
                </motion.button>
                <motion.button
                    onClick={onTools}
                    whileHover={reduced ? {} : { scale: 1.04 }}
                    style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 6,
                        padding: '9px 14px',
                        borderRadius: 999,
                        border: '1px solid rgba(56, 189, 248, 0.4)',
                        background: 'rgba(4, 18, 40, 0.85)',
                        color: '#e2e8f0',
                        fontSize: 11,
                        fontWeight: 600,
                        cursor: 'pointer',
                    }}
                >
                    <Sliders size={13} />
                    ALL TOOLS
                </motion.button>
            </footer>
        </div>
    );
}
