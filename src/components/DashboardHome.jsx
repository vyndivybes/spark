import React, { useEffect, useRef, useState } from 'react';
import { useReducedMotion } from 'framer-motion';
import {
    AudioLines,
    Box,
    Camera,
    CameraOff,
    Cpu,
    ExternalLink,
    Hand,
    Maximize2,
    Mic,
    MicOff,
    Power,
    Search,
    ShieldCheck,
    Smartphone,
    Sparkles,
    Volume2,
    Watch,
} from 'lucide-react';
import ThreeReactorCore from './ThreeReactorCore';
import { ConversationComposer, ConversationHistory } from './ChatModule';

const pctNum = (value) =>
    typeof value === 'number' && Number.isFinite(value) ? Math.min(100, Math.max(0, Math.round(value))) : 0;

const percentage = (value) =>
    typeof value === 'number' && Number.isFinite(value) ? `${value.toFixed(0)}%` : '—';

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

const DEFAULT_BRIDGES = {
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
    holo_files: { label: 'Holo 3D + Hands', enabled: true },
    brain_graph: { label: '3D Brain Graph', enabled: true },
    pc_optimization: { label: 'PC Optimization', enabled: true },
    autonomy: { label: 'Autonomy', enabled: true },
};

function RadialGauge({ label, value, display }) {
    const r = 18;
    const c = 2 * Math.PI * r;
    const offset = c - (value / 100) * c;
    return (
        <div className="jl-gauge">
            <svg width="42" height="42" viewBox="0 0 42 42" aria-hidden="true">
                <circle cx="21" cy="21" r={r} fill="none" stroke="rgba(148,197,232,0.12)" strokeWidth="3.5" />
                <circle
                    cx="21"
                    cy="21"
                    r={r}
                    fill="none"
                    stroke="#56ccf2"
                    strokeWidth="3.5"
                    strokeLinecap="round"
                    strokeDasharray={c}
                    strokeDashoffset={offset}
                    transform="rotate(-90 21 21)"
                />
                <text x="21" y="24.5" textAnchor="middle" fill="#f1f7fb" fontSize="9.5" fontWeight="650" fontFamily="Consolas, monospace">
                    {display}
                </text>
            </svg>
            <div className="jl-gauge-meta">
                <strong>{label}</strong>
                <span>{display === '—' ? 'Connect core for readings' : 'Live'}</span>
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
    sessionControls = {},
    onFindTools,
    onUtility,
    onSettings,
    onCockpit,
    onArHud,
    onExperiences,
    onOpenExperience,
    onOpenPortal,
}) {
    const reduced = useReducedMotion();
    const leftWingRef = useRef(null);
    const rightWingRef = useRef(null);
    const [now, setNow] = useState(() => new Date());
    const [commandLane, setCommandLane] = useState('session');
    const [hubTab, setHubTab] = useState('comms'); // 'comms' | 'spatial' | 'portals' | 'skills'
    const [sessionTab, setSessionTab] = useState('Conversation');
    const [selectedSkill, setSelectedSkill] = useState(null);
    const [bridges, setBridges] = useState(DEFAULT_BRIDGES);

    const conversation = messages.filter((message) => message.sender !== 'System' || message.sources?.length);
    const activity = [...messages.filter((message) => message.sender === 'System'), ...(sessionControls.activity || [])]
        .sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0))
        .slice(0, 20);

    useEffect(() => {
        const t = setInterval(() => setNow(new Date()), 15000);
        return () => clearInterval(t);
    }, []);

    useEffect(() => {
        if (!connected || typeof fetch !== 'function') return;
        fetch('http://127.0.0.1:8000/bridges/status')
            .then((r) => (r.ok ? r.json() : null))
            .then((data) => {
                if (data?.ok && data.bridges) {
                    setBridges((prev) => {
                        const next = { ...prev };
                        for (const [k, v] of Object.entries(data.bridges)) {
                            next[k] = { ...(prev[k] || {}), ...v, label: DEFAULT_BRIDGES[k]?.label || v.label || k };
                        }
                        return next;
                    });
                }
            })
            .catch(() => {});
    }, [connected]);

    const toggleBridge = async (id) => {
        const nextEnabled = !bridges[id]?.enabled;
        setBridges((prev) => ({ ...prev, [id]: { ...(prev[id] || {}), enabled: nextEnabled } }));
        try {
            const res = await fetch('http://127.0.0.1:8000/bridges/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ id, enabled: nextEnabled }),
            });
            const data = await res.json();
            if (data?.ok && data.bridges) {
                setBridges((prev) => {
                    const merged = { ...prev };
                    for (const [k, v] of Object.entries(data.bridges)) {
                        merged[k] = { ...(prev[k] || {}), ...v, label: DEFAULT_BRIDGES[k]?.label || v.label || k };
                    }
                    return merged;
                });
            }
        } catch {
            // Keep optimistic local switch state when offline
        }
    };

    const launchExp = (name) => {
        if (onOpenExperience) {
            onOpenExperience(name);
            return;
        }
        if (name === 'holo' || name === 'brain') {
            window.sparkElectron?.invoke('spark:spatial-launch', name).catch(() => {});
            return;
        }
        window.sparkElectron?.invoke('spark:open-experience', name).catch(() => {});
    };

    const launchPortal = (req) => {
        if (onOpenPortal) onOpenPortal(req);
        else window.sparkElectron?.invoke('spark:jarvis', req).catch(() => {});
    };

    const triggerArHud = () => {
        if (onArHud) onArHud();
        else {
            window.sparkElectron?.send('window-fullscreen');
            onCockpit?.();
        }
    };

    const speakGuide = (skill) => {
        try {
            if (typeof window !== 'undefined' && window.speechSynthesis) {
                window.speechSynthesis.cancel();
                window.speechSynthesis.speak(new SpeechSynthesisUtterance(`${skill.name}. ${skill.guide} Say ${skill.voice}`));
            }
        } catch {
            // Ignore synthesis errors
        }
    };

    const handlePointerMove = (e) => {
        if (reduced) return;
        const nx = (e.clientX / Math.max(window.innerWidth, 1)) * 2 - 1;
        const ny = (e.clientY / Math.max(window.innerHeight, 1)) * 2 - 1;
        const rx = (-ny * 2.4).toFixed(2);
        const ryLeft = (nx * 3.0).toFixed(2);
        const ryRight = (-nx * 3.0).toFixed(2);
        if (leftWingRef.current) {
            leftWingRef.current.style.transform = `perspective(1100px) rotateY(${ryLeft}deg) rotateX(${rx}deg)`;
        }
        if (rightWingRef.current) {
            rightWingRef.current.style.transform = `perspective(1100px) rotateY(${ryRight}deg) rotateX(${rx}deg)`;
        }
    };

    const handlePointerLeave = () => {
        if (leftWingRef.current) leftWingRef.current.style.transform = 'perspective(1100px) rotateY(0deg) rotateX(0deg)';
        if (rightWingRef.current) rightWingRef.current.style.transform = 'perspective(1100px) rotateY(0deg) rotateX(0deg)';
    };

    const host = connected ? diagnostics?.host || {} : {};
    const cpuVal = connected ? pctNum(host.cpu_percent) : 0;
    const ramVal = connected ? pctNum(host.ram_percent) : 0;
    const cpuText = connected ? percentage(host.cpu_percent) : '—';
    const ramText = connected ? percentage(host.ram_percent) : '—';
    const graphCount = brainGraph?.totalNodes ?? brainGraph?.nodes?.length;
    const graphCountLabel = brainGraph?.kind === 'graphify' ? ' code graph nodes' : ' records in view';
    const provider = connected ? diagnostics?.ai_provider || (ready ? 'NEURAL READY' : 'IDLE') : 'No backend connection';
    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    const renderBridgeRow = (id, openLabel, onOpen) => {
        const item = bridges[id];
        if (!item) return null;
        return (
            <div key={id} className={`jl-row ${item.enabled ? '' : 'is-disabled'}`}>
                <span className="jl-row-title">{item.label}</span>
                <div className="jl-row-actions">
                    {onOpen && (
                        <button
                            type="button"
                            className="jl-pill-btn"
                            disabled={!item.enabled}
                            title={!item.enabled ? `${item.label} is disabled — toggle ON first` : undefined}
                            onClick={onOpen}
                        >
                            {openLabel}
                            <ExternalLink size={10} />
                        </button>
                    )}
                    <button
                        type="button"
                        className={`jl-switch-pill ${item.enabled ? 'is-on' : 'is-off'}`}
                        aria-pressed={Boolean(item.enabled)}
                        title={`Toggle ${item.label} bridge`}
                        onClick={() => toggleBridge(id)}
                    >
                        {item.enabled ? 'ON' : 'OFF'}
                    </button>
                </div>
            </div>
        );
    };

    return (
        <div className="sd-home jl-shell" onPointerMove={handlePointerMove} onPointerLeave={handlePointerLeave}>
            {/* Subtle Nested Status Strip */}
            <header className="jl-statusbar">
                <span className={`jl-status-chip ${!muted && ready ? 'is-live' : ''}`}>
                    {muted ? <MicOff size={12} /> : <Mic size={12} />}
                    <strong>{ready ? (muted ? 'Mic muted' : 'Listening') : 'Voice standby'}</strong>
                </span>
                <div className="jl-clock-pill">
                    <span>SPARK 2.0</span>
                    <strong>{timeStr}</strong>
                </div>
                <div className="jl-provider-chip">
                    <i className={connected ? 'is-online' : ''} />
                    <span>{provider}</span>
                </div>
            </header>

            <div className="sd-command-lane-picker" aria-label="Command panel">
                {['systems', 'session'].map((lane) => (
                    <button key={lane} type="button" aria-pressed={commandLane === lane} onClick={() => setCommandLane(lane)}>
                        {lane === 'systems' ? 'Systems' : 'Session'}
                    </button>
                ))}
            </div>

            <div className="sd-operations-grid" data-lane={commandLane}>
                {/* LEFT BENTO RAIL: Vitals + Nested Segmented Hub */}
                <div ref={leftWingRef} className="sd-operations-wing sd-systems-wing jl-wing">
                    <section className="jl-bento-card" aria-label="Runtime readings">
                        <div className="jl-card-head">
                            <span className="jl-eyebrow">SYSTEM VITALS</span>
                            <span className={`jl-badge ${connected ? 'is-ok' : ''}`}>
                                {connected ? 'Core Online' : 'No backend connection'}
                            </span>
                        </div>
                        <div className="jl-gauges-row">
                            <RadialGauge label="CPU" value={cpuVal} display={cpuText} />
                            <RadialGauge label="RAM" value={ramVal} display={ramText} />
                        </div>
                        <div className="jl-vitals-foot">
                            <span className="jl-nodes-count">
                                <ShieldCheck size={12} />
                                <strong>
                                    {typeof graphCount === 'number' ? graphCount.toLocaleString() : '—'}
                                    <small>{graphCountLabel}</small>
                                </strong>
                                <span style={{ display: 'none' }}>{brainGraph ? 'LOCAL KNOWLEDGE' : brainError || ''}</span>
                            </span>
                            <button type="button" className="jl-ghost-btn" onClick={onSettings}>
                                Audio settings
                            </button>
                        </div>
                    </section>

                    {/* Nested Segmented Bento Hub: Comms · Spatial · Portals · Skills */}
                    <section className="jl-bento-card jl-hub-card" aria-label="Connected channels and workspaces">
                        <div className="jl-seg-track" role="tablist" aria-label="Workspace channels">
                            {[
                                ['comms', 'Comms'],
                                ['spatial', 'Spatial'],
                                ['portals', 'Portals'],
                                ['skills', 'Skills'],
                            ].map(([id, label]) => (
                                <button
                                    key={id}
                                    type="button"
                                    role="tab"
                                    aria-selected={hubTab === id}
                                    className={`jl-seg-btn ${hubTab === id ? 'is-active' : ''}`}
                                    onClick={() => setHubTab(id)}
                                >
                                    {label}
                                </button>
                            ))}
                        </div>

                        <div className="jl-hub-body">
                            {hubTab === 'comms' && (
                                <div className="jl-stack">
                                    <div className="jl-quick-pair">
                                        <button type="button" className="jl-mini-tile" onClick={() => onUtility?.('Phone / watch')}>
                                            <Smartphone size={13} />
                                            <span>Phone Link</span>
                                            <em>Pair →</em>
                                        </button>
                                        <button type="button" className="jl-mini-tile" onClick={() => onUtility?.('Phone / watch')}>
                                            <Watch size={13} />
                                            <span>Watch Sync</span>
                                            <em>Open →</em>
                                        </button>
                                    </div>
                                    {renderBridgeRow('whatsapp', 'Chat', () => launchExp('whatsapp'))}
                                    {renderBridgeRow('telegram', 'Bot', () => navigate?.('Integrations'))}
                                    {renderBridgeRow('gmail', 'Sync', () => navigate?.('Connections'))}
                                    {renderBridgeRow('gdrive', 'Sync', () => navigate?.('Connections'))}
                                    {renderBridgeRow('signal', null, null)}
                                </div>
                            )}

                            {hubTab === 'spatial' && (
                                <div className="jl-stack">
                                    {renderBridgeRow('holo_files', '3D Hands', () => launchExp('holo'))}
                                    {renderBridgeRow('brain_graph', '3D Atlas', () => launchExp('brain'))}
                                    {renderBridgeRow('obsidian', 'Vault', () => launchExp('obsidian'))}
                                    {renderBridgeRow('graphify', 'Nodes', () => navigate?.('Knowledge'))}
                                    {renderBridgeRow('graphiti', 'Memory', () => navigate?.('Memory'))}
                                    <div className="jl-two-col">
                                        {renderBridgeRow('langgraph', null, null)}
                                        {renderBridgeRow('llm_wiki', null, null)}
                                    </div>
                                </div>
                            )}

                            {hubTab === 'portals' && (
                                <div className="jl-stack">
                                    {renderBridgeRow('vaos', 'Portal', () => launchPortal({ action: 'open' }))}
                                    {renderBridgeRow('vyndi_os', 'Portal', () => launchPortal({ action: 'open-portal', portal: 'vyndi-os' }))}
                                    {renderBridgeRow('vedm', 'Portal', () => launchPortal({ action: 'open-portal', portal: 'vedm' }))}
                                    {renderBridgeRow('pc_optimization', 'Manage', () => navigate?.('PC manager'))}
                                    {renderBridgeRow('autonomy', 'Config', () => onSettings?.())}
                                </div>
                            )}

                            {hubTab === 'skills' && (
                                <div className="jl-stack">
                                    <div className="jl-skills-grid">
                                        {SKILLS_CATALOG.map((s) => (
                                            <button
                                                key={s.id}
                                                type="button"
                                                className={`jl-skill-chip ${selectedSkill?.id === s.id ? 'is-selected' : ''}`}
                                                onClick={() => setSelectedSkill(selectedSkill?.id === s.id ? null : s)}
                                            >
                                                {s.name}
                                            </button>
                                        ))}
                                    </div>
                                    {selectedSkill ? (
                                        <div className="jl-skill-popover">
                                            <div className="jl-skill-popover-head">
                                                <strong>{selectedSkill.name}</strong>
                                                <div>
                                                    <button type="button" className="jl-pill-btn" onClick={() => speakGuide(selectedSkill)}>
                                                        <Volume2 size={11} /> Speak
                                                    </button>
                                                    {selectedSkill.util && (
                                                        <button type="button" className="jl-pill-btn" onClick={() => onUtility?.(selectedSkill.util)}>
                                                            Open
                                                        </button>
                                                    )}
                                                </div>
                                            </div>
                                            <p>{selectedSkill.guide}</p>
                                            <small>Say: {selectedSkill.voice}</small>
                                        </div>
                                    ) : (
                                        <p className="jl-hint">Select a skill to hear or view its voice trigger.</p>
                                    )}
                                </div>
                            )}
                        </div>
                    </section>
                </div>

                {/* CENTER THREE.JS 3D REACTOR + NESTED SPATIAL DOCK */}
                <section className="sd-reactor-zone jl-center-stage" aria-labelledby="sd-hero-title">
                    <div className="jl-reactor-wrap">
                        <ThreeReactorCore connected={connected} ready={ready} reduced={reduced} signal={sessionControls.micSignal} />
                        <div className="jl-reactor-label">
                            <h1 id="sd-hero-title">SPARK</h1>
                            <span>{ready ? (muted ? 'MIC MUTED' : 'LISTENING') : connected ? 'VOICE STANDBY' : 'CORE OFFLINE'}</span>
                        </div>
                    </div>

                    <div className="jl-spatial-dock" role="toolbar" aria-label="Spatial launchers">
                        <button type="button" className="jl-dock-primary" onClick={onCockpit}>
                            <Sparkles size={13} />
                            <span>Workbench</span>
                        </button>
                        <button type="button" className="jl-dock-btn" onClick={() => launchExp('holo')}>
                            <Hand size={13} />
                            <span>Holo 3D</span>
                        </button>
                        <button type="button" className="jl-dock-btn" onClick={() => launchExp('brain')}>
                            <Cpu size={13} />
                            <span>Brain 3D</span>
                        </button>
                        <button type="button" className="jl-dock-btn" onClick={triggerArHud}>
                            <Maximize2 size={12} />
                            <span>AR HUD</span>
                        </button>
                        {onExperiences && (
                            <button type="button" className="jl-dock-btn" onClick={onExperiences}>
                                <Box size={13} />
                                <span>Deck</span>
                            </button>
                        )}
                    </div>
                </section>

                {/* RIGHT BENTO RAIL: Session Inspector */}
                <div ref={rightWingRef} className="sd-operations-wing sd-session-wing jl-wing">
                    <section className="sd-command-session jl-bento-card jl-session-card" aria-label="Current session">
                        <header className="jl-card-head">
                            <h2>Session</h2>
                            <span className="sd-session-state" data-ready={ready}>
                                {ready ? 'Ready' : connected ? 'Standby' : 'Offline'}
                            </span>
                        </header>
                        <div className="sd-session-switch jl-seg-track" role="group" aria-label="Session view">
                            {['Conversation', 'Activity', 'Approvals'].map((tab) => (
                                <button
                                    key={tab}
                                    type="button"
                                    aria-pressed={sessionTab === tab}
                                    className={`jl-seg-btn ${sessionTab === tab ? 'is-active' : ''}`}
                                    onClick={() => setSessionTab(tab)}
                                >
                                    {tab}
                                    {tab === 'Approvals' && sessionControls.confirmationRequest && (
                                        <span aria-label="Pending request"> · 1</span>
                                    )}
                                </button>
                            ))}
                        </div>
                        <div className="sd-session-body">
                            {sessionTab === 'Conversation' &&
                                (conversation.length ? (
                                    <ConversationHistory messages={conversation.slice(-50)} onOpenSource={sessionControls.onOpenSource} />
                                ) : (
                                    <p>Send a message to start.</p>
                                ))}
                            {sessionTab === 'Activity' &&
                                (activity.length ? (
                                    <ol className="sd-session-timeline">
                                        {activity.map((event, index) => (
                                            <li key={index}>
                                                <span>{event.sender}</span>
                                                <time>{event.time}</time>
                                                <p>{event.text}</p>
                                            </li>
                                        ))}
                                    </ol>
                                ) : (
                                    <p>No session activity yet.</p>
                                ))}
                            {sessionTab === 'Approvals' && (
                                <div className="sd-session-approvals">
                                    <p>
                                        {sessionControls.confirmationRequest
                                            ? 'Awaiting review: ' + sessionControls.confirmationRequest.tool
                                            : 'No live tool approvals waiting.'}
                                    </p>
                                    <button type="button" onClick={() => navigate('Approvals')}>
                                        Open approval queue
                                    </button>
                                </div>
                            )}
                        </div>
                    </section>
                </div>
            </div>

            <footer className="sd-operations-dock sd-command-bar jl-command-bar">
                <ConversationComposer {...sessionControls} />
                <div className="sd-command-controls">
                    <button
                        type="button"
                        aria-label={sessionControls.powered ? 'Turn Spark off' : 'Turn Spark on'}
                        aria-pressed={sessionControls.powered}
                        onClick={sessionControls.onPower}
                    >
                        <Power size={15} />
                    </button>
                    <button
                        type="button"
                        onClick={sessionControls.startVoice}
                        disabled={!connected || !sessionControls.powered}
                        hidden={sessionControls.sessionReady}
                    >
                        <AudioLines size={15} /> Start voice
                    </button>
                    <button
                        type="button"
                        aria-label={muted ? 'Unmute microphone' : 'Mute microphone'}
                        disabled={!sessionControls.sessionReady}
                        aria-pressed={!muted}
                        onClick={sessionControls.onMic}
                    >
                        {muted ? <MicOff size={15} /> : <Mic size={15} />}
                    </button>
                    <button
                        type="button"
                        aria-label={sessionControls.cameraActive ? 'Turn camera off' : 'Turn camera on'}
                        aria-pressed={sessionControls.cameraActive}
                        onClick={sessionControls.onCamera}
                    >
                        {sessionControls.cameraActive ? <Camera size={15} /> : <CameraOff size={15} />}
                    </button>
                    <button type="button" aria-label="Find tools" onClick={onFindTools}>
                        <Search size={15} />
                    </button>
                </div>
            </footer>
        </div>
    );
}
