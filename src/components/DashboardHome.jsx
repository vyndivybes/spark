import React, { useEffect, useRef } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
    Activity,
    ArrowUpRight,
    AudioLines,
    BookOpen,
    Cpu,
    Database,
    Mic,
    MicOff,
    Network,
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
            ? 'Spark'
            : sender || 'Spark';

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
    const provider = diagnostics?.ai_provider || (ready ? 'Ready' : 'Standby');

    const tiles = [
        ['Knowledge', BookOpen, 'Notes, memory & graph', '01'],
        ['Missions', Workflow, 'Goals & active agents', '02'],
        ['Connections', Network, 'Devices, phone & tools', '03'],
    ];

    return (
        <div
            ref={motionRoot}
            className="sd-home"
            style={{
                maxWidth: 1120,
                margin: '0 auto',
                padding: '20px 24px 40px',
                display: 'flex',
                flexDirection: 'column',
                gap: 24,
            }}
        >
            {/* Futuristic Glanceable Status Strip */}
            <header
                aria-label="System status"
                style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 12,
                    padding: '10px 16px',
                    borderRadius: 999,
                    background: 'rgba(10, 18, 36, 0.72)',
                    border: '1px solid rgba(56, 189, 248, 0.22)',
                    backdropFilter: 'blur(14px)',
                }}
            >
                <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap', fontSize: 13 }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: connected ? '#38bdf8' : '#94a3b8' }}>
                        <Activity size={14} />
                        <strong>{connected ? 'CORE ONLINE' : 'CORE OFFLINE'}</strong>
                    </span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: '#cbd5e1' }}>
                        <Sparkles size={14} />
                        {provider}
                    </span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: '#94a3b8' }}>
                        <Cpu size={14} />
                        CPU {connected ? percentage(host.cpu_percent) : '—'}
                    </span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: '#94a3b8' }}>
                        <Database size={14} />
                        RAM {connected ? percentage(host.ram_percent) : '—'}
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
                    {muted ? 'Mic Muted' : 'Mic Live'}
                </span>
            </header>

            {/* Clean Futuristic Hero */}
            <section
                aria-labelledby="sd-hero-title"
                style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
                    alignItems: 'center',
                    gap: 24,
                    padding: '28px 32px',
                    borderRadius: 24,
                    background: 'linear-gradient(135deg, rgba(14, 24, 48, 0.85), rgba(8, 14, 28, 0.92))',
                    border: '1px solid rgba(56, 189, 248, 0.2)',
                    boxShadow: '0 20px 60px rgba(0, 0, 0, 0.35)',
                }}
            >
                <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                    <span
                        style={{
                            fontSize: 11,
                            letterSpacing: '0.18em',
                            textTransform: 'uppercase',
                            color: '#38bdf8',
                            fontWeight: 600,
                        }}
                    >
                        SPARK 2.0 / NEURAL DECK
                    </span>
                    <h1
                        id="sd-hero-title"
                        style={{
                            margin: 0,
                            fontSize: 'clamp(28px, 4vw, 42px)',
                            lineHeight: 1.1,
                            fontWeight: 600,
                            color: '#f8fafc',
                        }}
                    >
                        Ready when you are.
                    </h1>
                    <p style={{ margin: 0, fontSize: 15, color: '#94a3b8', maxWidth: 420 }}>
                        One voice cockpit for your local AI, memory, and connected devices.
                    </p>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 4 }}>
                        <button className="sd-primary" onClick={onCockpit}>
                            <AudioLines size={18} />
                            Open Voice Cockpit
                            <ArrowUpRight size={16} />
                        </button>
                        <button
                            className="sd-text-button"
                            onClick={onTools}
                            style={{
                                padding: '10px 18px',
                                borderRadius: 999,
                                border: '1px solid rgba(148, 163, 184, 0.25)',
                            }}
                        >
                            All Tools
                            <ArrowUpRight size={15} />
                        </button>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 12, color: '#64748b' }}>
                        <ShieldCheck size={14} color="#38bdf8" />
                        <span>
                            {typeof graphCount === 'number'
                                ? `${graphCount.toLocaleString()} local knowledge nodes`
                                : brainError || 'Local-first privacy active'}
                        </span>
                    </div>
                </div>

                <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: 220 }}>
                    <HolographicCore
                        connected={connected}
                        ready={ready}
                        graphCount={graphCount}
                        cpu={percentage(host.cpu_percent)}
                        memory={percentage(host.ram_percent)}
                        provider={diagnostics?.ai_provider}
                    />
                </div>
            </section>

            {/* 3 Simple Action Tiles */}
            <section
                aria-label="Quick workspaces"
                style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                    gap: 16,
                }}
            >
                {tiles.map(([name, Icon, subtitle, index]) => (
                    <motion.button
                        key={name}
                        onClick={() => navigate(name)}
                        whileHover={reduced ? {} : { y: -3 }}
                        style={{
                            textAlign: 'left',
                            padding: '20px 22px',
                            borderRadius: 18,
                            background: 'rgba(15, 23, 42, 0.72)',
                            border: '1px solid rgba(56, 189, 248, 0.18)',
                            color: '#f8fafc',
                            cursor: 'pointer',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: 10,
                        }}
                    >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%' }}>
                            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, color: '#38bdf8', fontWeight: 600 }}>
                                <Icon size={18} />
                                {name}
                            </span>
                            <span style={{ fontSize: 11, color: '#64748b', fontFamily: 'monospace' }}>{index}</span>
                        </div>
                        <span style={{ fontSize: 13, color: '#94a3b8' }}>{subtitle}</span>
                    </motion.button>
                ))}
            </section>

            {/* Compact Recent Activity */}
            <section
                aria-label="Recent activity"
                style={{
                    padding: '18px 22px',
                    borderRadius: 18,
                    background: 'rgba(10, 18, 36, 0.65)',
                    border: '1px solid rgba(148, 163, 184, 0.14)',
                }}
            >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                    <span style={{ fontSize: 12, letterSpacing: '0.12em', textTransform: 'uppercase', color: '#94a3b8' }}>
                        Recent Session
                    </span>
                    <span style={{ fontSize: 12, color: '#38bdf8', fontFamily: 'monospace' }}>
                        {messages.length.toString().padStart(2, '0')} msgs
                    </span>
                </div>
                {messages.length ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        {messages.slice(-3).map((message, index) => (
                            <div
                                key={index}
                                style={{
                                    display: 'flex',
                                    gap: 10,
                                    fontSize: 13,
                                    color: '#cbd5e1',
                                    padding: '6px 0',
                                    borderTop: index > 0 ? '1px solid rgba(148, 163, 184, 0.1)' : 'none',
                                }}
                            >
                                <strong style={{ color: '#38bdf8', minWidth: 48 }}>
                                    {senderName(message.sender || message.role)}
                                </strong>
                                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                    {String(message.text || message.content || 'Session message')}
                                </span>
                            </div>
                        ))}
                    </div>
                ) : (
                    <p style={{ margin: 0, fontSize: 13, color: '#64748b' }}>
                        No messages yet. Click <strong>Open Voice Cockpit</strong> to begin.
                    </p>
                )}
            </section>
        </div>
    );
}
