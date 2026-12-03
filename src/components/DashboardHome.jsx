import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
    Activity,
    AudioLines,
    BookOpen,
    Cpu,
    HelpCircle,
    Mic,
    MicOff,
    Power,
    ShieldCheck,
    Sliders,
    Volume2,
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
    position: 'relative',
    background: 'linear-gradient(155deg, rgba(4, 20, 44, 0.78), rgba(2, 9, 22, 0.88))',
    border: '1px solid rgba(56, 189, 248, 0.42)',
    clipPath: 'polygon(12px 0, 100% 0, 100% calc(100% - 12px), calc(100% - 12px) 100%, 0 100%, 0 12px)',
    padding: '12px 14px',
    backdropFilter: 'blur(18px)',
    boxShadow: '0 0 26px rgba(14, 165, 233, 0.16), inset 0 0 18px rgba(56, 189, 248, 0.08)',
};

const hudTitle = {
    fontSize: 10,
    letterSpacing: '0.22em',
    textTransform: 'uppercase',
    color: '#38bdf8',
    fontWeight: 700,
    marginBottom: 8,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderBottom: '1px solid rgba(56, 189, 248, 0.2)',
    paddingBottom: 5,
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
        name: 'CLI-Anything Ollama',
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
        name: 'Browser Presenter',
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
        name: 'Security & Code Review',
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
                            borderRadius: 6,
                            border: item.enabled
                                ? '1px solid rgba(56, 189, 248, 0.4)'
                                : '1px solid rgba(248, 113, 113, 0.4)',
                            background: item.enabled
                                ? 'rgba(14, 165, 233, 0.14)'
                                : 'rgba(239, 68, 68, 0.12)',
                            color: '#f8fafc',
                            fontSize: 11,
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
                padding: '10px 18px 16px',
                gap: 12,
                overflow: 'hidden',
                background:
                    'radial-gradient(ellipse 64% 56% at 50% 48%, rgba(14, 165, 233, 0.24), rgba(5, 16, 36, 0.94) 55%, #010510 100%)',
                borderTop: '2px solid rgba(56, 189, 248, 0.35)',
                borderBottom: '2px solid rgba(56, 189, 248, 0.35)',
            }}
        >
            {/* Holographic Visor Grid */}
            <div
                aria-hidden="true"
                style={{
                    position: 'absolute',
                    inset: 0,
                    pointerEvents: 'none',
                    backgroundImage:
                        'linear-gradient(rgba(56, 189, 248, 0.055) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.055) 1px, transparent 1px)',
                    backgroundSize: '36px 36px',
                    maskImage: 'radial-gradient(circle at 50% 50%, black 32%, transparent 82%)',
                }}
            />

            {/* TOP BEVELED JARVIS VISOR BAR */}
            <header
                aria-label="JARVIS Visor"
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: '1fr auto 1fr',
                    alignItems: 'center',
                    padding: '6px 18px',
                    clipPath: 'polygon(16px 0, calc(100% - 16px) 0, 100% 100%, 0 100%)',
                    background: 'rgba(3, 14, 34, 0.85)',
                    borderBottom: '1px solid rgba(56, 189, 248, 0.45)',
                    backdropFilter: 'blur(16px)',
                }}
            >
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 11 }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: muted ? '#94a3b8' : '#34d399' }}>
                        {muted ? <MicOff size={14} /> : <Mic size={14} />}
                        <strong>{muted ? 'VOICE STANDBY' : 'VOICE COMMAND ACTIVE'}</strong>
                    </span>
                </div>

                <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: 10, letterSpacing: '0.35em', color: '#38bdf8', fontWeight: 700 }}>
                        SPARK 2.0
                    </div>
                    <div style={{ fontSize: 22, fontWeight: 700, color: '#f8fafc', fontFamily: 'monospace', lineHeight: 1.05 }}>
                        {timeStr}
                    </div>
                    <div style={{ fontSize: 9, letterSpacing: '0.18em', color: '#94a3b8' }}>{dateStr}</div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 10, fontSize: 11 }}>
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

            {/* 3-COLUMN SYMMETRICAL JARVIS COCKPIT */}
            <main
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'grid',
                    gridTemplateColumns: 'minmax(250px, 315px) minmax(280px, 1fr) minmax(250px, 315px)',
                    alignItems: 'center',
                    gap: 14,
                    flex: 1,
                }}
            >
                {/* LEFT WING: SYSTEM STATUS + COMMS + KNOWLEDGE */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    <section style={hudPanel} aria-label="System Telemetry">
                        <div style={hudTitle}>
                            <span>SYSTEM STATUS</span>
                            <Activity size={13} />
                        </div>
                        {[
                            ['CPU', cpuPct, connected ? percentage(host.cpu_percent) : '—'],
                            ['MEMORY', ramPct, connected ? percentage(host.ram_percent) : '—'],
                        ].map(([label, val, text]) => (
                            <div key={label} style={{ marginBottom: 7 }}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, color: '#cbd5e1', marginBottom: 3 }}>
                                    <span>{label}</span>
                                    <span style={{ fontFamily: 'monospace', color: '#38bdf8' }}>{text}</span>
                                </div>
                                <div style={{ height: 5, borderRadius: 2, background: 'rgba(148,163,184,0.16)', overflow: 'hidden' }}>
                                    <div
                                        style={{
                                            width: `${val}%`,
                                            height: '100%',
                                            background: 'linear-gradient(90deg, #0284c7, #38bdf8)',
                                            boxShadow: '0 0 10px rgba(56,189,248,0.7)',
                                        }}
                                    />
                                </div>
                            </div>
                        ))}
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 10, color: '#94a3b8' }}>
                            <ShieldCheck size={12} color="#34d399" />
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

                    <section style={hudPanel} aria-label="Knowledge & Graphs">
                        <div style={hudTitle}>
                            <span>KNOWLEDGE &amp; GRAPHS</span>
                            <Cpu size={12} />
                        </div>
                        {renderSwitchGrid(knowledgeIds, 2)}
                    </section>
                </div>

                {/* CENTER VOLUMETRIC TARGET RETICLE + WORKBENCH + VOICE SKILL GUIDE */}
                <section
                    aria-label="Neural Target Core"
                    style={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: 12,
                    }}
                >
                    <div
                        style={{
                            position: 'relative',
                            padding: 22,
                            borderRadius: '50%',
                            border: '2px solid rgba(56, 189, 248, 0.45)',
                            boxShadow:
                                '0 0 80px rgba(14, 165, 233, 0.32), inset 0 0 50px rgba(56, 189, 248, 0.16)',
                        }}
                    >
                        <div
                            style={{
                                padding: 10,
                                borderRadius: '50%',
                                border: '1px dashed rgba(56, 189, 248, 0.55)',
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

                    <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', alignItems: 'center', gap: 8 }}>
                        <motion.button
                            onClick={onCockpit}
                            whileHover={reduced ? {} : { scale: 1.04 }}
                            whileTap={reduced ? {} : { scale: 0.97 }}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 9,
                                padding: '11px 22px',
                                borderRadius: 999,
                                border: '1px solid rgba(56, 189, 248, 0.8)',
                                background: 'linear-gradient(135deg, rgba(14, 165, 233, 0.94), rgba(29, 78, 216, 0.9))',
                                color: '#ffffff',
                                fontSize: 12,
                                fontWeight: 700,
                                letterSpacing: '0.1em',
                                cursor: 'pointer',
                                boxShadow: '0 0 34px rgba(14, 165, 233, 0.55)',
                            }}
                        >
                            <AudioLines size={16} />
                            OPEN WORKBENCH
                        </motion.button>
                        <motion.button
                            onClick={() => window.sparkElectron?.invoke('spark:open-experience', 'holo').catch(() => {})}
                            whileHover={reduced ? {} : { scale: 1.04 }}
                            whileTap={reduced ? {} : { scale: 0.97 }}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 6,
                                padding: '11px 14px',
                                borderRadius: 999,
                                border: '1px solid rgba(52, 211, 153, 0.55)',
                                background: 'rgba(16, 185, 129, 0.16)',
                                color: '#6ee7b7',
                                fontSize: 11,
                                fontWeight: 700,
                                letterSpacing: '0.06em',
                                cursor: 'pointer',
                            }}
                        >
                            HOLO 3D + HANDS
                        </motion.button>
                        <motion.button
                            onClick={() => window.sparkElectron?.invoke('spark:open-experience', 'brain-map').catch(() => {})}
                            whileHover={reduced ? {} : { scale: 1.04 }}
                            whileTap={reduced ? {} : { scale: 0.97 }}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 6,
                                padding: '11px 14px',
                                borderRadius: 999,
                                border: '1px solid rgba(56, 189, 248, 0.45)',
                                background: 'rgba(14, 165, 233, 0.14)',
                                color: '#7dd3fc',
                                fontSize: 11,
                                fontWeight: 700,
                                letterSpacing: '0.06em',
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
                            whileTap={reduced ? {} : { scale: 0.97 }}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 6,
                                padding: '11px 14px',
                                borderRadius: 999,
                                border: '1px solid rgba(148, 163, 184, 0.35)',
                                background: 'rgba(4, 18, 40, 0.8)',
                                color: '#e2e8f0',
                                fontSize: 11,
                                fontWeight: 600,
                                cursor: 'pointer',
                            }}
                        >
                            AR HUD FULLSCREEN
                        </motion.button>
                        <motion.button
                            onClick={onTools}
                            whileHover={reduced ? {} : { scale: 1.04 }}
                            whileTap={reduced ? {} : { scale: 0.97 }}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 6,
                                padding: '11px 14px',
                                borderRadius: 999,
                                border: '1px solid rgba(56, 189, 248, 0.4)',
                                background: 'rgba(4, 18, 40, 0.8)',
                                color: '#e2e8f0',
                                fontSize: 11,
                                fontWeight: 600,
                                cursor: 'pointer',
                            }}
                        >
                            <Sliders size={14} />
                            ALL TOOLS
                        </motion.button>
                    </div>

                    {/* Optional Inline Voice & Skill Guide (appears when any skill is toggled/clicked) */}
                    {selectedSkill && (
                        <div
                            style={{
                                ...hudPanel,
                                maxWidth: 440,
                                width: '100%',
                                padding: '10px 14px',
                                borderColor: 'rgba(52, 211, 153, 0.5)',
                            }}
                        >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                                <strong style={{ fontSize: 12, color: '#38bdf8' }}>
                                    {selectedSkill.name} — {activeSkills[selectedSkill.id] ? 'ACTIVE' : 'PAUSED'}
                                </strong>
                                <div style={{ display: 'flex', gap: 6 }}>
                                    <button
                                        onClick={() => speakGuide(selectedSkill)}
                                        style={{
                                            display: 'inline-flex',
                                            alignItems: 'center',
                                            gap: 4,
                                            padding: '3px 8px',
                                            borderRadius: 6,
                                            border: '1px solid rgba(56, 189, 248, 0.45)',
                                            background: 'rgba(14, 165, 233, 0.18)',
                                            color: '#e0f2fe',
                                            fontSize: 10,
                                            cursor: 'pointer',
                                        }}
                                    >
                                        <Volume2 size={12} />
                                        Speak Guide
                                    </button>
                                    <button
                                        onClick={() => setSelectedSkill(null)}
                                        style={{
                                            padding: '3px 7px',
                                            borderRadius: 6,
                                            border: '1px solid rgba(148, 163, 184, 0.25)',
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
                            <p style={{ margin: '0 0 4px', fontSize: 11, color: '#cbd5e1' }}>{selectedSkill.guide}</p>
                            <div style={{ fontSize: 11, color: '#34d399' }}>
                                <strong>Say:</strong> {selectedSkill.voice}
                            </div>
                        </div>
                    )}

                    {latest && !selectedSkill && (
                        <div
                            style={{
                                maxWidth: 420,
                                padding: '6px 14px',
                                borderRadius: 999,
                                background: 'rgba(4, 18, 40, 0.78)',
                                border: '1px solid rgba(56, 189, 248, 0.26)',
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

                {/* RIGHT WING: SKILLS (WITH VOICE GUIDE) + REPOS & AUTONOMY */}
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
                                            borderRadius: 6,
                                            border: on
                                                ? '1px solid rgba(52, 211, 153, 0.42)'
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
        </div>
    );
}
