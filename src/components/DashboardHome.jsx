import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
    Activity,
    AudioLines,
    ChevronDown,
    Cpu,
    ExternalLink,
    HelpCircle,
    Mic,
    MicOff,
    Minimize2,
    Power,
    ShieldCheck,
    Sliders,
    Smartphone,
    Volume2,
    Watch,
} from 'lucide-react';
import ThreeReactorCore from './ThreeReactorCore';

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

const glassPod = {
    position: 'relative',
    background: 'linear-gradient(150deg, rgba(6, 24, 52, 0.72), rgba(2, 10, 26, 0.88))',
    border: '1px solid rgba(56, 189, 248, 0.44)',
    borderRadius: 14,
    padding: '10px 12px',
    backdropFilter: 'blur(24px) saturate(160%)',
    boxShadow: '0 14px 36px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(186, 230, 253, 0.22)',
};

const SKILLS_CATALOG = [
    {
        id: 'rea_audit',
        name: 'REA Audit',
        voice: '"Scan REA reports" or click Open',
        guide: 'Scans local repository analysis JSON reports and screens licenses safely.',
        util: 'REA audit',
    },
    {
        id: 'cli_ollama',
        name: 'CLI-Anything',
        voice: '"Check Ollama status" or "List local models"',
        guide: 'Runs verified local Ollama CLI commands with SQLite receipts.',
    },
    {
        id: 'hermes_agent',
        name: 'Hermes Agent',
        voice: '"Run Hermes health check" or "Hermes execution status"',
        guide: 'Delegates local autonomous tasks to Hermes over MCP/ACP.',
    },
    {
        id: 'presenter',
        name: 'Presenter',
        voice: '"Start presenter", "Scroll smoothly", "Pause presenter"',
        guide: 'Hands-free voice scrolling and navigation for webpages.',
    },
    {
        id: 'chrome_permit',
        name: 'Personal Chrome',
        voice: '"Count my personal Chrome tabs"',
        guide: 'Single-use owner-permitted personal Chrome inspection.',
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

function RadialGauge({ label, value, display }) {
    const r = 20;
    const c = 2 * Math.PI * r;
    const offset = c - (value / 100) * c;
    return (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <svg width="48" height="48" viewBox="0 0 48 48">
                <circle cx="24" cy="24" r={r} fill="none" stroke="rgba(56,189,248,0.16)" strokeWidth="4" />
                <circle
                    cx="24"
                    cy="24"
                    r={r}
                    fill="none"
                    stroke="#38bdf8"
                    strokeWidth="4"
                    strokeLinecap="round"
                    strokeDasharray={c}
                    strokeDashoffset={offset}
                    transform="rotate(-90 24 24)"
                    style={{ filter: 'drop-shadow(0 0 5px #38bdf8)' }}
                />
                <text x="24" y="28" textAnchor="middle" fill="#f8fafc" fontSize="10" fontWeight="700" fontFamily="monospace">
                    {display}
                </text>
            </svg>
            <div>
                <div style={{ fontSize: 10, fontWeight: 700, letterSpacing: '0.14em', color: '#bae6fd' }}>{label}</div>
                <div style={{ fontSize: 10, color: '#64748b' }}>{display === '—' ? 'Connect core for readings' : 'Live'}</div>
            </div>
        </div>
    );
}

export default function DashboardHome({
    brainGraph,
    brainError,
    connected,
    ready,
    diagnostics,
    messages = [],
    muted,
    navigate,
    onCockpit,
    onTools,
    onUtility,
    onSettings,
    onMiniBot,
    onOpenExperience,
    onOpenPortal,
}) {
    const reduced = useReducedMotion();
    const [now, setNow] = useState(() => new Date());
    const [tilt, setTilt] = useState({ x: 0, y: 0 });
    const [leftOpen, setLeftOpen] = useState('comms'); // 'comms' | 'phone'
    const [rightOpen, setRightOpen] = useState('spatial'); // 'spatial' | 'skills' | 'repos'
    const [bridges, setBridges] = useState(INITIAL_BRIDGES);
    const [selectedSkill, setSelectedSkill] = useState(null);

    useEffect(() => {
        const t = setInterval(() => setNow(new Date()), 15000);
        return () => clearInterval(t);
    }, []);

    useEffect(() => {
        if (!connected) return;
        fetch('http://127.0.0.1:8000/bridges/status')
            .then((r) => (r.ok ? r.json() : null))
            .then((data) => {
                if (data?.ok && data.bridges) setBridges((prev) => ({ ...prev, ...data.bridges }));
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
            if (data?.ok && data.bridges) setBridges((prev) => ({ ...prev, ...data.bridges }));
        } catch {
            // Optimistic fallback
        }
    };

    const launchExp = (name) => {
        if (onOpenExperience) onOpenExperience(name);
        else window.sparkElectron?.invoke('spark:open-experience', name).catch(() => {});
    };

    const launchPortal = (req) => {
        if (onOpenPortal) onOpenPortal(req);
        else window.sparkElectron?.invoke('spark:jarvis', req).catch(() => {});
    };

    const speakGuide = (skill) => {
        try {
            if (typeof window !== 'undefined' && window.speechSynthesis) {
                window.speechSynthesis.cancel();
                window.speechSynthesis.speak(new SpeechSynthesisUtterance(`${skill.name}. ${skill.guide} Say ${skill.voice}`));
            }
        } catch {
            // Ignore
        }
    };

    const host = connected ? diagnostics?.host || {} : {};
    const cpuVal = connected ? pctNum(host.cpu_percent) : 0;
    const ramVal = connected ? pctNum(host.ram_percent) : 0;
    const cpuText = connected ? percentage(host.cpu_percent) : '—';
    const ramText = connected ? percentage(host.ram_percent) : '—';
    const graphCount = brainGraph?.totalNodes ?? brainGraph?.nodes?.length;
    const graphCountLabel = brainGraph?.kind === 'graphify' ? ' code graph nodes' : ' records in view';
    const provider = connected ? diagnostics?.ai_provider || (ready ? 'NEURAL READY' : 'IDLE') : 'No backend connection';
    const latest = messages.length ? messages[messages.length - 1] : null;

    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    const renderActionRow = (id, openLabel, onOpen) => {
        const item = bridges[id];
        if (!item) return null;
        return (
            <div
                key={id}
                style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 6,
                    padding: '5px 8px',
                    borderRadius: 8,
                    background: 'rgba(8, 22, 46, 0.72)',
                    border: item.enabled ? '1px solid rgba(56,189,248,0.3)' : '1px solid rgba(248,113,113,0.3)',
                }}
            >
                <span style={{ fontSize: 11, color: '#f1f5f9', fontWeight: 500 }}>{item.label}</span>
                <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                    {onOpen && (
                        <button
                            type="button"
                            onClick={onOpen}
                            style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 3,
                                padding: '2px 7px',
                                borderRadius: 5,
                                border: '1px solid rgba(56,189,248,0.45)',
                                background: 'rgba(14,165,233,0.18)',
                                color: '#7dd3fc',
                                fontSize: 10,
                                cursor: 'pointer',
                            }}
                        >
                            {openLabel}
                            <ExternalLink size={10} />
                        </button>
                    )}
                    <button
                        type="button"
                        onClick={() => toggleBridge(id)}
                        title="Kill switch toggle"
                        style={{
                            padding: '2px 6px',
                            borderRadius: 5,
                            border: 'none',
                            background: item.enabled ? 'rgba(16,185,129,0.22)' : 'rgba(239,68,68,0.22)',
                            color: item.enabled ? '#34d399' : '#f87171',
                            fontSize: 9.5,
                            fontWeight: 700,
                            cursor: 'pointer',
                        }}
                    >
                        {item.enabled ? 'ON' : 'KILL'}
                    </button>
                </div>
            </div>
        );
    };

    const accordionHeader = (title, icon, isOpen, onToggle) => (
        <button
            type="button"
            onClick={onToggle}
            style={{
                width: '100%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                background: 'transparent',
                border: 'none',
                borderBottom: isOpen ? '1px solid rgba(56,189,248,0.22)' : 'none',
                padding: isOpen ? '0 0 6px' : '0',
                marginBottom: isOpen ? 8 : 0,
                color: '#38bdf8',
                fontSize: 10,
                fontWeight: 700,
                letterSpacing: '0.2em',
                textTransform: 'uppercase',
                cursor: 'pointer',
            }}
        >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                {icon}
                {title}
            </span>
            <ChevronDown
                size={14}
                style={{ transform: isOpen ? 'rotate(180deg)' : 'rotate(0deg)', transition: 'transform 0.2s ease' }}
            />
        </button>
    );

    return (
        <div
            className="sd-home"
            onPointerMove={(e) => {
                if (reduced) return;
                const nx = (e.clientX / Math.max(window.innerWidth, 1)) * 2 - 1;
                const ny = (e.clientY / Math.max(window.innerHeight, 1)) * 2 - 1;
                setTilt({ x: -ny * 4, y: nx * 5 });
            }}
            style={{
                position: 'relative',
                flex: 1,
                height: '100%',
                maxHeight: 'calc(100vh - 76px)',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                padding: '8px 14px 10px',
                borderRadius: 18,
                overflow: 'hidden',
                background:
                    'radial-gradient(circle at 50% 48%, rgba(14, 165, 233, 0.26), rgba(4, 14, 34, 0.95) 52%, #01040d 100%)',
                border: '1px solid rgba(56, 189, 248, 0.32)',
                boxShadow: 'inset 0 0 60px rgba(14, 165, 233, 0.12)',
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
                        'linear-gradient(rgba(56, 189, 248, 0.055) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.055) 1px, transparent 1px)',
                    backgroundSize: '36px 36px',
                    maskImage: 'radial-gradient(circle at 50% 50%, black 30%, transparent 82%)',
                }}
            />

            {/* COMPACT TOP VISOR BAR */}
            <header
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '5px 16px',
                    borderRadius: 12,
                    background: 'rgba(3, 12, 28, 0.78)',
                    border: '1px solid rgba(56, 189, 248, 0.35)',
                    backdropFilter: 'blur(18px)',
                }}
            >
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 11, color: muted ? '#94a3b8' : '#34d399' }}>
                    {muted ? <MicOff size={13} /> : <Mic size={13} />}
                    <strong>{muted ? 'MIC MUTED' : 'VOICE ACTIVE'}</strong>
                </span>
                <div style={{ display: 'flex', alignItems: 'baseline', gap: 10 }}>
                    <span style={{ fontSize: 10, letterSpacing: '0.32em', color: '#38bdf8', fontWeight: 700 }}>SPARK 2.0</span>
                    <strong style={{ fontSize: 17, fontFamily: 'monospace', color: '#f8fafc' }}>{timeStr}</strong>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11 }}>
                    <span
                        style={{
                            width: 7,
                            height: 7,
                            borderRadius: '50%',
                            background: connected ? '#38bdf8' : '#f87171',
                            boxShadow: connected ? '0 0 10px #38bdf8' : 'none',
                        }}
                    />
                    <span style={{ color: '#bae6fd', fontFamily: 'monospace' }}>{provider}</span>
                </div>
            </header>

            {/* 3-COLUMN PARALLAX STAGE (ZERO SCROLL, ACCORDION PODS) */}
            <div
                style={{
                    position: 'relative',
                    zIndex: 2,
                    flex: 1,
                    minHeight: 0,
                    display: 'grid',
                    gridTemplateColumns: 'minmax(255px, 310px) minmax(280px, 1fr) minmax(255px, 310px)',
                    alignItems: 'center',
                    gap: 14,
                    margin: '6px 0',
                }}
            >
                {/* LEFT PARALLAX WING */}
                <div
                    style={{
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 8,
                        transform: reduced ? 'none' : `perspective(1000px) rotateY(${tilt.y * 0.9}deg) rotateX(${tilt.x * 0.7}deg)`,
                        transition: 'transform 0.12s ease-out',
                    }}
                >
                    {/* Telemetry Pod */}
                    <section style={glassPod} aria-label="Runtime readings">
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                            <span style={{ fontSize: 10, letterSpacing: '0.2em', color: '#38bdf8', fontWeight: 700 }}>
                                SYSTEM VITALS
                            </span>
                            <span style={{ fontSize: 10, color: connected ? '#34d399' : '#94a3b8' }}>
                                {connected ? 'Core Online' : 'No backend connection'}
                            </span>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                            <RadialGauge label="CPU" value={cpuVal} display={cpuText} />
                            <RadialGauge label="RAM" value={ramVal} display={ramText} />
                        </div>
                        <div style={{ marginTop: 6, fontSize: 10.5, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: 5 }}>
                            <ShieldCheck size={12} color="#34d399" />
                            <strong>
                                {typeof graphCount === 'number' ? graphCount.toLocaleString() : '—'}
                                <small>{graphCountLabel}</small>
                            </strong>
                            <span style={{ display: 'none' }}>{brainGraph ? 'LOCAL KNOWLEDGE' : brainError || ''}</span>
                        </div>
                    </section>

                    {/* Accordion 1: Messaging & Cloud (WhatsApp, Telegram, Gmail, Drive, Signal) */}
                    <section style={glassPod} aria-label="Messaging and accounts">
                        {accordionHeader(
                            'WhatsApp · Telegram · Mail',
                            <Power size={12} />,
                            leftOpen === 'comms',
                            () => setLeftOpen(leftOpen === 'comms' ? 'phone' : 'comms')
                        )}
                        {leftOpen === 'comms' && (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
                                {renderActionRow('whatsapp', 'Open Chat', () => launchExp('whatsapp'))}
                                {renderActionRow('telegram', 'Pair Bot', () => navigate?.('Integrations'))}
                                {renderActionRow('gmail', 'Sync', () => navigate?.('Connections'))}
                                {renderActionRow('gdrive', 'Sync', () => navigate?.('Connections'))}
                                {renderActionRow('signal', null, null)}
                            </div>
                        )}
                    </section>

                    {/* Accordion 2: Phone (Live Share) & Watch */}
                    <section style={glassPod} aria-label="Phone and watch connectivity">
                        {accordionHeader(
                            'Phone Live Share & Watch',
                            <Smartphone size={12} />,
                            leftOpen === 'phone',
                            () => setLeftOpen(leftOpen === 'phone' ? 'comms' : 'phone')
                        )}
                        {leftOpen === 'phone' && (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                                <button
                                    type="button"
                                    onClick={() => onUtility?.('Phone / watch')}
                                    style={{
                                        display: 'flex',
                                        alignItems: 'center',
                                        justifyContent: 'space-between',
                                        padding: '8px 10px',
                                        borderRadius: 9,
                                        border: '1px solid rgba(56,189,248,0.45)',
                                        background: 'rgba(14,165,233,0.16)',
                                        color: '#f8fafc',
                                        fontSize: 11,
                                        cursor: 'pointer',
                                    }}
                                >
                                    <span>Phone Link (USB / Wi-Fi / BT Passcode)</span>
                                    <strong style={{ color: '#38bdf8' }}>PAIR →</strong>
                                </button>
                                <button
                                    type="button"
                                    onClick={() => onUtility?.('Phone / watch')}
                                    style={{
                                        display: 'flex',
                                        alignItems: 'center',
                                        justifyContent: 'space-between',
                                        padding: '8px 10px',
                                        borderRadius: 9,
                                        border: '1px solid rgba(52,211,153,0.4)',
                                        background: 'rgba(16,185,129,0.13)',
                                        color: '#f8fafc',
                                        fontSize: 11,
                                        cursor: 'pointer',
                                    }}
                                >
                                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                                        <Watch size={13} color="#34d399" />
                                        Garmin / Watch Health Sync
                                    </span>
                                    <strong style={{ color: '#34d399' }}>OPEN →</strong>
                                </button>
                                <button
                                    type="button"
                                    onClick={onCockpit}
                                    style={{
                                        display: 'flex',
                                        alignItems: 'center',
                                        justifyContent: 'space-between',
                                        padding: '7px 10px',
                                        borderRadius: 9,
                                        border: '1px solid rgba(148,163,184,0.3)',
                                        background: 'rgba(15,23,42,0.65)',
                                        color: '#e2e8f0',
                                        fontSize: 11,
                                        cursor: 'pointer',
                                    }}
                                >
                                    <span>Live Camera &amp; Hand Stream</span>
                                    <strong style={{ color: '#7dd3fc' }}>WORKBENCH →</strong>
                                </button>
                            </div>
                        )}
                    </section>
                </div>

                {/* CENTER THREE.JS 3D REACTOR STAGE */}
                <section
                    aria-labelledby="sd-hero-title"
                    style={{
                        display: 'flex',
                        flexDirection: 'column',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: 6,
                    }}
                >
                    <div style={{ position: 'relative', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                        <ThreeReactorCore connected={connected} ready={ready} reduced={reduced} />
                        <div
                            style={{
                                position: 'absolute',
                                pointerEvents: 'none',
                                textAlign: 'center',
                                textShadow: '0 0 22px rgba(56,189,248,0.95)',
                            }}
                        >
                            <h1
                                id="sd-hero-title"
                                style={{
                                    margin: 0,
                                    fontSize: 20,
                                    fontWeight: 800,
                                    letterSpacing: '0.28em',
                                    color: '#ffffff',
                                }}
                            >
                                SPARK
                            </h1>
                            <div style={{ fontSize: 9, letterSpacing: '0.24em', color: '#bae6fd', marginTop: 2 }}>
                                {ready ? 'NEURAL ONLINE' : connected ? 'CORE READY' : 'STANDBY'}
                            </div>
                        </div>
                    </div>

                    {selectedSkill ? (
                        <div style={{ ...glassPod, maxWidth: 400, width: '100%', padding: '8px 12px', borderColor: 'rgba(52,211,153,0.55)' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 3 }}>
                                <strong style={{ fontSize: 11, color: '#38bdf8' }}>{selectedSkill.name}</strong>
                                <div style={{ display: 'flex', gap: 5 }}>
                                    <button
                                        type="button"
                                        onClick={() => speakGuide(selectedSkill)}
                                        style={{
                                            display: 'inline-flex',
                                            alignItems: 'center',
                                            gap: 4,
                                            padding: '2px 7px',
                                            borderRadius: 5,
                                            border: '1px solid rgba(56,189,248,0.5)',
                                            background: 'rgba(14,165,233,0.2)',
                                            color: '#e0f2fe',
                                            fontSize: 10,
                                            cursor: 'pointer',
                                        }}
                                    >
                                        <Volume2 size={11} />
                                        Speak
                                    </button>
                                    {selectedSkill.util && (
                                        <button
                                            type="button"
                                            onClick={() => onUtility?.(selectedSkill.util)}
                                            style={{
                                                padding: '2px 7px',
                                                borderRadius: 5,
                                                border: '1px solid rgba(52,211,153,0.5)',
                                                background: 'rgba(16,185,129,0.2)',
                                                color: '#6ee7b7',
                                                fontSize: 10,
                                                cursor: 'pointer',
                                            }}
                                        >
                                            Open
                                        </button>
                                    )}
                                    <button
                                        type="button"
                                        onClick={() => setSelectedSkill(null)}
                                        style={{ background: 'transparent', border: 'none', color: '#94a3b8', cursor: 'pointer', fontSize: 11 }}
                                    >
                                        ✕
                                    </button>
                                </div>
                            </div>
                            <div style={{ fontSize: 10.5, color: '#cbd5e1' }}>{selectedSkill.guide}</div>
                            <div style={{ fontSize: 10.5, color: '#34d399', marginTop: 2 }}>Say: {selectedSkill.voice}</div>
                        </div>
                    ) : latest ? (
                        <div
                            style={{
                                maxWidth: 420,
                                padding: '5px 14px',
                                borderRadius: 999,
                                background: 'rgba(4, 18, 40, 0.78)',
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
                    ) : (
                        <div style={{ fontSize: 11, color: '#64748b' }}>A fresh starting point · Say a command or open Workbench</div>
                    )}
                </section>

                {/* RIGHT PARALLAX WING */}
                <div
                    style={{
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 8,
                        transform: reduced ? 'none' : `perspective(1000px) rotateY(${tilt.y * -0.9}deg) rotateX(${tilt.x * 0.7}deg)`,
                        transition: 'transform 0.12s ease-out',
                    }}
                >
                    {/* Accordion 1: Spatial 3D, Graphs & Obsidian */}
                    <section style={glassPod} aria-label="Spatial and knowledge graphs">
                        {accordionHeader(
                            'Holo 3D · Brain Graph · Wiki',
                            <Cpu size={12} />,
                            rightOpen === 'spatial',
                            () => setRightOpen(rightOpen === 'spatial' ? 'repos' : 'spatial')
                        )}
                        {rightOpen === 'spatial' && (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
                                {renderActionRow('holo_files', '3D Hands', () => launchExp('holo'))}
                                {renderActionRow('brain_graph', '3D Atlas', () => launchExp('brain'))}
                                {renderActionRow('obsidian', 'Vault', () => launchExp('obsidian'))}
                                {renderActionRow('graphify', 'Nodes', () => navigate?.('Knowledge'))}
                                {renderActionRow('graphiti', 'Memory', () => navigate?.('Memory'))}
                                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 5 }}>
                                    {renderActionRow('langgraph', null, null)}
                                    {renderActionRow('llm_wiki', null, null)}
                                </div>
                            </div>
                        )}
                    </section>

                    {/* Accordion 2: VAOS, VYNDI OS, VEDM & PC Autonomy */}
                    <section style={glassPod} aria-label="Enterprise repos and PC autonomy">
                        {accordionHeader(
                            'VAOS · VYNDI OS · VEDM · PC',
                            <Power size={12} />,
                            rightOpen === 'repos',
                            () => setRightOpen(rightOpen === 'repos' ? 'skills' : 'repos')
                        )}
                        {rightOpen === 'repos' && (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
                                {renderActionRow('vaos', 'Portal', () => launchPortal({ action: 'open' }))}
                                {renderActionRow('vyndi_os', 'Portal', () => launchPortal({ action: 'open-portal', portal: 'vyndi-os' }))}
                                {renderActionRow('vedm', 'Portal', () => launchPortal({ action: 'open-portal', portal: 'vedm' }))}
                                {renderActionRow('pc_optimization', 'Manage', () => navigate?.('PC manager'))}
                                {renderActionRow('autonomy', 'Config', () => onSettings?.())}
                            </div>
                        )}
                    </section>

                    {/* Accordion 3: Skills & Voice Guide */}
                    <section style={glassPod} aria-label="Skills and voice guide">
                        {accordionHeader(
                            'Skills & Voice Guide',
                            <HelpCircle size={12} />,
                            rightOpen === 'skills',
                            () => setRightOpen(rightOpen === 'skills' ? 'spatial' : 'skills')
                        )}
                        {rightOpen === 'skills' && (
                            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 5 }}>
                                {SKILLS_CATALOG.map((s) => (
                                    <button
                                        key={s.id}
                                        type="button"
                                        onClick={() => setSelectedSkill(s)}
                                        style={{
                                            padding: '6px 8px',
                                            borderRadius: 7,
                                            border: '1px solid rgba(52,211,153,0.4)',
                                            background: 'rgba(16,185,129,0.13)',
                                            color: '#e2e8f0',
                                            fontSize: 10.5,
                                            textAlign: 'left',
                                            cursor: 'pointer',
                                        }}
                                    >
                                        {s.name}
                                    </button>
                                ))}
                            </div>
                        )}
                    </section>
                </div>
            </div>

            {/* UNIFIED BOTTOM GLASS ACTION VISOR */}
            <footer
                style={{
                    position: 'relative',
                    zIndex: 2,
                    display: 'flex',
                    flexWrap: 'nowrap',
                    justifyContent: 'center',
                    alignItems: 'center',
                    gap: 8,
                    padding: '7px 14px',
                    borderRadius: 14,
                    background: 'rgba(3, 12, 28, 0.84)',
                    border: '1px solid rgba(56, 189, 248, 0.38)',
                    backdropFilter: 'blur(20px)',
                }}
            >
                <motion.button
                    type="button"
                    onClick={onCockpit}
                    whileHover={reduced ? {} : { scale: 1.03 }}
                    style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 7,
                        padding: '8px 18px',
                        borderRadius: 999,
                        border: '1px solid rgba(56,189,248,0.85)',
                        background: 'linear-gradient(135deg, rgba(14,165,233,0.95), rgba(29,78,216,0.9))',
                        color: '#fff',
                        fontSize: 11,
                        fontWeight: 700,
                        letterSpacing: '0.1em',
                        cursor: 'pointer',
                        boxShadow: '0 0 22px rgba(14,165,233,0.5)',
                    }}
                >
                    <AudioLines size={14} />
                    NEURAL WORKBENCH
                </motion.button>
                <button
                    type="button"
                    onClick={() => launchExp('holo')}
                    style={{
                        padding: '8px 12px',
                        borderRadius: 999,
                        border: '1px solid rgba(52,211,153,0.5)',
                        background: 'rgba(16,185,129,0.16)',
                        color: '#6ee7b7',
                        fontSize: 10.5,
                        fontWeight: 700,
                        cursor: 'pointer',
                    }}
                >
                    HOLO 3D + HANDS
                </button>
                <button
                    type="button"
                    onClick={() => launchExp('whatsapp')}
                    style={{
                        padding: '8px 12px',
                        borderRadius: 999,
                        border: '1px solid rgba(56,189,248,0.4)',
                        background: 'rgba(14,165,233,0.14)',
                        color: '#bae6fd',
                        fontSize: 10.5,
                        fontWeight: 600,
                        cursor: 'pointer',
                    }}
                >
                    WHATSAPP
                </button>
                <button
                    type="button"
                    onClick={() => onUtility?.('Phone / watch')}
                    style={{
                        padding: '8px 12px',
                        borderRadius: 999,
                        border: '1px solid rgba(56,189,248,0.4)',
                        background: 'rgba(14,165,233,0.14)',
                        color: '#bae6fd',
                        fontSize: 10.5,
                        fontWeight: 600,
                        cursor: 'pointer',
                    }}
                >
                    PHONE / WATCH
                </button>
                {onMiniBot && (
                    <button
                        type="button"
                        onClick={onMiniBot}
                        style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 5,
                            padding: '8px 12px',
                            borderRadius: 999,
                            border: '1px solid rgba(167,139,250,0.45)',
                            background: 'rgba(139,92,246,0.16)',
                            color: '#ddd6fe',
                            fontSize: 10.5,
                            fontWeight: 600,
                            cursor: 'pointer',
                        }}
                    >
                        <Minimize2 size={12} />
                        GLASS BOT WIDGET
                    </button>
                )}
                <button
                    type="button"
                    onClick={onTools}
                    style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 5,
                        padding: '8px 12px',
                        borderRadius: 999,
                        border: '1px solid rgba(148,163,184,0.35)',
                        background: 'rgba(15,23,42,0.75)',
                        color: '#e2e8f0',
                        fontSize: 10.5,
                        fontWeight: 600,
                        cursor: 'pointer',
                    }}
                >
                    <Sliders size={12} />
                    ALL TOOLS
                </button>
            </footer>
        </div>
    );
}
