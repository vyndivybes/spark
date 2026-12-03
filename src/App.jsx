import ReaWorkflowBridge from './components/ReaWorkflowBridge';
import React, { useEffect, useState, useRef } from 'react';
import {createPortal} from 'react-dom';
import socket from './sparkSocket.mjs';

import Visualizer from './components/Visualizer';
import TopAudioBar from './components/TopAudioBar';
const CadWindow = deferredPanel(() => import('./components/CadWindow'));
const BrowserWindow = deferredPanel(() => import('./components/BrowserWindow'));
import ChatModule from './components/ChatModule';
import LivePeopleRecognition from './components/LivePeopleRecognition';
import ToolsModule from './components/ToolsModule';
import {BrowserEchoAudio} from './audio/BrowserEchoAudio.mjs';
import {useStartupBriefing} from './audio/useStartupBriefing.mjs';
import {WindowsSpeech} from './audio/WindowsSpeech.mjs';
import {VoiceStudioSpeech} from './audio/VoiceStudioSpeech.mjs';
import { Mic, MicOff, Settings, X, Minus, Power, Video, VideoOff, Layout, Hand, Printer, Clock, Activity, Search, Timer } from 'lucide-react';
// MemoryPrompt removed - memory is now actively saved to project
import ConfirmationPopup from './components/ConfirmationPopup';
import AuthLock from './components/AuthLock';
const KasaWindow = deferredPanel(() => import('./components/KasaWindow'));
const PrinterWindow = deferredPanel(() => import('./components/PrinterWindow'));
const SettingsWindow = deferredPanel(() => import('./components/SettingsWindow'));
const SystemCenter = deferredPanel(() => import('./components/SystemCenter'));
const HealthConnectPanel = deferredPanel(() => import('./components/HealthConnectPanel'));
const ReaAuditPanel = deferredPanel(() => import('./components/ReaAuditPanel'));
const FocusPanel = deferredPanel(() => import('./components/FocusPanel'));
const SparkRecordsPanel = deferredPanel(() => import('./components/SparkRecordsPanel'));
const CockpitNodes = deferredPanel(() => import('./components/CockpitNodes'));
const CommandCenter = deferredPanel(() => import('./components/CommandCenter'));
import EvolutionActivity from './components/EvolutionActivity';
import './command-center.css';
import './dashboard.css';
import './holographic.css';
import ReminderToast from './components/ReminderToast';
import {formatHealthReport, formatTranscript} from './utils/sessionTools.mjs';
import {getIpcRenderer} from './utils/electronBridge.mjs';
import AntigravityBackdrop from './components/AntigravityBackdrop';


function deferredPanel(load) {
    const Panel = React.lazy(load);
    return props => <React.Suspense fallback={<div role="status" className="p-4 text-cyan-100">Loading panel…</div>}><Panel {...props}/></React.Suspense>;
}

const ipcRenderer = getIpcRenderer();
const loadLocalRecords=()=>ipcRenderer ? ipcRenderer.invoke('spark:local-records') : Promise.resolve([]);
const loadCockpitNodes=request=>ipcRenderer ? ipcRenderer.invoke('spark:cockpit-nodes',request) : Promise.reject(Error('Open the Spark desktop app.'));
ipcRenderer?.invoke('spark:workspace-token').then(token=>{socket.workspaceToken=token;}).catch(()=>{});

function App() {
    const [activePanel, setActivePanel] = useState(null);
    const setPanel = (panel, next) => setActivePanel(current => {
        const visible = current === panel;
        const open = typeof next === 'function' ? next(visible) : next;
        return open ? panel : visible ? null : current;
    });
    const showSparkData = activePanel === 'records';
    const setShowSparkData = next => setPanel('records', next);
    const showCockpitNodes = activePanel === 'nodes';
    const setShowCockpitNodes = next => setPanel('nodes', next);
    const [status, setStatus] = useState('Disconnected');
    const [liveState, setLiveState] = useState({state:'disconnected',message:'Waiting for SPARK Core...'});
    const [socketConnected, setSocketConnected] = useState(socket.connected); // Track socket connection reactively
    const [audioTransport, setAudioTransport] = useState('pending');
    // Auth State
    const [isAuthenticated, setIsAuthenticated] = useState(() => {
        // Optimistically assume authenticated if face auth is NOT enabled
        return localStorage.getItem('face_auth_enabled') !== 'true';
    });

    // Initialize from LocalStorage to prevent flash of UI
    const [isLockScreenVisible, setIsLockScreenVisible] = useState(() => {
        const saved = localStorage.getItem('face_auth_enabled');
        // If saved is 'true', we MUST start locked.
        // If 'false' or null (default off), we start unlocked.
        return saved === 'true';
    });

    // Local state for tracking settings, also init from local storage
    const [faceAuthEnabled, setFaceAuthEnabled] = useState(() => {
        return localStorage.getItem('face_auth_enabled') === 'true';
    });


    const [isConnected, setIsConnected] = useState(true); // Power state DEFAULT ON
    const [isMuted, setIsMuted] = useState(true); // Mic state DEFAULT MUTED
    const [isVideoOn, setIsVideoOn] = useState(false); // Video state
    const [isCameraSharing, setIsCameraSharing] = useState(false); // Session-only camera permission
    const [groqVisionAvailable, setGroqVisionAvailable] = useState(false);
    const [messages, setMessages] = useState([]);
    const [inputValue, setInputValue] = useState('');
    const [cadData, setCadData] = useState(null);
    const [cadThoughts, setCadThoughts] = useState(''); // Streaming AI thoughts
    const [cadRetryInfo, setCadRetryInfo] = useState({ attempt: 1, maxAttempts: 3, error: null }); // Retry status
    const [browserData, setBrowserData] = useState({ image: null, logs: [] });
    // showMemoryPrompt removed - memory is now actively saved to project
    const [confirmationRequest, setConfirmationRequest] = useState(null); // { id, tool, args }
    const [toolActivity, setToolActivity] = useState([]);
    const recordToolActivity = (sender, text) => {
        const event = {sender, text, time: new Date().toLocaleTimeString(), timestamp: Date.now()};
        setToolActivity(previous => [...previous, event].slice(-20));
    };

    const [kasaDevices, setKasaDevices] = useState([]);
    const showKasaWindow = activePanel === 'lights';
    const setShowKasaWindow = next => setPanel('lights', next);
    const showPrinterWindow = activePanel === 'printers';
    const setShowPrinterWindow = next => setPanel('printers', next);
    const showCadWindow = activePanel === 'cad';
    const setShowCadWindow = next => setPanel('cad', next);
    const showBrowserWindow = activePanel === 'browser';
    const setShowBrowserWindow = next => setPanel('browser', next);

    // Printing workflow status (for top toolbar display)
    const [slicingStatus, setSlicingStatus] = useState({ active: false, percent: 0, message: '' });
    const [activePrintStatus, setActivePrintStatus] = useState(null); // {printer, progress_percent, time_elapsed, state}
    const [printerCount, setPrinterCount] = useState(0); // Count of connected printers
    const [currentTime, setCurrentTime] = useState(new Date()); // Live clock


    // RESTORED STATE
    const [aiAudioData, setAiAudioData] = useState(new Array(64).fill(0));
    const [micAudioData, setMicAudioData] = useState(new Array(32).fill(0));
    const [fps, setFps] = useState(0);

    // Device states - microphones, speakers, webcams
    const [micDevices, setMicDevices] = useState([]);
    const [speakerDevices, setSpeakerDevices] = useState([]);
    const [webcamDevices, setWebcamDevices] = useState([]);

    // Selected device IDs - restored from localStorage
    const [selectedMicId, setSelectedMicId] = useState(() => localStorage.getItem('selectedMicId') || '');
    const [selectedSpeakerId, setSelectedSpeakerId] = useState(() => localStorage.getItem('selectedSpeakerId') || '');
    const [selectedWebcamId, setSelectedWebcamId] = useState(() => localStorage.getItem('selectedWebcamId') || '');
    const showSettings = activePanel === 'settings';
    const setShowSettings = next => setPanel('settings', next);
    const showSystems = activePanel === 'systems';
    const setShowSystems = next => setPanel('systems', next);
    const showPhoneWatch = activePanel === 'phone';
    const setShowPhoneWatch = next => setPanel('phone', next);
    const showReaAudit = activePanel === 'audit';
    const setShowReaAudit = next => setPanel('audit', next);
    const showFocus = activePanel === 'focus';
    const setShowFocus = next => setPanel('focus', next);
    const [showWorkspace, setShowWorkspace] = useState(true);
    const [voiceRequested, setVoiceRequested] = useState(false);
    const startupVoice = useStartupBriefing({socket, connected:socketConnected,
        authenticated:isAuthenticated && !isLockScreenVisible, voiceRequested});
    const [workspaceNavigation, setWorkspaceNavigation] = useState(null);
    const [brainGraph,setBrainGraph] = useState(null);
    const [brainError,setBrainError] = useState('Loading Neural Atlas…');
    useEffect(() => {
        if (!isAuthenticated || isLockScreenVisible) {setBrainGraph(null);return undefined;}
        let disposed=false;
        let knownGraph;
        const refresh=()=>ipcRenderer?.invoke('spark:brain-display',knownGraph).then(graph=>{
            if(!disposed&&graph){
                knownGraph=graph.full?graph.modifiedAt:undefined;
                setBrainGraph(previous=>previous?.modifiedAt===graph.modifiedAt?previous:graph);
                setBrainError('');
            }
        }).catch(()=>{if(!disposed){knownGraph=undefined;setBrainGraph(null);setBrainError('Neural Atlas unavailable');}});
        refresh();
        const timer=setInterval(refresh,30000);
        return ()=>{disposed=true;clearInterval(timer);};
    },[isAuthenticated,isLockScreenVisible]);
    const [diagnostics, setDiagnostics] = useState(null);
    const [systemsNotice, setSystemsNotice] = useState('');
    const showExperiences = activePanel === 'experiences';
    const setShowExperiences = next => setPanel('experiences', next);
    const [experienceBusy, setExperienceBusy] = useState('');
    const [experienceMessage, setExperienceMessage] = useState('');
    const [currentProject, setCurrentProject] = useState('default');

    // Modular Mode State
    const [isModularMode, setIsModularMode] = useState(false);
    const [elementPositions, setElementPositions] = useState({
        video: { x: 40, y: 80 }, // Initial positions (approximate)
        visualizer: { x: window.innerWidth / 2, y: window.innerHeight / 2 - 150 },
        chat: { x: window.innerWidth / 2, y: window.innerHeight / 2 + 100 },
        cad: { x: window.innerWidth / 2 + 300, y: window.innerHeight / 2 },
        browser: { x: window.innerWidth / 2 - 300, y: window.innerHeight / 2 },
        kasa: { x: window.innerWidth / 2 + 350, y: window.innerHeight / 2 - 100 },
        printer: { x: window.innerWidth / 2 - 350, y: window.innerHeight / 2 - 100 },
        tools: { x: window.innerWidth / 2, y: window.innerHeight - 100 } // Fixed bottom OFFSET
    });

    const [elementSizes, setElementSizes] = useState({
        visualizer: { w: 550, h: 350 },
        chat: { w: 550, h: 220 },
        tools: { w: 500, h: 80 }, // Approx
        cad: { w: 400, h: 400 },
        browser: { w: 550, h: 380 },
        video: { w: 320, h: 180 },
        kasa: { w: 300, h: 380 }, // Approx
        printer: { w: 380, h: 380 } // Approx
    });
    const [activeDragElement, setActiveDragElement] = useState(null);

    // Z-Index Stacking Order (last element = highest z-index)
    const [zIndexOrder, setZIndexOrder] = useState([
        'visualizer', 'chat', 'tools', 'video', 'cad', 'browser', 'kasa', 'printer'
    ]);

    // Hand Control State
    const [cursorPos, setCursorPos] = useState({ x: 0, y: 0 });
    const [isPinching, setIsPinching] = useState(false);
    const [isHandTrackingEnabled, setIsHandTrackingEnabled] = useState(false); // DEFAULT OFF
    const [cursorSensitivity, setCursorSensitivity] = useState(2.0);
    const [isCameraFlipped, setIsCameraFlipped] = useState(false); // Gesture control camera flip

    // Refs for Loop Access (Avoiding Closure Staleness)
    const isHandTrackingEnabledRef = useRef(false); // DEFAULT OFF
    const cursorSensitivityRef = useRef(2.0);
    const isCameraFlippedRef = useRef(false);
    const handLandmarkerRef = useRef(null);
    const cursorTrailRef = useRef([]); // Stores last N positions for trail
    const [ripples, setRipples] = useState([]); // Visual ripples on click

    // Web Audio Context for Mic Visualization
    const audioContextRef = useRef(null);
    const analyserRef = useRef(null);
    const micVisualizerGenerationRef = useRef(0);
    const sourceRef = useRef(null);
    const animationFrameRef = useRef(null);

    // Video Refs
    const videoRef = useRef(null);
    const peopleMicRef = useRef(null);
    const canvasRef = useRef(null);
    const transmissionCanvasRef = useRef(null); // Dedicated canvas for resizing payload
    const videoIntervalRef = useRef(null);
    const lastFrameTimeRef = useRef(0);
    const frameCountRef = useRef(0);
    const lastSentCameraFrameRef = useRef(0);
    const lastVideoTimeRef = useRef(-1);

    // Ref to track video state for the loop (avoids closure staleness)
    const isVideoOnRef = useRef(false);
    const cameraShareRef = useRef(false); // Rendering stays local until owner approval
    const groqVisionAvailableRef = useRef(false);
    const liveStateRef = useRef('idle'); // Webcam RAF must observe current Live status
    const isModularModeRef = useRef(false);
    const elementPositionsRef = useRef(elementPositions);
    const activeDragElementRef = useRef(null);
    const lastActiveDragElementRef = useRef(null);
    const lastCursorPosRef = useRef({ x: 0, y: 0 });
    const lastWristPosRef = useRef({ x: 0, y: 0 }); // For stable fist gesture tracking

    // Smoothing and Snapping Refs
    const smoothedCursorPosRef = useRef({ x: 0, y: 0 });
    const snapStateRef = useRef({ isSnapped: false, element: null, snapPos: { x: 0, y: 0 } });

    // Mouse Drag Refs
    const dragOffsetRef = useRef({ x: 0, y: 0 });
    const isDraggingRef = useRef(false);

    // Update refs when state changes
    useEffect(() => {
        isModularModeRef.current = isModularMode;
        elementPositionsRef.current = elementPositions;
        isHandTrackingEnabledRef.current = isHandTrackingEnabled;
        cursorSensitivityRef.current = cursorSensitivity;
        isCameraFlippedRef.current = isCameraFlipped;
        console.log("[Ref Sync] Camera flipped ref updated to:", isCameraFlipped);
    }, [isModularMode, elementPositions, isHandTrackingEnabled, cursorSensitivity, isCameraFlipped]);

    // Live Clock Update
    useEffect(() => {
        const timer = setInterval(() => {
            setCurrentTime(new Date());
        }, 1000);
        return () => clearInterval(timer);
    }, []);

    // Centering Logic (Startup & Resize)
    useEffect(() => {
        const centerElements = () => {
            const width = window.innerWidth;
            const height = window.innerHeight;

            // Calculate available vertical space
            // Tools is fixed at bottom ~100px space
            const toolsY = height - 100;
            // ToolsModule uses translate(-50%, -50%). So its Center Y.
            // Let's reserve bottom 140px for tools to be safe and float it nicely.
            const toolsCenterY = height - 100;

            const gap = 20;

            // Chat: Anchor is Top-Center (translate(-50%, 0)).
            // We want Chat Bottom to be above Tools Top.
            // Tools Top = toolsCenterY - (ToolsHeight/2) approx 40 = height - 140;
            const chatBottomLimit = height - 140;

            // Dynamic Height Calculation to fit screen
            // Standard Heights
            let vizH = 400;
            let chatH = 250;
            const topBarHeight = 60;

            // Total needed: TopBar + Viz + Gap + Chat + Gap + Tools (140 reserved)
            const totalNeeded = topBarHeight + vizH + gap + chatH + gap + 140;

            if (height < totalNeeded) {
                // Scale down
                const available = height - topBarHeight - 140 - (gap * 2);
                // Allocate 60% to Viz, 40% to Chat
                vizH = available * 0.6;
                chatH = available * 0.4;
            }

            // Positions
            // Visualizer (Center Anchored)
            // Top of Viz = TopBarHeight. Center = TopBarHeight + VizH/2
            const vizY = topBarHeight + (vizH / 2); // Removed buffer

            // Chat (Top Anchored)
            // Top of Chat = TopBarHeight + VizH + Gap
            const chatY = topBarHeight + vizH + gap;

            setElementSizes(prev => ({
                ...prev,
                visualizer: { w: Math.min(600, width * 0.8), h: vizH },
                chat: { w: Math.min(600, width * 0.9), h: chatH }
            }));

            setElementPositions(prev => ({
                ...prev,
                visualizer: {
                    x: width / 2,
                    y: vizY
                },
                chat: {
                    x: width / 2,
                    y: chatY
                },
                tools: {
                    x: width / 2,
                    y: toolsCenterY
                }
            }));
        };

        // Center on mount
        centerElements();

        // Center on resize
        window.addEventListener('resize', centerElements);
        return () => window.removeEventListener('resize', centerElements);
    }, []);

    // Utility: Clamp position to viewport so component stays fully visible
    const clampToViewport = (pos, size) => {
        const margin = 10;
        const topBarHeight = 60;
        const width = window.innerWidth;
        const height = window.innerHeight;

        return {
            x: Math.max(size.w / 2 + margin, Math.min(width - size.w / 2 - margin, pos.x)),
            y: Math.max(size.h / 2 + margin + topBarHeight, Math.min(height - size.h / 2 - margin, pos.y))
        };
    };

    // Utility: Get z-index for an element based on stacking order
    const getZIndex = (id) => {
        const baseZ = 30; // Above background elements
        const index = zIndexOrder.indexOf(id);
        return baseZ + (index >= 0 ? index : 0);
    };

    // Utility: Bring element to front (highest z-index)
    const bringToFront = (id) => {
        setZIndexOrder(prev => {
            const filtered = prev.filter(el => el !== id);
            return [...filtered, id]; // Move to end = highest z-index
        });
    };

    // Ref to track if model has been auto-connected (prevents duplicate connections)
    const hasAutoConnectedRef = useRef(false);
    const lastLiveNoticeRef = useRef('');
    const activationPendingRef = useRef(false);
    const audioTransportRef = useRef('pending');
    const aiProviderRef = useRef('gemini');
    const audioBridgeRef = useRef(null);
    const windowsSpeechRef = useRef(null);
    const userMutedRef = useRef(false);
    useEffect(() => {
        const allowLocalCapture = event => {
            event.detail.allowed = isMuted && !cameraShareRef.current &&
                !['connected','connecting','reconnecting','starting'].includes(liveStateRef.current);
        };
        window.addEventListener('spark:people-capture-check', allowLocalCapture);
        return () => window.removeEventListener('spark:people-capture-check', allowLocalCapture);
    }, [isMuted]);

    // Auto-Connect Model on Start (Only after Auth and devices loaded)
    useEffect(() => {
        // Only auto-connect once: when socket connected, authenticated, and devices loaded
        if (voiceRequested && isConnected && isAuthenticated && socketConnected && audioTransport !== 'pending' && !hasAutoConnectedRef.current) {
            hasAutoConnectedRef.current = true;

            // Trigger Kasa and Printer Discovery
            socket.emit('discover_kasa');
            socket.emit('discover_printers');

            // Connect to model with small delay for socket stability
            const timer = setTimeout(() => {
                const index = micDevices.findIndex(d => d.deviceId === selectedMicId);
                const queryDevice = micDevices.find(d => d.deviceId === selectedMicId);
                const deviceName = queryDevice ? queryDevice.label : null;
                console.log("Auto-connecting to model with device:", deviceName, "Index:", index);

                setStatus('Connecting...');
                socket.emit('start_audio', {
                    workspace_token:socket.workspaceToken,
                    device_index: index >= 0 ? index : null,
                    device_name: deviceName,
                    muted: audioTransport === 'browser_aec' ? true : isMuted,
                    transport: audioTransport
                });
            }, 500);
        }
    }, [voiceRequested, isConnected, isAuthenticated, socketConnected, micDevices, selectedMicId, audioTransport]);

    useEffect(() => {
        // Socket IO Setup
        socket.on('connect', () => {
            setStatus('Backend Online');
            setSocketConnected(true);
            socket.emit('get_settings');
            socket.emit('get_audio_transport');
        });
        socket.on('spark_diagnostics', (data) => {
            if (data && typeof data === 'object') setDiagnostics(data);
        });
        socket.on('audio_transport_config', (data) => {
            const mode = data?.mode === 'native' ? 'native' : 'browser_aec';
            audioTransportRef.current = mode;
            aiProviderRef.current = data?.provider === 'groq' ? 'groq' : 'gemini';
            const groqReady = data?.groq_vision_available === true;
            groqVisionAvailableRef.current = groqReady;
            setGroqVisionAvailable(groqReady);
            if (cameraShareRef.current) socket.emit('set_camera_sharing', {enabled: false});
            cameraShareRef.current = false;
            setIsCameraSharing(false);
            setAudioTransport(mode);
        });
        socket.on('disconnect', () => {
            liveStateRef.current = 'idle';
            cameraShareRef.current = false;
            setIsCameraSharing(false);
            windowsSpeechRef.current?.stop();
            windowsSpeechRef.current = null;
            setStatus('Disconnected');
            setSocketConnected(false);
            hasAutoConnectedRef.current = false;
            audioBridgeRef.current?.stop();
            audioBridgeRef.current = null;
            setIsMuted(true);
        });
        socket.on('status', (data) => {
            addMessage('System', data.msg);
            // Update status bar based on backend messages
            if (data.msg === 'SPARK Stopped') {
                setStatus('Connected');
            }
        });
        socket.on('ai_status', (info) => {
            if (!info || !info.state) return;
            if (info.state !== 'connected' && cameraShareRef.current) {
                cameraShareRef.current = false;
                setIsCameraSharing(false);
                socket.emit('set_camera_sharing', {enabled: false});
            }
            liveStateRef.current = info.state;
            setLiveState(info);
            if (info.state === 'connected') {
                setStatus(aiProviderRef.current === 'groq' ? 'Groq Hands-Free Cloud Ready' : 'Gemini Live Connected');
                if (activationPendingRef.current) {
                    activationPendingRef.current = false;
                    if (audioTransportRef.current !== 'browser_aec') {
                        socket.emit('resume_audio');
                        setIsMuted(false);
                    }
                }
                if (audioTransportRef.current === 'browser_aec' && !audioBridgeRef.current) {
                    const bridge = new BrowserEchoAudio({
                        socket,
                        onMicPcm: pcm => peopleMicRef.current?.(pcm),
                        onCaptureState: ({available}) => {
                            const muted = userMutedRef.current || !available;
                            bridge.setMuted(muted);
                            socket.emit(muted ? 'pause_audio' : 'resume_audio');
                            setIsMuted(muted);
                            setStatus(available ? 'Hands-Free AEC Active' : 'Microphone unavailable');
                            if (!available) addMessage('System', 'Microphone signal is unavailable. Unmute the microphone in Windows or with your keyboard mic key, and check the input device.');
                        },
                        onError: message => {
                            // Only an actual audio device / Chromium exception
                            // invalidates AEC. Playback buffering must NOT mute
                            // the session or flood the backend with device errors.
                            socket.emit('browser_audio_error');
                            setIsMuted(true);
                            addMessage('System', message);
                        },
                        onWarning: message => {
                            // Nonfatal queue congestion: keep microphone and
                            // speaker graph operational for hands-free turns.
                            addMessage('System', message);
                        }
                    });
                    audioBridgeRef.current = bridge;
                    const deviceId = localStorage.getItem('selectedMicId') || '';
                    const outputId = localStorage.getItem('selectedSpeakerId') || '';
                    bridge.start({deviceId, outputId}).then(() => {
                        if (audioBridgeRef.current !== bridge) return;
                        const available = bridge.isCaptureAvailable();
                        const muted = userMutedRef.current || !available;
                        bridge.setMuted(muted);
                        socket.emit('browser_audio_ready', {muted});
                        setIsMuted(muted);
                        setStatus(available ? 'Hands-Free AEC Active' : 'Microphone unavailable');
                        if (!available) addMessage('System', 'Microphone signal is unavailable. Unmute the microphone in Windows or with your keyboard mic key, and check the input device.');
                    }).catch(err => {
                        if (audioBridgeRef.current !== bridge) return;
                        bridge.stop();
                        audioBridgeRef.current = null;
                        socket.emit('browser_audio_error');
                        setIsMuted(true);
                        addMessage('System',
                            'Hands-free echo cancellation unavailable: ' + String(err?.message || 'audio failure') +
                            '. No unprocessed microphone audio was sent to Gemini.');
                    });
                }
            }
            else if (info.state === 'connecting') setStatus(aiProviderRef.current === 'groq' ? 'Starting Groq Voice' : 'Connecting to Gemini Live');
            else if (info.state === 'setup_required') setStatus('Gemini Setup Required');
            else if (info.state === 'error') {
                setStatus(aiProviderRef.current === 'groq' ? 'Groq Voice Error' : 'Gemini Live Error');
                audioBridgeRef.current?.stop();
                audioBridgeRef.current = null;
            }
            else if (info.state === 'idle' || info.state === 'disconnected') setStatus('SPARK Core Idle');
            else if (info.state === 'audio_error') setStatus('Microphone Error');
            if (['setup_required','error','audio_error'].includes(info.state)) activationPendingRef.current = false;
            if (['setup_required','error','audio_error'].includes(info.state) && info.message !== lastLiveNoticeRef.current) {
                lastLiveNoticeRef.current = info.message;
                addMessage('System', info.message);
            }
        });
        socket.on('browser_tts', (payload) => {
            if (aiProviderRef.current !== 'groq' || typeof payload?.text !== 'string') return;
            const bridge = audioBridgeRef.current;
            // Browser's Windows voice is independent from Groq speech quota.
            // Keep the microphone gated during synthesis: Web Speech does not
            // use the WebAudio speaker reference used for Chromium AEC.
            const synth = window.speechSynthesis;
            const Utterance = window.SpeechSynthesisUtterance;
            windowsSpeechRef.current?.stop();
            const speechOptions = {
                bridge,
                isUserMuted: () => userMutedRef.current,
                onComplete: failed => socket.emit('browser_speech_done', {error: failed}),
                onError: message => addMessage('System', message)
            };
            const useVoiceStudio = new URLSearchParams(window.location.search)
                .get('sparkVoiceProvider') === 'voicestudio';
            let speaker;
            if (useVoiceStudio) {
                // The Electron main process enforces cockpit identity, a local
                // host and the SPARK_VOICE_PROVIDER opt-in. The renderer holds
                // no bearer key and never directly fetches VoiceStudio.
                const ipc = getIpcRenderer();
                speaker = new VoiceStudioSpeech({
                    ...speechOptions,
                    render: ipc?.invoke ? text => ipc.invoke('spark:voicestudio:render', text) : undefined
                });
            } else {
                speaker = new WindowsSpeech({synth, Utterance, ...speechOptions});
            }
            windowsSpeechRef.current = speaker;
            speaker.speak(payload.text);
        });
        socket.on('audio_transport_status', data => {
            if (!data?.ready) {
                audioBridgeRef.current?.setMuted(true);
                setIsMuted(true);
                if (data?.message) addMessage('System', data.message);
            }
        });
        // Only a bounded amplitude value is sent from the backend, never PCM.
        // The backend owns actual microphone safety. The UI never guesses
        // when the acoustic gate is ready after SPARK speaks.
        socket.on('mic_safety', (data) => {
            if (!data || typeof data.muted !== 'boolean') return;
            setIsMuted(Boolean(data.muted));
            if (data.reason === 'await_user_rearm') {
                addMessage('System', data.message || 'Tap the microphone after SPARK finishes speaking.');
            }
            if (data.reason === 'wait_for_speaker') {
                addMessage('System', data.message || 'SPARK is still speaking.');
            }
        });
        socket.on('audio_level', (data) => {
            const level = Math.max(0, Math.min(255, Number(data?.value) || 0));
            setAiAudioData(new Array(64).fill(level));
        });
        socket.on('auth_status', (data) => {
            console.log("Auth Status:", data);
            setIsAuthenticated(data.authenticated);
            if (data.authenticated) {
                // If authenticated, hide lock screen with animation (handled by component if visible)
                // But simpler: just hide it
                // Actually, wait for animation if it WAS visible.
                // For now, let's just assume if authenticated -> hide
                // But we want the component to invoke onAnimationComplete.
                // If we are starting up (and face auth disabled), we want it FALSE immediately.
                if (!isLockScreenVisible) {
                    // Do nothing, already hidden
                }
            } else {
                // If NOT authenticated, show lock screen
                setIsLockScreenVisible(true);
            }
        });

        socket.on('settings', (settings) => {
            console.log("[Settings] Received:", settings);
            if (settings && typeof settings.face_auth_enabled !== 'undefined') {
                setFaceAuthEnabled(settings.face_auth_enabled);
                localStorage.setItem('face_auth_enabled', settings.face_auth_enabled);
            }
            if (typeof settings.camera_flipped !== 'undefined') {
                console.log("[Settings] Camera flip set to:", settings.camera_flipped);
                setIsCameraFlipped(settings.camera_flipped);
            }
        });
        socket.on('error', (data) => {
            console.error("Socket Error:", data);
            addMessage('System', `Error: ${data.msg}`);
        });
        socket.on('cad_data', (data) => {
            recordToolActivity('CAD', 'Model data received');
            console.log("Received CAD Data:", data);
            setCadData(data);
            setCadThoughts(''); // Clear thoughts when generation complete
            setShowCadWindow(true); // Open window when data arrives
            // Auto-show the window if it's hidden, clamped to viewport
            if (!elementPositions.cad) {
                const size = { w: 400, h: 400 };
                const clamped = clampToViewport({ x: window.innerWidth / 2 + 150, y: window.innerHeight / 2 }, size);
                setElementPositions(prev => ({
                    ...prev,
                    cad: clamped
                }));
            }
        });
        socket.on('cad_status', (data) => {
            const cadStages = {generating:'Generating model', retrying:'Retrying generation', failed:'Generation failed'};
            if (cadStages[data.status]) recordToolActivity('CAD', cadStages[data.status]);
            // Extract retry info from extended payload
            if (data.attempt) {
                setCadRetryInfo({
                    attempt: data.attempt,
                    maxAttempts: data.max_attempts || 3,
                    error: data.error
                });
            }
            if (data.status === 'generating' || data.status === 'retrying') {
                setCadData({ format: 'loading' });
                setShowCadWindow(true);
                if (data.status === 'generating' && data.attempt === 1) {
                    setCadThoughts(''); // Clear previous thoughts for new generation
                }
                // Auto-show the window, clamped to viewport
                if (!elementPositions.cad) {
                    const size = { w: 400, h: 400 };
                    const clamped = clampToViewport({ x: window.innerWidth / 2 + 150, y: window.innerHeight / 2 }, size);
                    setElementPositions(prev => ({
                        ...prev,
                        cad: clamped
                    }));
                }
            } else if (data.status === 'failed') {
                // Keep loading state but show error
                setCadData({ format: 'loading' });
            }
        });
        socket.on('cad_thought', (data) => {
            // Append streaming thought text
            setCadThoughts(prev => prev + data.text);
        });
        socket.on('browser_frame', (data) => {
            setBrowserData(prev => ({
                image: data.image || prev.image,
                logs: [...prev.logs, data.log].filter(l => l).slice(-50) // Keep last 50 logs
            }));
            setShowBrowserWindow(true);
            // Auto-show browser window if hidden, clamped to viewport
            if (!elementPositions.browser) {
                const size = { w: 550, h: 380 };
                const clamped = clampToViewport({ x: window.innerWidth / 2 - 200, y: window.innerHeight / 2 }, size);
                setElementPositions(prev => ({
                    ...prev,
                    browser: clamped
                }));
            }
        });

        // Handle streaming transcription
        socket.on('transcription', (data) => {
            setMessages(prev => {
                const lastMsg = prev[prev.length - 1];

                // If the last message is from the same sender, append the chunk
                if (lastMsg && lastMsg.sender === data.sender) {
                    // Create a NEW object instead of mutating (prevents React StrictMode duplication)
                    return [
                        ...prev.slice(0, -1),
                        {
                            ...lastMsg,
                            text: lastMsg.text + data.text
                        }
                    ];
                } else {
                    // New message block
                    return [...prev, {
                        sender: data.sender,
                        text: data.text,
                        time: new Date().toLocaleTimeString()
                    }];
                }
            });
        });

        // Handle tool confirmation requests
        socket.on('web_sources', (payload) => {
            // Only provider grounding metadata from the owner-bound backend is
            // shown as sources. Generated voice text is never treated as a URL.
            const sources = Array.isArray(payload?.sources) ? payload.sources.slice(0, 5) : [];
            if (!sources.length) return;
            setMessages(prev => [...prev, {
                sender: 'Search Sources',
                text: 'Web sources returned for this response:',
                sources,
                time: new Date().toLocaleTimeString()
            }]);
        });
        socket.on('tool_confirmation_request', (data) => {
            console.log("Received Confirmation Request:", data);
            setConfirmationRequest(data);
        });
        socket.on('workspace_navigate', (data) => {
            const allowed = new Set([
                'Overview', 'Missions', 'Knowledge', 'Memory', 'Capabilities',
                'Skill forge', 'Repositories', 'Workbench', 'Agent skills',
                'Upgrade studio', 'Approvals', 'History', 'Connections'
            ]);
            if (!allowed.has(data?.screen)) return;
            setWorkspaceNavigation({screen: data.screen, requestedAt: Date.now()});
            setShowWorkspace(true);
        });
        socket.on('camera_sharing_status', (data) => {
            const enabled = data?.enabled === true && isVideoOnRef.current &&
                (aiProviderRef.current === 'gemini' ||
                    (aiProviderRef.current === 'groq' && groqVisionAvailableRef.current)) &&
                socket.connected;
            if (data?.enabled === true && !enabled && socket.connected) {
                // An approval arriving after the camera stopped must be revoked.
                socket.emit('set_camera_sharing', {enabled: false});
            }
            cameraShareRef.current = enabled;
            setIsCameraSharing(enabled);
        });

        // Handle Print Window Request (from CadWindow)
        socket.on('request_print_window', () => {
            setShowPrinterWindow(true);
            const size = { w: 380, h: 380 };
            const clamped = clampToViewport({ x: window.innerWidth / 2, y: window.innerHeight / 2 }, size);
            setElementPositions(prev => ({
                ...prev,
                printer: clamped
            }));
        });

        // Kasa Devices
        socket.on('kasa_devices', (devices) => {
            console.log("Kasa Devices:", devices);
            setKasaDevices(devices);
        });

        socket.on('kasa_update', (data) => {
            setKasaDevices(prev => prev.map(d => {
                if (d.ip === data.ip) {
                    // Update only fields that are not null/undefined
                    return {
                        ...d,
                        is_on: data.is_on !== null ? data.is_on : d.is_on,
                        brightness: data.brightness !== null ? data.brightness : d.brightness
                    };
                }
                return d;
            }));
        });

        socket.on('project_update', (data) => {
            console.log("Project Update:", data.project);
            setCurrentProject(data.project);
            addMessage('System', `Switched to project: ${data.project}`);
        });

        // Track printer count for toolbar display
        socket.on('printer_list', (list) => {
            console.log('[PRINTERS] Count:', list.length);
            setPrinterCount(list.length);
        });

        // Slicing progress for top toolbar
        socket.on('slicing_progress', (data) => {
            console.log('[SLICING] Progress:', data);
            setSlicingStatus({
                active: data.percent < 100,
                percent: data.percent,
                message: data.message
            });
        });

        // Print status for top toolbar - track active prints
        socket.on('print_status_update', (data) => {
            console.log('[PRINT STATUS]', data);
            // Only show in toolbar if actively printing
            if (data.state && data.state.toLowerCase().includes('print')) {
                setActivePrintStatus({
                    printer: data.printer,
                    progress_percent: data.progress_percent,
                    time_elapsed: data.time_elapsed,
                    state: data.state
                });
            } else if (data.state && (data.state.toLowerCase() === 'idle' || data.state.toLowerCase() === 'standby' || data.state.toLowerCase() === 'complete')) {
                // Clear if print finished or idle
                setActivePrintStatus(null);
            }
        });



        // Get All Media Devices (Microphones, Speakers, Webcams)
        navigator.mediaDevices.enumerateDevices().then(devs => {
            const audioInputs = devs.filter(d => d.kind === 'audioinput');
            const audioOutputs = devs.filter(d => d.kind === 'audiooutput');
            const videoInputs = devs.filter(d => d.kind === 'videoinput');

            setMicDevices(audioInputs);
            setSpeakerDevices(audioOutputs);
            setWebcamDevices(videoInputs);

            // Restore saved microphone or use first available
            const savedMicId = localStorage.getItem('selectedMicId');
            if (savedMicId && audioInputs.some(d => d.deviceId === savedMicId)) {
                setSelectedMicId(savedMicId);
            } else if (audioInputs.length > 0) {
                setSelectedMicId(audioInputs[0].deviceId);
            }

            // Restore saved speaker or use first available
            const savedSpeakerId = localStorage.getItem('selectedSpeakerId');
            if (savedSpeakerId && audioOutputs.some(d => d.deviceId === savedSpeakerId)) {
                setSelectedSpeakerId(savedSpeakerId);
            } else if (audioOutputs.length > 0) {
                setSelectedSpeakerId(audioOutputs[0].deviceId);
            }

            // Restore saved webcam or use first available
            const savedWebcamId = localStorage.getItem('selectedWebcamId');
            if (savedWebcamId && videoInputs.some(d => d.deviceId === savedWebcamId)) {
                setSelectedWebcamId(savedWebcamId);
            } else if (videoInputs.length > 0) {
                setSelectedWebcamId(videoInputs[0].deviceId);
            }
        });

        return () => {
            socket.off('connect');
            socket.off('disconnect');
            socket.off('status');
            socket.off('ai_status');
            socket.off('audio_transport_config');
            socket.off('spark_diagnostics');
            socket.off('audio_transport_status');
            socket.off('browser_tts');
            socket.off('mic_safety');
            socket.off('audio_level');
            socket.off('cad_data');
            socket.off('cad_thought');
            socket.off('cad_status');
            socket.off('browser_frame');
            socket.off('transcription');
            socket.off('web_sources');
            socket.off('tool_confirmation_request');
            socket.off('workspace_navigate');
            socket.off('camera_sharing_status');
            socket.off('kasa_devices');
            socket.off('printer_list');
            socket.off('slicing_progress');
            socket.off('print_status_update');
            socket.off('error');

            windowsSpeechRef.current?.stop();
            windowsSpeechRef.current = null;
            audioBridgeRef.current?.stop();
            audioBridgeRef.current = null;
            stopMicVisualizer();
            stopVideo();
        };
    }, []);

    // Load vision only when the owner enables gestures, never on app startup.
    const handConnectionsRef = useRef([]);
    useEffect(() => {
        if (!isHandTrackingEnabled) return undefined;
        let disposed = false;
        let landmarker;
        (async () => {
            try {
                const {FilesetResolver, HandLandmarker} = await import('@mediapipe/tasks-vision');
                if (disposed) return;
                const vision = await FilesetResolver.forVisionTasks(
                    'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.22-rc.20250304/wasm');
                if (disposed) return;
                landmarker = await HandLandmarker.createFromOptions(vision, {
                    baseOptions: {
                        modelAssetPath: new URL('./hand_landmarker.task', document.baseURI).href,
                        delegate: 'GPU'
                    },
                    runningMode: 'VIDEO', numHands: 1
                });
                if (disposed) { landmarker.close(); return; }
                handConnectionsRef.current = HandLandmarker.HAND_CONNECTIONS;
                handLandmarkerRef.current = landmarker;
                addMessage('System', 'Hand Tracking Ready');
            } catch (error) {
                if (!disposed) addMessage('System', `Hand Tracking Error: ${error.message}`);
            }
        })();
        return () => {
            disposed = true;
            if (handLandmarkerRef.current === landmarker) handLandmarkerRef.current = null;
            landmarker?.close();
        };
    }, [isHandTrackingEnabled]);

    // Initial check in case we are already connected (fix race condition)
    useEffect(() => {
        if (socket.connected) {
            setStatus('Connected');
            socket.emit('get_settings');
            socket.emit('get_audio_transport');
        }
    }, []);

    // The systems pane observes only existing local service health.
    // It never sends LLM requests or polls any paid external provider.
    useEffect(() => {
        if ((!showSystems && !showWorkspace) || !socketConnected) return undefined;
        socket.emit('get_diagnostics');
        const refresh = setInterval(() => socket.emit('get_diagnostics'), 10000);
        return () => clearInterval(refresh);
    }, [showSystems, showWorkspace, socketConnected]);

    // Persist device selections to localStorage when they change
    useEffect(() => {
        if (selectedMicId) {
            localStorage.setItem('selectedMicId', selectedMicId);
            console.log('[Settings] Saved microphone:', selectedMicId);
        }
    }, [selectedMicId]);

    useEffect(() => {
        if (selectedSpeakerId) {
            localStorage.setItem('selectedSpeakerId', selectedSpeakerId);
            console.log('[Settings] Saved speaker:', selectedSpeakerId);
        }
    }, [selectedSpeakerId]);

    useEffect(() => {
        if (selectedWebcamId) {
            localStorage.setItem('selectedWebcamId', selectedWebcamId);
            console.log('[Settings] Saved webcam:', selectedWebcamId);
        }
    }, [selectedWebcamId]);

    // Start/Stop Mic Visualizer
    useEffect(() => {
        if (audioTransport === 'native' && selectedMicId && !isMuted && isConnected && isAuthenticated) {
            startMicVisualizer(selectedMicId);
        } else {
            stopMicVisualizer();
        }
        return () => stopMicVisualizer();
    }, [selectedMicId, audioTransport, isMuted, isConnected, isAuthenticated]);

    const startMicVisualizer = async (deviceId) => {
        stopMicVisualizer();
        const generation=micVisualizerGenerationRef.current;
        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                audio: { deviceId: { exact: deviceId } }
            });
            if(generation!==micVisualizerGenerationRef.current){stream.getTracks().forEach(track=>track.stop());return;}

            audioContextRef.current = new (window.AudioContext || window.webkitAudioContext)();
            analyserRef.current = audioContextRef.current.createAnalyser();
            analyserRef.current.fftSize = 512;

            sourceRef.current = audioContextRef.current.createMediaStreamSource(stream);
            sourceRef.current.connect(analyserRef.current);

            // Keep the animation loop cheap, but limit React App rerenders to 10Hz.
            let lastMeterUpdate = 0;
            const updateMicData = () => {
                if (!analyserRef.current) return;
                const now = performance.now();
                if (now - lastMeterUpdate >= 100) {
                    const dataArray = new Uint8Array(analyserRef.current.frequencyBinCount);
                    analyserRef.current.getByteFrequencyData(dataArray);
                    setMicAudioData(Array.from(dataArray));
                    lastMeterUpdate = now;
                }
                animationFrameRef.current = requestAnimationFrame(updateMicData);
            };

            updateMicData();
        } catch (err) {
            console.error("Error accessing microphone:", err);
        }
    };

    const stopMicVisualizer = () => {
        micVisualizerGenerationRef.current++;
        if (animationFrameRef.current) cancelAnimationFrame(animationFrameRef.current);
        if (sourceRef.current) sourceRef.current.disconnect();
        sourceRef.current?.mediaStream?.getTracks().forEach(track=>track.stop());
        audioContextRef.current?.close()?.catch?.(()=>{});
        sourceRef.current=null;
        analyserRef.current=null;
        audioContextRef.current=null;
    };

    const startVideo = async () => {
        try {
            // Request 1080p resolution with selected webcam
            const constraints = {
                video: {
                    width: { ideal: 1920 },
                    height: { ideal: 1080 },
                    aspectRatio: 16 / 9
                }
            };

            // Use selected webcam if available
            if (selectedWebcamId) {
                constraints.video.deviceId = { exact: selectedWebcamId };
            }

            const stream = await navigator.mediaDevices.getUserMedia(constraints);
            if (videoRef.current) {
                videoRef.current.srcObject = stream;
                videoRef.current.play();
            }

            // Initialize the transmission canvas
            if (!transmissionCanvasRef.current) {
                transmissionCanvasRef.current = document.createElement('canvas');
                transmissionCanvasRef.current.width = 640;
                transmissionCanvasRef.current.height = 360;
                console.log("Initialized transmission canvas (640x360)");
            }

            setIsVideoOn(true);
            isVideoOnRef.current = true; // Update ref for loop
            cameraShareRef.current = false;
            setIsCameraSharing(false);

            console.log("Starting video loop with webcam:", selectedWebcamId || "default");
            requestAnimationFrame(predictWebcam);

        } catch (err) {
            console.error("Error accessing camera:", err);
            addMessage('System', 'Error accessing camera');
        }
    };

    const predictWebcam = () => {
        // Use ref for checking state to avoid closure staleness
        if (!videoRef.current || !canvasRef.current || !isVideoOnRef.current) {
            return;
        }

        // Check if video has valid dimensions to prevent MediaPipe crash
        if (videoRef.current.readyState < 2 || videoRef.current.videoWidth === 0 || videoRef.current.videoHeight === 0) {
            requestAnimationFrame(predictWebcam);
            return;
        }

        // 1. Draw Video to Local Display Canvas (Native Resolution)
        const ctx = canvasRef.current.getContext('2d');

        // Ensure canvas matches video dimensions
        if (canvasRef.current.width !== videoRef.current.videoWidth || canvasRef.current.height !== videoRef.current.videoHeight) {
            canvasRef.current.width = videoRef.current.videoWidth;
            canvasRef.current.height = videoRef.current.videoHeight;
        }

        ctx.drawImage(videoRef.current, 0, 0, canvasRef.current.width, canvasRef.current.height);

        // 2. Camera images are opt-in and rate-limited to one JPEG per second.
        // Video preview alone does not authorize streaming to the AI.
        if (isConnected && socketConnected && isVideoOnRef.current &&
            cameraShareRef.current &&
            (aiProviderRef.current === 'gemini' ||
                (aiProviderRef.current === 'groq' && groqVisionAvailableRef.current)) &&
            liveStateRef.current === 'connected') {
            const frameNow = performance.now();
            if (frameNow - lastSentCameraFrameRef.current >= 1000) {
                lastSentCameraFrameRef.current = frameNow;

                // Use dedicated transmission canvas for resizing
                const transCanvas = transmissionCanvasRef.current;
                if (transCanvas) {
                    const transCtx = transCanvas.getContext('2d');
                    // Draw resized image
                    transCtx.drawImage(videoRef.current, 0, 0, transCanvas.width, transCanvas.height);

                    // Convert resized image to blob
                    transCanvas.toBlob(async (blob) => {
                        if (!blob || !isVideoOnRef.current || !cameraShareRef.current || !socket.connected) return;
                        try {
                            const image = await blob.arrayBuffer();
                            if (isVideoOnRef.current && cameraShareRef.current && socket.connected &&
                                (aiProviderRef.current === 'gemini' ||
                                    (aiProviderRef.current === 'groq' && groqVisionAvailableRef.current))) {
                                socket.emit('video_frame', { image });
                            }
                        } catch {
                            addMessage('System', 'Unable to transmit webcam frame.');
                        }
                    }, 'image/jpeg', 0.6); // Slightly higher compression for speed
                }
            }
        }


        // 3. Hand Tracking
        let startTimeMs = performance.now();
        // Use Ref for toggle check
        if (isHandTrackingEnabledRef.current && handLandmarkerRef.current && videoRef.current.currentTime !== lastVideoTimeRef.current) {
            lastVideoTimeRef.current = videoRef.current.currentTime;
            const results = handLandmarkerRef.current.detectForVideo(videoRef.current, startTimeMs);

            // Log every 100 frames to confirm loop is running
            if (frameCountRef.current % 100 === 0) {
                console.log("Tracking loop running... Last result:", results.landmarks.length > 0 ? "Hand Found" : "No Hand");
            }

            if (results.landmarks && results.landmarks.length > 0) {
                const landmarks = results.landmarks[0];

                // Log on first detection
                if (cursorPos.x === 0 && cursorPos.y === 0) {
                    console.log("First hand detection!", landmarks);
                }

                // Index Finger Tip (8)
                const indexTip = landmarks[8];
                // Thumb Tip (4)
                const thumbTip = landmarks[4];

                // Map to Screen Coords with Sensitivity Scaling
                // Sensitivity: Map center 50% of camera to 100% of screen.
                const SENSITIVITY = cursorSensitivityRef.current;

                // Apply camera flip if enabled (horizontal mirror)
                const rawX = isCameraFlippedRef.current ? (1 - indexTip.x) : indexTip.x;

                // 1. Normalize and Scale X
                let normX = (rawX - 0.5) * SENSITIVITY + 0.5;
                // Clamp to [0, 1]
                normX = Math.max(0, Math.min(1, normX));

                // 2. Normalize and Scale Y
                let normY = (indexTip.y - 0.5) * SENSITIVITY + 0.5;
                normY = Math.max(0, Math.min(1, normY));

                const targetX = normX * window.innerWidth;
                const targetY = normY * window.innerHeight;

                // 1. Smoothing (Lerp)
                // Factor 0.2 = smooth but responsive. Lower = smoother/slower.
                const lerpFactor = 0.2;
                smoothedCursorPosRef.current.x = smoothedCursorPosRef.current.x + (targetX - smoothedCursorPosRef.current.x) * lerpFactor;
                smoothedCursorPosRef.current.y = smoothedCursorPosRef.current.y + (targetY - smoothedCursorPosRef.current.y) * lerpFactor;

                let finalX = smoothedCursorPosRef.current.x;
                let finalY = smoothedCursorPosRef.current.y;

                // 2. Snap-to-Button Logic
                const SNAP_THRESHOLD = 50; // Pixels to snap
                const UNSNAP_THRESHOLD = 100; // Pixels to unsnap (Hysteresis)

                if (snapStateRef.current.isSnapped) {
                    // Check if we should unsnap
                    const dist = Math.sqrt(
                        Math.pow(finalX - snapStateRef.current.snapPos.x, 2) +
                        Math.pow(finalY - snapStateRef.current.snapPos.y, 2)
                    );

                    if (dist > UNSNAP_THRESHOLD) {
                        // REMOVE HIGHLIGHT
                        if (snapStateRef.current.element) {
                            snapStateRef.current.element.classList.remove('snap-highlight');
                            snapStateRef.current.element.style.boxShadow = '';
                            snapStateRef.current.element.style.backgroundColor = '';
                            snapStateRef.current.element.style.borderColor = '';
                        }

                        snapStateRef.current = { isSnapped: false, element: null, snapPos: { x: 0, y: 0 } };
                    } else {
                        // Stay snapped
                        finalX = snapStateRef.current.snapPos.x;
                        finalY = snapStateRef.current.snapPos.y;
                    }
                } else {
                    // Check if we should snap
                    // Find all interactive elements
                    const targets = Array.from(document.querySelectorAll('button, input, select, .draggable'));
                    let closest = null;
                    let minDist = Infinity;

                    for (const el of targets) {
                        const rect = el.getBoundingClientRect();
                        const centerX = rect.left + rect.width / 2;
                        const centerY = rect.top + rect.height / 2;
                        const dist = Math.sqrt(Math.pow(finalX - centerX, 2) + Math.pow(finalY - centerY, 2));

                        if (dist < minDist) {
                            minDist = dist;
                            closest = { el, centerX, centerY };
                        }
                    }

                    if (closest && minDist < SNAP_THRESHOLD) {
                        snapStateRef.current = {
                            isSnapped: true,
                            element: closest.el,
                            snapPos: { x: closest.centerX, y: closest.centerY }
                        };
                        finalX = closest.centerX;
                        finalY = closest.centerY;

                        // SNAP HIGHLIGHT Logic
                        closest.el.classList.add('snap-highlight');
                        // Add some inline style for the glow if class isn't enough (using imperative for speed)
                        closest.el.style.boxShadow = '0 0 20px rgba(34, 211, 238, 0.6)';
                        closest.el.style.backgroundColor = 'rgba(6, 182, 212, 0.2)';
                        closest.el.style.borderColor = 'rgba(34, 211, 238, 1)';
                    }
                }

                // Update Cursor Loop
                setCursorPos({ x: finalX, y: finalY });

                // Trail Logic: Removed per user request

                // Pinch Detection (Distance between Index and Thumb)
                const distance = Math.sqrt(
                    Math.pow(indexTip.x - thumbTip.x, 2) + Math.pow(indexTip.y - thumbTip.y, 2)
                );

                const isPinchNow = distance < 0.05; // Threshold
                if (isPinchNow && !isPinching) {
                    // Click Triggered
                    console.log("Click triggered at", finalX, finalY);

                    // Ripple Effect: Removed per user request

                    const el = document.elementFromPoint(finalX, finalY);
                    if (el) {
                        // Find closest clickable element (button, input, etc.)
                        const clickable = el.closest('button, input, a, [role="button"]');
                        if (clickable && typeof clickable.click === 'function') {
                            clickable.click();
                        } else if (typeof el.click === 'function') {
                            el.click();
                        }
                    }
                }
                setIsPinching(isPinchNow);

                // Fist Detection for Gesture-Based Dragging (Popup Windows Only)
                // Detects if all fingers are folded (tips closer to wrist than MCPs)
                const isFingerFolded = (tipIdx, mcpIdx) => {
                    const tip = landmarks[tipIdx];
                    const mcp = landmarks[mcpIdx];
                    const wrist = landmarks[0];
                    const distTip = Math.sqrt(Math.pow(tip.x - wrist.x, 2) + Math.pow(tip.y - wrist.y, 2));
                    const distMcp = Math.sqrt(Math.pow(mcp.x - wrist.x, 2) + Math.pow(mcp.y - wrist.y, 2));
                    return distTip < distMcp; // Folded if tip is closer
                };

                const isFist = isFingerFolded(8, 5) && isFingerFolded(12, 9) && isFingerFolded(16, 13) && isFingerFolded(20, 17);

                // Get wrist position in screen coordinates (stable reference for fist gesture)
                const wrist = landmarks[0];
                const wristRawX = isCameraFlippedRef.current ? (1 - wrist.x) : wrist.x;
                const wristNormX = Math.max(0, Math.min(1, (wristRawX - 0.5) * SENSITIVITY + 0.5));
                const wristNormY = Math.max(0, Math.min(1, (wrist.y - 0.5) * SENSITIVITY + 0.5));
                const wristScreenX = wristNormX * window.innerWidth;
                const wristScreenY = wristNormY * window.innerHeight;

                if (isFist) {
                    if (!activeDragElementRef.current) {
                        // Only check popup windows (draggable elements)
                        const draggableElements = ['cad', 'browser', 'kasa', 'printer'];

                        for (const id of draggableElements) {
                            const el = document.getElementById(id);
                            if (el) {
                                const rect = el.getBoundingClientRect();
                                // Use the cursor position from before fist was made for hit detection
                                if (finalX >= rect.left && finalX <= rect.right && finalY >= rect.top && finalY <= rect.bottom) {
                                    activeDragElementRef.current = id;
                                    bringToFront(id);
                                    // Lock the initial wrist position when starting drag
                                    lastWristPosRef.current = { x: wristScreenX, y: wristScreenY };
                                    break;
                                }
                            }
                        }
                    }

                    if (activeDragElementRef.current) {
                        // Use WRIST movement (not index finger) for stable dragging
                        // The wrist doesn't move when making a fist
                        const dx = wristScreenX - lastWristPosRef.current.x;
                        const dy = wristScreenY - lastWristPosRef.current.y;

                        // Update position only if there's actual movement
                        if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5) {
                            updateElementPosition(activeDragElementRef.current, dx, dy);
                        }

                        // Update last wrist position
                        lastWristPosRef.current = { x: wristScreenX, y: wristScreenY };
                    }
                } else {
                    activeDragElementRef.current = null;
                }

                // Sync state for visual feedback (only on change)
                if (activeDragElementRef.current !== lastActiveDragElementRef.current) {
                    setActiveDragElement(activeDragElementRef.current);
                    lastActiveDragElementRef.current = activeDragElementRef.current;
                }

                lastCursorPosRef.current = { x: finalX, y: finalY };

                // Draw Skeleton
                drawSkeleton(ctx, landmarks);
            }

        }

        // 4. FPS Calculation
        const now = performance.now();
        frameCountRef.current++;
        if (now - lastFrameTimeRef.current >= 1000) {
            setFps(frameCountRef.current);
            frameCountRef.current = 0;
            lastFrameTimeRef.current = now;
        }

        if (isVideoOnRef.current) {
            requestAnimationFrame(predictWebcam);
        }
    };

    const drawSkeleton = (ctx, landmarks) => {
        ctx.strokeStyle = '#00FFFF';
        ctx.lineWidth = 2;

        // Connections
        const connections = handConnectionsRef.current;
        for (const connection of connections) {
            const start = landmarks[connection.start];
            const end = landmarks[connection.end];
            ctx.beginPath();
            ctx.moveTo(start.x * canvasRef.current.width, start.y * canvasRef.current.height);
            ctx.lineTo(end.x * canvasRef.current.width, end.y * canvasRef.current.height);
            ctx.stroke();
        }
    };

    const stopVideo = () => {
        if (cameraShareRef.current && socket.connected) {
            socket.emit('set_camera_sharing', {enabled: false});
        }
        cameraShareRef.current = false;
        setIsCameraSharing(false);
        if (videoRef.current && videoRef.current.srcObject) {
            videoRef.current.srcObject.getTracks().forEach(track => track.stop());
            videoRef.current.srcObject = null;
        }
        setIsVideoOn(false);
        isVideoOnRef.current = false; // Update ref
        setFps(0);
    };

    const toggleCameraSharing = () => {
        if (!isVideoOnRef.current || !socket.connected ||
            !(aiProviderRef.current === 'gemini' ||
                (aiProviderRef.current === 'groq' && groqVisionAvailableRef.current)) ||
            liveState.state !== 'connected') return;
        const requested = !cameraShareRef.current;
        // Server approval remains authoritative; never update the gate until acknowledged.
        socket.emit('set_camera_sharing', {enabled: requested});
    };

    const toggleVideo = () => {
        if (isVideoOn) {
            stopVideo();
        } else {
            startVideo();
        }
    };

    const addMessage = (sender, text) => {
        setMessages(prev => [...prev, {sender, text, time: new Date().toLocaleTimeString(), timestamp: Date.now()}]);
    };

    const togglePower = () => {
        if (isConnected) {
            windowsSpeechRef.current?.stop();
            windowsSpeechRef.current = null;
            audioBridgeRef.current?.stop();
            audioBridgeRef.current = null;
            socket.emit('stop_audio');
            setIsConnected(false);
            setIsMuted(true);
        } else {
            const index = micDevices.findIndex(d => d.deviceId === selectedMicId);
            socket.emit('start_audio', {
                workspace_token:socket.workspaceToken,
                transport: audioTransportRef.current,
                device_index: index >= 0 ? index : null,
                muted: audioTransportRef.current === 'browser_aec'
            });
            setIsConnected(true);
            setIsMuted(true); // Wait for the real browser AEC readiness event.
        }
    };

    const toggleMute = () => {
        if (!isConnected) return;
        if (audioTransportRef.current === 'browser_aec') {
            const bridge = audioBridgeRef.current;
            if (!bridge?.ready) {
                addMessage('System', 'Chromium echo cancellation is not ready.');
                return;
            }
            if (!bridge.isCaptureAvailable()) {
                setIsMuted(true);
                addMessage('System', 'Microphone signal is unavailable. Unmute the microphone in Windows or with your keyboard mic key, and check the input device.');
                return;
            }
            const newMuted = !isMuted;
            userMutedRef.current = newMuted;
            bridge.setMuted(newMuted);
            socket.emit(newMuted ? 'pause_audio' : 'resume_audio');
            setIsMuted(newMuted);
            return;
        }
        if (isMuted) {
            socket.emit('resume_audio');
            setIsMuted(false);
        } else {
            socket.emit('pause_audio');
            setIsMuted(true);
        }
    };

    const copySystemsReport = async () => {
        try {
            await ipcRenderer.invoke('spark:copy-diagnostics', formatHealthReport(diagnostics));
            setSystemsNotice('Safe diagnostic report copied. No API keys or chat text included.');
        } catch (_) {
            setSystemsNotice('Unable to copy diagnostics.');
        }
    };

    const saveSessionTranscript = async () => {
        try {
            const content = formatTranscript(messages);
            const result = await ipcRenderer.invoke('spark:save-transcript', content);
            setSystemsNotice(result?.saved ? 'Session transcript saved to the chosen file.' :
                'File save cancelled. Nothing was written.');
        } catch (_) {
            setSystemsNotice('Could not save transcript. Check folder permissions.');
        }
    };

    // Ctrl+Shift+M is a deliberate shortcut, not a wake-word listener
    // or another audio capture engine.
    useEffect(() => {
        const onKeyDown = (event) => {
            if (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === 'm') {
                event.preventDefault();
                toggleMute();
            }
        };
        window.addEventListener('keydown', onKeyDown);
        return () => window.removeEventListener('keydown', onKeyDown);
    }, [isConnected, isMuted]);

    const handleSend = (event) => {
        event.preventDefault();
        if (inputValue.trim()) {
            socket.emit('user_input', { text: inputValue });
            addMessage('You', inputValue);
            setInputValue('');
        }
    };

    const [isMiniBot, setIsMiniBot] = useState(false);
    const toggleMiniBot = (nextState) => {
        const next = typeof nextState === 'boolean' ? nextState : !isMiniBot;
        setIsMiniBot(next);
        ipcRenderer?.send('window-minibot', next);
    };
    const handleMinimize = () => toggleMiniBot(true);
    const handleTaskbarMinimize = () => ipcRenderer?.send('window-minimize');
    const handleMaximize = () => ipcRenderer?.send('window-maximize');

    // Close Application - memory is now actively saved to project, no prompt needed
    const handleCloseRequest = () => {
        // Emit shutdown signal to backend for graceful shutdown
        // Use volatile emit with timeout fallback to ensure window closes even if server is unresponsive
        const closeWindow = () => ipcRenderer.send('window-close');

        if (socket.connected) {
            console.log('[APP] Sending shutdown signal to backend...');
            socket.emit('shutdown', {}, (ack) => {
                // This callback may not be called if server uses os._exit
                console.log('[APP] Shutdown acknowledged');
                closeWindow();
            });
            // Fallback: close after 500ms if ack doesn't come back
            setTimeout(closeWindow, 500);
        } else {
            // Socket not connected, just close
            closeWindow();
        }
    };

    const handleFileUpload = (e) => {
        const file = e.target.files[0];
        if (!file) return;

        const reader = new FileReader();
        reader.onload = (event) => {
            try {
                const textContent = event.target.result;
                // Just send the text content directly
                if (typeof textContent === 'string' && textContent.length > 0) {
                    socket.emit('upload_memory', { memory: textContent });
                    addMessage('System', 'Uploading memory...');
                } else {
                    addMessage('System', 'Empty or invalid memory file');
                }
            } catch (err) {
                console.error("Error reading file:", err);
                addMessage('System', 'Error reading memory file');
            }
        };
        reader.readAsText(file);
    };

    // handleCancelClose removed - no longer using memory prompt

    const handleConfirmTool = () => {
        if (confirmationRequest) {
            socket.emit('confirm_tool', { id: confirmationRequest.id, confirmed: true });
            setConfirmationRequest(null);
        }
    };

    const handleDenyTool = () => {
        if (confirmationRequest) {
            socket.emit('confirm_tool', { id: confirmationRequest.id, confirmed: false });
            setConfirmationRequest(null);
        }
    };

    // Updated Bounds Checking Logic
    const updateElementPosition = (id, dx, dy) => {
        setElementPositions(prev => {
            const currentPos = prev[id];
            const size = elementSizes[id] || { w: 100, h: 100 }; // Fallback
            let newX = currentPos.x + dx;
            let newY = currentPos.y + dy;

            // Bounds Logic
            // Depends on anchor point.
            // Visualizer, Tools, Cad, Browser, Kasa: translate(-50%, -50%) -> Center Anchor
            // Chat: translate(-50%, 0) -> Top-Center Anchor
            // Video: Top-Left Anchor (default div)

            const width = window.innerWidth;
            const height = window.innerHeight;
            const margin = 0; // Strict bounds

            if (id === 'chat') {
                // Anchor: Top-Center (x is center, y is top)
                // X Bounds: size.w/2 <= x <= width - size.w/2
                newX = Math.max(size.w / 2 + margin, Math.min(width - size.w / 2 - margin, newX));
                // Y Bounds: 0 <= y <= height - size.h
                newY = Math.max(margin, Math.min(height - size.h - margin, newY));

            } else if (id === 'video') {
                // Anchor: Top-Left
                newX = Math.max(margin, Math.min(width - size.w - margin, newX));
                newY = Math.max(margin, Math.min(height - size.h - margin, newY));

            } else {
                // Anchor: Center
                newX = Math.max(size.w / 2 + margin, Math.min(width - size.w / 2 - margin, newX));
                newY = Math.max(size.h / 2 + margin, Math.min(height - size.h / 2 - margin, newY));
            }

            return {
                ...prev,
                [id]: {
                    x: newX,
                    y: newY
                }
            };
        });
    };

    // --- MOUSE DRAG HANDLERS ---
    const handleMouseDown = (e, id) => {
        console.log(`[MouseDrag] MouseDown on ${id}`, { target: e.target.tagName });

        // Fixed elements that should never be draggable (even in modular mode)
        const fixedElements = ['visualizer', 'chat', 'video', 'tools'];
        if (fixedElements.includes(id)) {
            console.log(`[MouseDrag] ${id} is a fixed element, not draggable`);
            return;
        }

        // Bring clicked element to front (z-index)
        bringToFront(id);

        // Prevent dragging if interacting with inputs, buttons, or canvas (for 3D controls)
        const tagName = e.target.tagName.toLowerCase();
        if (tagName === 'input' || tagName === 'button' || tagName === 'textarea' || tagName === 'canvas' || e.target.closest('button')) {
            console.log("[MouseDrag] Interaction blocked by interactive element");
            return;
        }

        // Check if clicking on a drag handle section (data-drag-handle attribute)
        const isDragHandle = e.target.closest('[data-drag-handle]');
        if (!isDragHandle && !isModularModeRef.current) {
            // If not clicking a drag handle and modular mode is off, don't drag
            // This allows popup windows to have dedicated drag areas
            console.log("[MouseDrag] Not a drag handle and modular mode off");
            return;
        }

        const elPos = elementPositions[id];
        if (!elPos) return;

        // Calculate offset based on anchor point
        // Most are Center Anchored (x, y is center)
        // Chat is Top-Center Anchored (x is center, y is top)
        // Video is Top-Left Anchored (x is left, y is top)

        // We want: MousePos = ElementPos + Offset
        // So: Offset = MousePos - ElementPos
        dragOffsetRef.current = {
            x: e.clientX - elPos.x,
            y: e.clientY - elPos.y
        };

        setActiveDragElement(id);
        activeDragElementRef.current = id;
        isDraggingRef.current = true;

        window.addEventListener('mousemove', handleMouseDrag);
        window.addEventListener('mouseup', handleMouseUp);
    };

    const handleMouseDrag = (e) => {
        if (!isDraggingRef.current || !activeDragElementRef.current) return;

        const id = activeDragElementRef.current;
        const currentPos = elementPositionsRef.current[id];
        if (!currentPos) return;

        // Target Position = MousePos - Offset
        // But we want delta for updateElementPosition??
        // actually updateElementPosition takes dx, dy.
        // Let's just set the position directly or calculate delta.
        // Since updateElementPosition has bounds logic, let's use it, but we need delta from PREVIOUS position?
        // OR we can refactor updateElementPosition to take absolute.
        // Let's stick to calculating new position and manually updating state with bounds logic inside a setter.

        // Actually, updateElementPosition uses setElementPositions(prev => ...).
        // Let's duplicate bounds logic for mouse drag to be precise or reuse.
        // reusing updateElementPosition requires calculating dx/dy from *current state* which might be lagging in the closure?
        // No, functional update is fine.

        // But for smooth mouse drag, absolute position is better.
        const rawNewX = e.clientX - dragOffsetRef.current.x;
        const rawNewY = e.clientY - dragOffsetRef.current.y;

        setElementPositions(prev => {
            const size = elementSizes[id] || { w: 100, h: 100 }; // Fallback
            let newX = rawNewX;
            let newY = rawNewY;

            const width = window.innerWidth;
            const height = window.innerHeight;
            const margin = 0;

            if (id === 'chat') {
                newX = Math.max(size.w / 2 + margin, Math.min(width - size.w / 2 - margin, newX));
                newY = Math.max(margin, Math.min(height - size.h - margin, newY));
            } else if (id === 'video') {
                newX = Math.max(margin, Math.min(width - size.w - margin, newX));
                newY = Math.max(margin, Math.min(height - size.h - margin, newY));
            } else {
                newX = Math.max(size.w / 2 + margin, Math.min(width - size.w / 2 - margin, newX));
                newY = Math.max(size.h / 2 + margin, Math.min(height - size.h / 2 - margin, newY));
            }

            return {
                ...prev,
                [id]: { x: newX, y: newY }
            };
        });
    };

    const handleMouseUp = () => {
        isDraggingRef.current = false;
        setActiveDragElement(null);
        activeDragElementRef.current = null;
        window.removeEventListener('mousemove', handleMouseDrag);
        window.removeEventListener('mouseup', handleMouseUp);
    };

    // Calculate Average Audio Amplitude for Background Pulse
    const audioAmp = aiAudioData.reduce((a, b) => a + b, 0) / aiAudioData.length / 255;

    const toggleKasaWindow = () => {
        if (!showKasaWindow) {
            // Maybe trigger discover instantly?
            if (kasaDevices.length === 0) socket.emit('discover_kasa');
        }
        setShowKasaWindow(!showKasaWindow);
    };

    const togglePrinterWindow = () => {
        setShowPrinterWindow(!showPrinterWindow);
    };



    const activateSparkCore = () => {
        setShowExperiences(false);
        if (!socketConnected) {
            addMessage('System', 'SPARK Core backend is offline. Restart SPARK before activating voice.');
            return;
        }
        if (liveState.state === 'setup_required') {
            addMessage('System', liveState.message);
            return;
        }
        activationPendingRef.current = liveState.state !== 'connected';
        hasAutoConnectedRef.current = true;
        setVoiceRequested(true);
        setIsConnected(true);
        // Do not claim the microphone is live until the provider handshake succeeds.
        // ai_status.connected resumes microphone only after an explicit activation request.
        if (liveState.state === 'connected') {
            if (audioTransportRef.current !== 'browser_aec') {
                socket.emit('resume_audio');
            }
            setStatus('Gemini Live Connected');
        } else {
            const mic = micDevices.find(d => d.deviceId === selectedMicId);
            socket.emit('start_audio', {
                workspace_token:socket.workspaceToken,
                device_name: mic?.label || null,
                muted: audioTransportRef.current === 'browser_aec',
                transport: audioTransportRef.current
            });
            setStatus('Connecting to Gemini Live');
        }
    };

    const openExperience = async (experience) => {
        if(experienceBusy)return;
        setExperienceBusy(experience);
        const experienceLabel = {holo:'HOLO 3D + Hands',brain:'3D Brain Graph',obsidian:'Obsidian',graphify:'Graphify',graphiti:'Graphiti',hermes:'Hermes',whatsapp:'WhatsApp'}[experience] || 'workspace';
        setExperienceMessage('Opening '+experienceLabel+'…');
        if (experience === 'holo' || experience === 'brain') {
            try {
                const res = await ipcRenderer?.invoke('spark:spatial-launch', experience);
                setExperienceMessage(res?.reused ? `${experienceLabel} focused.` : `${experienceLabel} opened in a spatial window.`);
            } catch (error) {
                setExperienceMessage(String(error?.message || `Could not launch ${experienceLabel}.`));
            } finally {
                setExperienceBusy('');
            }
            return;
        }
        try {
            const result=await ipcRenderer.invoke('spark:open-experience',experience);
            setExperienceMessage(result.reused?'Existing experience focused.':'Experience opened. Its original controls are now available.');
        } catch (error) {
            setExperienceMessage(String(error?.message||'Experience launch failed. Run npm run setup:experiences and check Python installation.'));
        } finally {setExperienceBusy('');}
    };

    const launchArHud = () => {
        ipcRenderer?.send('window-fullscreen');
        setIsHandTrackingEnabled(true);
        setShowWorkspace(false);
        setVoiceRequested(true);
    };

    return (
        <div className={`spark-cockpit ${showWorkspace ? 'command-mode' : 'voice-mode'} ${isModularMode ? 'modular-mode' : ''} h-screen w-screen text-cyan-100 overflow-hidden flex flex-col relative selection:bg-amber-700 selection:text-white`}>

            <AntigravityBackdrop />
            <EvolutionActivity socket={socket}/>

            {isMiniBot && (
                <div
                    role="region"
                    aria-label="SPARK Floating Glass Bot"
                    style={{
                        position: 'fixed',
                        inset: 0,
                        zIndex: 9999,
                        WebkitAppRegion: 'drag',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        gap: 12,
                        padding: '12px 16px',
                        borderRadius: 22,
                        background:
                            'linear-gradient(135deg, rgba(6, 24, 52, 0.84), rgba(2, 10, 26, 0.92))',
                        border: '1.5px solid rgba(56, 189, 248, 0.55)',
                        backdropFilter: 'blur(36px) saturate(190%)',
                        boxShadow:
                            '0 18px 48px rgba(0,0,0,0.75), inset 0 1px 1px rgba(186,230,253,0.35), 0 0 28px rgba(14,165,233,0.35)',
                    }}
                >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12, minWidth: 0 }}>
                        <div
                            style={{
                                width: 42,
                                height: 42,
                                borderRadius: '50%',
                                flexShrink: 0,
                                background:
                                    'radial-gradient(circle at 35% 35%, #7dd3fc, #0284c7 60%, #0f172a 100%)',
                                border: '1.5px solid rgba(186,230,253,0.75)',
                                boxShadow: isMuted
                                    ? '0 0 14px rgba(56,189,248,0.45)'
                                    : '0 0 26px rgba(52,211,153,0.85)',
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                fontSize: 10,
                                fontWeight: 800,
                                color: '#fff',
                                letterSpacing: '0.08em',
                            }}
                        >
                            AI
                        </div>
                        <div style={{ minWidth: 0 }}>
                            <div style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.16em', color: '#f8fafc' }}>
                                SPARK BOT
                            </div>
                            <div
                                style={{
                                    fontSize: 10.5,
                                    color: isMuted ? '#94a3b8' : '#34d399',
                                    whiteSpace: 'nowrap',
                                    overflow: 'hidden',
                                    textOverflow: 'ellipsis',
                                }}
                            >
                                {!socketConnected ? 'Core offline' : liveState.state !== 'connected' ? 'Voice standby' : isMuted ? 'Microphone muted' : 'Listening'}
                            </div>
                        </div>
                    </div>

                    <div style={{ WebkitAppRegion: 'no-drag', display: 'flex', alignItems: 'center', gap: 6 }}>
                        <button
                            type="button"
                            onClick={toggleMute}
                            title={isMuted ? 'Unmute Mic' : 'Mute Mic'}
                            style={{
                                padding: '7px 10px',
                                borderRadius: 12,
                                border: '1px solid rgba(56,189,248,0.45)',
                                background: isMuted ? 'rgba(15,23,42,0.7)' : 'rgba(16,185,129,0.25)',
                                color: isMuted ? '#bae6fd' : '#34d399',
                                fontSize: 11,
                                fontWeight: 700,
                                cursor: 'pointer',
                            }}
                        >
                            {isMuted ? 'MIC' : 'LIVE'}
                        </button>
                        <button
                            type="button"
                            onClick={() => toggleMiniBot(false)}
                            title="Expand full SPARK cockpit"
                            style={{
                                padding: '7px 10px',
                                borderRadius: 12,
                                border: '1px solid rgba(56,189,248,0.6)',
                                background: 'rgba(14,165,233,0.28)',
                                color: '#fff',
                                fontSize: 11,
                                fontWeight: 700,
                                cursor: 'pointer',
                            }}
                        >
                            EXPAND
                        </button>
                        <button
                            type="button"
                            onClick={handleTaskbarMinimize}
                            title="Hide to Windows Taskbar"
                            style={{
                                padding: '6px 8px',
                                borderRadius: 10,
                                border: '1px solid rgba(148,163,184,0.25)',
                                background: 'transparent',
                                color: '#94a3b8',
                                fontSize: 11,
                                cursor: 'pointer',
                            }}
                        >
                            _
                        </button>
                    </div>
                </div>
            )}
            {/* --- PREMIUM UI LAYER --- */}

            {/* --- PREMIUM UI LAYER --- */}

            {/* --- PREMIUM UI LAYER --- */}

            {/* Logic: Show AuthLock if we are NOT authenticated AND (Lock Screen is visible OR Auth is Enabled) 
                Actually, simpler: isLockScreenVisible is the source of truth for visibility.
                We set isLockScreenVisible = true via socket if auth is required.
             */}

            {isLockScreenVisible && (
                <AuthLock
                    socket={socket}
                    onAuthenticated={() => setIsAuthenticated(true)}
                    onAnimationComplete={() => setIsLockScreenVisible(false)}
                />
            )}

            {/* --- PREMIUM UI LAYER --- */}

            {/* Hand Cursor - Only show if tracking is enabled */}
            {isVideoOn && isHandTrackingEnabled && (
                <div
                    className={`fixed w-6 h-6 border-2 rounded-full pointer-events-none z-[100] transition-transform duration-75 ${isPinching ? 'bg-cyan-400 border-cyan-400 scale-75 shadow-[0_0_15px_rgba(34,211,238,0.8)]' : 'border-cyan-400 shadow-[0_0_10px_rgba(34,211,238,0.3)]'}`}
                    style={{
                        left: cursorPos.x,
                        top: cursorPos.y,
                        transform: 'translate(-50%, -50%)'
                    }}
                >
                    {/* Center Dot for precision */}
                    <div className="absolute top-1/2 left-1/2 w-1 h-1 bg-white rounded-full -translate-x-1/2 -translate-y-1/2" />
                </div>
            )}

            {/* Background Grid/Effects - ALIVE BACKGROUND (Fixed: Static opacity) */}
            <div
                className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,_var(--tw-gradient-stops))] from-gray-900 via-black to-black z-0 pointer-events-none"
                style={{ opacity: 0.6 }}
            ></div>
            <div className="absolute inset-0 spark-noise opacity-20 z-0 pointer-events-none mix-blend-overlay"></div>

            {/* Ambient Glow (Fixed: Static) */}
            <div
                className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-cyan-900/10 rounded-full blur-[120px] pointer-events-none"
            />

            {/* Top Bar (Draggable) */}
            <div className="spark-toolbar z-50 flex items-center justify-between p-2 border-b border-cyan-500/20 bg-black/40 backdrop-blur-md select-none sticky top-0" style={{ WebkitAppRegion: 'drag' }}>
                <div className="spark-brand flex items-center gap-3 pl-2">
                    <h1 className="text-lg font-semibold tracking-[0.22em] text-cyan-300">
                        SPARK
                    </h1>
                    {isModularMode && isVideoOn && (
                        <div className="text-[10px] text-green-400/80 border border-green-900/60 px-1.5 rounded">
                            {fps} fps
                        </div>
                    )}
                    {printerCount > 0 && (
                        <div className="flex items-center gap-1 text-[11px] text-green-400/90 px-2 py-0.5 rounded bg-green-500/10">
                            <Printer size={11} />
                            <span>{printerCount}</span>
                        </div>
                    )}
                    {kasaDevices.length > 0 && (
                        <div className="flex items-center gap-1 text-[11px] text-yellow-300/90 px-2 py-0.5 rounded bg-yellow-500/10">
                            <span>{kasaDevices.length} lights</span>
                        </div>
                    )}
                </div>

                {/* Top Visualizer (User Mic) */}
                <div className="spark-mic-strip flex-1 flex justify-center mx-4">
                    <TopAudioBar audioData={micAudioData} />
                </div>

                <div className="cockpit-navigation" style={{WebkitAppRegion:'no-drag'}}>
                    {isAuthenticated&&!isLockScreenVisible&&<button type="button" className="spark-launch-button"
                        onClick={()=>setShowCockpitNodes(true)}><Search size={14}/>Brain Nodes</button>}
                    <details className="cockpit-launcher"><summary>Command Deck <span>⌄</span></summary>
                <nav onClick={event=>{if(event.target.closest('button')) event.currentTarget.closest('details').open=false;}} aria-label="Spark navigation" className="spark-nav-actions flex flex-wrap items-center gap-1.5 pr-2" style={{ WebkitAppRegion: 'no-drag', maxWidth: 360 }}>
                    <button type="button" onClick={() => openExperience('holo')} className="flex items-center gap-1.5 rounded-lg border border-emerald-500/40 px-2.5 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-900/40">
                        <Hand size={14} /> HOLO 3D + Hands
                    </button>
                    <button type="button" onClick={() => openExperience('brain')} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        3D Brain Graph
                    </button>
                    <button type="button" onClick={launchArHud} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        AR HUD Fullscreen
                    </button>
                    <button type="button" onClick={() => openExperience('whatsapp')} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        WhatsApp Live
                    </button>
                    <button type="button" onClick={() => { setWorkspaceNavigation({ screen: 'Integrations', ts: Date.now() }); setShowWorkspace(true); }} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        Telegram Bot
                    </button>
                    <button type="button" onClick={() => openExperience('obsidian')} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        Obsidian Vault
                    </button>
                    <button
                        type="button"
                        onClick={()=>setShowExperiences(open=>!open)}
                        aria-expanded={showExperiences}
                        aria-controls="spark-experience-panel"
                        className="spark-launch-button"
                        title="Apps and integrations"
                    >
                        <Hand size={14} /> VAOS / VYNDI / VEDM
                    </button>
                    <button type="button"
                        onClick={() => {
                            setShowPhoneWatch(v => !v);
                            setShowSystems(false);
                            setShowSettings(false);
                        }}
                        aria-expanded={showPhoneWatch}
                        aria-controls="spark-phone-watch-panel"
                        className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40"
                        title="Phone & watch activity">
                        <Activity size={14}/> PHONE / WATCH
                    </button>
                    <button type="button"
                        onClick={() => {
                            setShowSystems(open => !open);
                            setShowSettings(false);
                            setSystemsNotice('');
                        }}
                        aria-expanded={showSystems}
                        aria-controls="spark-systems-panel"
                        className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40"
                        title="System status and export">
                        <Activity size={14}/> Systems
                    </button>
                    <button type="button" onClick={() => {
                            setShowReaAudit(v => !v);
                            setShowSystems(false);
                            setShowPhoneWatch(false);
                            setShowSettings(false);
                        }}
                        aria-expanded={showReaAudit}
                        aria-controls="spark-rea-audit-panel"
                        className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40"
                        title="Saved local reports">
                        <Search size={14}/> REA AUDIT
                    </button>
                    <button type="button"
                        onClick={() => {
                            setShowFocus(open=>!open);
                            setShowSystems(false);
                            setShowReaAudit(false);
                            setShowPhoneWatch(false);
                            setShowSettings(false);
                        }}
                        aria-expanded={showFocus}
                        aria-controls="spark-focus-panel"
                        className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40"
                        title="Focus timer">
                        <Timer size={14}/> FOCUS
                    </button>
                    <button type="button" onClick={() => setIsHandTrackingEnabled(v => !v)} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        Hand Tracking {isHandTrackingEnabled ? 'ON' : 'OFF'}
                    </button>
                    <button type="button" onClick={() => setShowCadWindow(v => !v)} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        3D CAD
                    </button>
                    <button type="button" onClick={() => { if (!showBrowserWindow) setBrowserData({ image: null, logs: [] }); setShowBrowserWindow(v => !v); }} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        Browser
                    </button>
                    <button type="button" onClick={toggleKasaWindow} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        Smart Lights
                    </button>
                    <button type="button" onClick={togglePrinterWindow} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        3D Printers
                    </button>
                    <button type="button" onClick={() => setShowSettings(v => !v)} className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-2.5 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40">
                        Settings
                    </button>
                </nav>                    </details>
                    <button type="button"
                        onClick={() => {
                            setShowWorkspace(open=>!open);
                            setShowSystems(false);
                            setShowReaAudit(false);
                            setShowPhoneWatch(false);
                            setShowFocus(false);
                        }}
                        aria-expanded={showWorkspace}
                        aria-controls="spark-workspace-panel"
                        className="flex items-center gap-1.5 rounded-lg border border-cyan-700/50 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-900/40"
                        title="Workspace and knowledge">
                        <Layout size={14}/> DASHBOARD
                    </button>                </div>
                <div className="spark-window-actions flex items-center gap-2" style={{WebkitAppRegion:'no-drag'}}>
                    {/* Live Clock */}
                    <div className="flex items-center gap-1.5 text-[11px] text-cyan-300/70 font-mono px-2">
                        <Clock size={12} className="text-cyan-500/50" />
                        <span>{currentTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                    </div>
                    <button aria-label="Minimize Spark" onClick={handleMinimize} className="p-1 hover:bg-cyan-900/50 rounded text-cyan-500 transition-colors">
                        <Minus size={18} />
                    </button>
                    <button aria-label="Maximize or restore Spark" onClick={handleMaximize} className="p-1 hover:bg-cyan-900/50 rounded text-cyan-500 transition-colors">
                        <div className="w-[14px] h-[14px] border-2 border-current rounded-[2px]" />
                    </button>
                    <button aria-label="Close Spark" onClick={handleCloseRequest} className="p-1 hover:bg-red-900/50 rounded text-red-500 transition-colors">
                        <X size={18} />
                    </button>
                </div>
            </div>

            <div id="spark-focus-panel" style={{WebkitAppRegion:'no-drag'}}>
                <FocusPanel visible={showFocus} onClose={() => setShowFocus(false)} />
            </div>

            {showWorkspace && <CommandCenter socket={socket} connected={socketConnected}
                brainGraph={brainGraph} brainError={brainError} startupVoice={startupVoice}
                liveState={liveState} diagnostics={diagnostics} project={currentProject}
                requestedNavigation={workspaceNavigation}
                messages={messages} muted={isMuted}
                sessionControls={{
                    inputValue, setInputValue, handleSend, activity: toolActivity, confirmationRequest,
                    onOpenSource: url => ipcRenderer?.invoke('spark:open-grounding-source', url)
                        .catch(() => addMessage('System', 'Unable to open source in default browser.')),
                    micSignal: isMuted ? 0 : micAudioData.reduce((sum, value) => sum + value, 0) / (255 * Math.max(1, micAudioData.length)),
                    startVoice: activateSparkCore,
                    powered: isConnected, onPower: togglePower,
                    cameraActive: isVideoOn, onCamera: toggleVideo,
                    onMic: toggleMute, sessionReady: liveState.state === 'connected',
                }}
                onCockpit={() => {setShowWorkspace(false);setVoiceRequested(true);}}
                onArHud={launchArHud}
                onSettings={() => setShowSettings(true)} onExperiences={() => setShowExperiences(true)}
                onMiniBot={() => toggleMiniBot(true)}
                onOpenExperience={openExperience}
                onOpenPortal={(req) => ipcRenderer?.invoke('spark:jarvis', req)}
                onUtility={name => {
                    if (name === 'CAD') setShowCadWindow(true);
                    if (name === 'Browser') setShowBrowserWindow(true);
                    if (name === 'Systems') setShowSystems(true);
                    if(name === 'Focus timer') setShowFocus(true); if(name === 'Phone / watch') setShowPhoneWatch(true); if(name === 'REA audit') setShowReaAudit(true);}}
                onRefresh={() => socket.emit('get_diagnostics')}/>}
            {confirmationRequest && isAuthenticated && !isLockScreenVisible && createPortal(
                <ConfirmationPopup request={confirmationRequest} onConfirm={handleConfirmTool} onDeny={handleDenyTool}/>,
                document.body
            )}
            <ReaWorkflowBridge socket={socket}/>
            <ReminderToast socket={socket} project={currentProject}
                enabled={isConnected && isAuthenticated && liveState.state === 'connected'} />

            {showReaAudit && (
                <div id="spark-rea-audit-panel" style={{WebkitAppRegion:'no-drag'}}>
                    <ReaAuditPanel ipcRenderer={ipcRenderer}
                        onClose={() => setShowReaAudit(false)} />
                </div>
            )}

            {showPhoneWatch && (
                <div id="spark-phone-watch-panel" style={{WebkitAppRegion:'no-drag'}}>
                    <HealthConnectPanel onClose={() => setShowPhoneWatch(false)} />
                </div>
            )}

            {showSystems && (
                <div id="spark-systems-panel" style={{WebkitAppRegion:'no-drag'}}>
                    <SystemCenter
                        diagnostics={diagnostics}
                        socketConnected={socketConnected}
                        muted={isMuted}
                        transcriptCount={messages.length}
                        onClose={() => setShowSystems(false)}
                        onRefresh={() => { socket.emit('get_diagnostics'); setSystemsNotice('Health refresh requested.'); }}
                        onCopyReport={copySystemsReport}
                        onSaveTranscript={saveSessionTranscript}
                        notice={systemsNotice}
                    />
                </div>
            )}

            {showSettings && createPortal(
                    <SettingsWindow
                        socket={socket}
                        micDevices={micDevices}
                        speakerDevices={speakerDevices}
                        webcamDevices={webcamDevices}
                        selectedMicId={selectedMicId}
                        setSelectedMicId={setSelectedMicId}
                        selectedSpeakerId={selectedSpeakerId}
                        setSelectedSpeakerId={setSelectedSpeakerId}
                        selectedWebcamId={selectedWebcamId}
                        setSelectedWebcamId={setSelectedWebcamId}
                        cursorSensitivity={cursorSensitivity}
                        setCursorSensitivity={setCursorSensitivity}
                        isCameraFlipped={isCameraFlipped}
                        setIsCameraFlipped={setIsCameraFlipped}
                        handleFileUpload={handleFileUpload}
                        onClose={() => setShowSettings(false)}
                    />, document.body
                )}

            {showSparkData&&<SparkRecordsPanel onClose={()=>setShowSparkData(false)} loadRecords={loadLocalRecords}/>}
            {showCockpitNodes&&isAuthenticated&&!isLockScreenVisible&&createPortal(
                <CockpitNodes load={loadCockpitNodes} onClose={()=>setShowCockpitNodes(false)}/>, document.body)}
            {showExperiences && createPortal(
                <section id="spark-experience-panel" className="spark-experience-panel" role="region" aria-label="SPARK experiences" style={{WebkitAppRegion:'no-drag'}}>
                    <div className="spark-panel-heading">
                        <div>
                            <span className="spark-eyebrow">EXPERIENCE HUB</span>
                            <h2>Spatial &amp; Enterprise Deck</h2>
                        </div>
                        <button type="button" aria-label="Close experience deck" className="spark-close" onClick={()=>setShowExperiences(false)}><X size={16}/></button>
                    </div>
                    <div className="spark-bento-group">
                        <span className="spark-bento-label">Spatial 3D &amp; Local Knowledge</span>
                        <div className="spark-experience-cards">
                            <button type="button" className="spark-experience-card spark-core" disabled={Boolean(experienceBusy)} onClick={() => openExperience('holo')}>
                                <span className="spark-exp-subtitle">CAMERA HAND GESTURES · :4890</span>
                                <strong>HOLO 3D + Hands</strong>
                                <small>Manipulate local files and 3D cards with pinch &amp; hand tracking</small>
                                <em>LAUNCH 3D →</em>
                            </button>
                            <button type="button" className="spark-experience-card spark-brain" disabled={Boolean(experienceBusy)} onClick={() => openExperience('brain')}>
                                <span className="spark-exp-subtitle">WEBGL ATLAS · :4891</span>
                                <strong>3D Brain Graph</strong>
                                <small>Explore 33,738+ repository &amp; vault knowledge nodes in 3D</small>
                                <em>OPEN ATLAS →</em>
                            </button>
                            <button type="button" className="spark-experience-card spark-core" onClick={() => { setShowExperiences(false); launchArHud(); }}>
                                <span className="spark-exp-subtitle">FULLSCREEN HEAD-UP DISPLAY</span>
                                <strong>AR HUD Cockpit</strong>
                                <small>Immersive fullscreen neural universe with live hand cursor</small>
                                <em>ENTER HUD →</em>
                            </button>
                            <button type="button" className="spark-experience-card spark-brain" disabled={Boolean(experienceBusy)} onClick={() => openExperience('obsidian')}>
                                <span className="spark-exp-subtitle">MARKDOWN VAULT · :4723</span>
                                <strong>Obsidian Vault</strong>
                                <small>Local knowledge vault browser and linked graph</small>
                                <em>OPEN VAULT →</em>
                            </button>
                            <button type="button" className="spark-experience-card spark-brain" onClick={()=>{setShowSparkData(true);setShowExperiences(false);}}>
                                <span className="spark-exp-subtitle">UNIFIED RECORDS</span>
                                <strong>SPARK Local Records</strong>
                                <small>VAYU · VYNDI OS · VAOS · Personal local records</small>
                                <em>OPEN RECORDS →</em>
                            </button>
                            <button type="button" className="spark-experience-card spark-core" onClick={activateSparkCore} title="Open the voice cockpit">
                                <span className="spark-exp-subtitle">NEURAL WORKBENCH</span>
                                <strong>SPARK Voice Core</strong>
                                <small>Gemini Live voice · 3D CAD · browser · smart lights · printers</small>
                                <em>ACTIVATE CORE →</em>
                            </button>
                        </div>
                    </div>
                    <div className="spark-bento-group">
                        <span className="spark-bento-label">Governed Enterprise Portals &amp; Messaging</span>
                        <div className="spark-experience-cards spark-experience-cards-compact">
                            {[
                                {label:'VAOS', sub:'Factory & Operations', request:{action:'open'}},
                                {label:'VYNDI OS', sub:'Read-only · No camera', request:{action:'open-portal', portal:'vyndi-os'}},
                                {label:'VEDM', sub:'Enterprise Data', request:{action:'open-portal', portal:'vedm'}},
                            ].map(({label, sub, request}) => (
                                <button key={label} type="button" className="spark-experience-card spark-core"
                                    onClick={async () => {
                                        if (!ipcRenderer) {
                                            setExperienceMessage('Open the SPARK desktop app to use the portal.');
                                            return;
                                        }
                                        setExperienceMessage(`Opening ${label}…`);
                                        try {
                                            await ipcRenderer.invoke('spark:jarvis', request);
                                            setExperienceMessage(`${label} opened in a separate SPARK window.`);
                                        } catch {
                                            setExperienceMessage(`Could not open ${label}. Check the connection and try again.`);
                                        }
                                    }}>
                                    <span className="spark-exp-subtitle">{sub}</span>
                                    <strong>{label}</strong>
                                    <em>OPEN PORTAL →</em>
                                </button>
                            ))}
                            <button type="button" className="spark-experience-card spark-core" disabled={Boolean(experienceBusy)} onClick={() => openExperience('whatsapp')}>
                                <span className="spark-exp-subtitle">ISOLATED SESSION</span>
                                <strong>WhatsApp Live</strong>
                                <em>OPEN CHAT →</em>
                            </button>
                        </div>
                    </div>
                    <p role="status" className="spark-exp-status">{experienceMessage}</p>
                </section>,document.body
            )}

            {/* SPARK Live readiness is distinct from Socket.IO/backend health. */}
            {['setup_required','error','audio_error'].includes(liveState.state) && (
                <div role="alert" className="spark-core-warning" style={{WebkitAppRegion:'no-drag'}}>
                    <strong>SPARK CORE — {liveState.state === 'setup_required' ? 'GEMINI KEY REQUIRED' : 'AUDIO CONNECTION ISSUE'}</strong>
                    <span>{liveState.message}</span>
                </div>
            )}

            {/* Main Content */}
            <div inert={showWorkspace && !activePanel && !isVideoOn ? '' : undefined} aria-hidden={showWorkspace && !activePanel && !isVideoOn || undefined} className={`spark-cockpit-stage ${activePanel || isVideoOn ? 'has-cockpit-surface' : ''} flex-1 relative z-10 flex flex-col items-center justify-center`}>
                {/* Central Visualizer (AI Audio) */}
                <div
                    id="visualizer"
                    className={`absolute flex items-center justify-center transition-all duration-200 
                        backdrop-blur-xl bg-black/30 border border-white/10 shadow-2xl overflow-visible
                        ${isModularMode ? (activeDragElement === 'visualizer' ? 'ring-2 ring-green-500 bg-green-500/10' : 'ring-1 ring-yellow-500/30 bg-yellow-500/5') + ' rounded-2xl pointer-events-auto' : 'rounded-2xl pointer-events-none'}
                    `}
                    style={{
                        left: elementPositions.visualizer.x,
                        top: elementPositions.visualizer.y,
                        transform: 'translate(-50%, -50%)',
                        width: elementSizes.visualizer.w,
                        height: elementSizes.visualizer.h
                    }}
                    onMouseDown={(e) => handleMouseDown(e, 'visualizer')}
                >
                    <div className="absolute inset-0 spark-noise opacity-10 pointer-events-none mix-blend-overlay z-10"></div>
                    <div className="relative z-20">
                        <Visualizer
                            active={!showWorkspace}
                            interactive={!isModularMode}
                            graph={brainGraph}
                            graphError={brainError}
                            getSpectrum={() => {
                                if(isMuted || !isConnected || !isAuthenticated)return null;
                                if(audioTransport==='browser_aec')return audioBridgeRef.current?.readSpectrum();
                                const analyser=analyserRef.current;
                                if(!analyser || !audioContextRef.current)return null;
                                const bins=new Uint8Array(analyser.frequencyBinCount);
                                analyser.getByteFrequencyData(bins);
                                return {bins,sampleRate:audioContextRef.current.sampleRate,fftSize:analyser.fftSize};
                            }}
                            audioData={aiAudioData}
                            isListening={isConnected && !isMuted}
                            intensity={audioAmp}
                            width={elementSizes.visualizer.w}
                            height={elementSizes.visualizer.h}
                        />
                    </div>
                    {isModularMode && <div className={`absolute top-2 right-2 text-xs font-bold tracking-widest z-20 ${activeDragElement === 'visualizer' ? 'text-green-500' : 'text-yellow-500/50'}`}>VISUALIZER</div>}
                </div>

                {/* Video Feed Overlay */}
                {/* Floating Project Label */}
                <div className="cockpit-project-label absolute top-[70px] left-1/2 -translate-x-1/2 text-cyan-500 text-xs font-mono tracking-widest pointer-events-none z-50 bg-black/50 px-2 py-1 rounded backdrop-blur-sm border border-cyan-500/20">
                    {currentProject}
                </div>

                <div
                    id="video"
                    className={`spark-camera-preview fixed bottom-4 right-4 transition-all duration-200
                        ${isVideoOn ? 'opacity-100' : 'opacity-0 pointer-events-none'} 
                        backdrop-blur-md bg-black/40 border border-white/10 shadow-xl rounded-xl
                    `}
                    style={{ zIndex: 20 }}
                >
                    <div className="absolute inset-0 spark-noise opacity-5 pointer-events-none mix-blend-overlay"></div>
                    {/* Compact Display Container (1080p Source) */}
                    <div className="relative border border-cyan-500/30 rounded-lg overflow-hidden shadow-[0_0_20px_rgba(6,182,212,0.1)] w-80 aspect-video bg-black/80">
                        {/* Hidden Video Element (Source) */}
                        <video ref={videoRef} autoPlay muted className="absolute inset-0 w-full h-full object-cover opacity-0" />

                        <div className="absolute top-2 left-2 text-[10px] text-cyan-400 bg-black/60 backdrop-blur px-2 py-0.5 rounded border border-cyan-500/20 z-10 font-bold tracking-wider">CAM_01 · {isCameraSharing ? 'AI SHARING ON' : 'LOCAL PREVIEW'}</div>
                        {(aiProviderRef.current === 'gemini' || groqVisionAvailable) ? (
                            <button type="button" onClick={toggleCameraSharing}
                                aria-pressed={isCameraSharing}
                                disabled={!socketConnected || liveState.state !== 'connected'}
                                title={aiProviderRef.current === 'groq'
                                    ? 'Local frame cache only; one fresh JPEG reaches Groq only when you explicitly ask a vision question'
                                    : 'Explicitly allow camera frames to Gemini Live'}
                                className={`absolute bottom-2 left-2 z-30 rounded-md border px-3 py-1.5 text-xs font-bold shadow-lg disabled:opacity-50 ${isCameraSharing ? 'bg-red-900/90 border-red-400 text-white' : 'bg-black/90 border-cyan-400 text-cyan-200'}`}>
                                {isCameraSharing ? 'STOP AI VIEW' : aiProviderRef.current === 'groq'
                                    ? 'SHARE WITH GROQ VISION' : 'SHARE WITH GEMINI'}
                            </button>
                        ) : (
                            <span className="absolute bottom-2 left-2 z-30 rounded-md bg-black/90 border border-cyan-600 px-2 py-1 text-xs font-semibold text-cyan-200">
                                GROQ VISION DISABLED · CAMERA LOCAL ONLY
                            </span>
                        )}
                        {isCameraSharing && aiProviderRef.current === 'groq' && (
                            <span className="absolute top-8 left-2 right-2 z-30 rounded bg-black/85 text-[10px] text-cyan-100 p-1">
                                Frame stays on this PC until you ask “What do you see?”; each request uses Groq quota
                            </span>
                        )}

                        {/* Canvas for Displaying Video + Skeleton (Ensures overlap) */}
                        <canvas
                            ref={canvasRef}
                            className="absolute inset-0 w-full h-full opacity-80"
                            style={{ transform: isCameraFlipped ? 'scaleX(-1)' : 'none' }}
                        />
                    </div>
                </div>

                {/* Settings Modal - Moved outside Video so it shows independently */}
                {/* CAD Window Overlay - Moved outside of Video so it can show independently */}
                {showCadWindow && (
                    <div
                        id="cad"
                        className={`absolute flex flex-col transition-all duration-200 
                        backdrop-blur-xl bg-black/40 border border-white/10 shadow-2xl overflow-hidden rounded-2xl
                        ${activeDragElement === 'cad' ? 'ring-2 ring-green-500 bg-green-500/10' : ''}
                    `}
                        style={{
                            left: elementPositions.cad?.x || window.innerWidth / 2,
                            top: elementPositions.cad?.y || window.innerHeight / 2,
                            transform: 'translate(-50%, -50%)',
                            width: `${elementSizes.cad.w}px`,
                            height: `${elementSizes.cad.h}px`,
                            pointerEvents: 'auto',
                            zIndex: getZIndex('cad')
                        }}
                        onMouseDown={(e) => handleMouseDown(e, 'cad')}
                    >
                        {/* Drag Handle Header */}
                        <div
                            data-drag-handle
                            className="h-8 bg-gray-900/80 border-b border-cyan-500/20 flex items-center justify-between px-3 cursor-grab active:cursor-grabbing shrink-0"
                        >
                            <span className="text-xs font-bold tracking-widest text-cyan-500/70">CAD PROTOTYPE</span>
                            <button
                                onClick={() => setShowCadWindow(false)}
                                className="text-gray-400 hover:text-red-400 hover:bg-red-500/20 p-1 rounded transition-colors"
                            >
                                ✕
                            </button>
                        </div>
                        <div className="absolute inset-0 spark-noise opacity-10 pointer-events-none mix-blend-overlay z-10"></div>
                        <div className="relative z-20 flex-1 min-h-0">
                            <CadWindow
                                data={cadData}
                                thoughts={cadThoughts}
                                retryInfo={cadRetryInfo}
                                onClose={() => setShowCadWindow(false)}
                                socket={socket}
                            />
                        </div>
                    </div>
                )}


                {/* Browser Window Overlay */}
                {showBrowserWindow && (
                    <div
                        id="browser"
                        className={`absolute flex flex-col transition-all duration-200 
                        backdrop-blur-xl bg-black/40 border border-white/10 shadow-2xl overflow-hidden rounded-lg
                        ${activeDragElement === 'browser' ? 'ring-2 ring-green-500 bg-green-500/10' : ''}
                    `}
                        style={{
                            left: elementPositions.browser?.x || window.innerWidth / 2 - 200,
                            top: elementPositions.browser?.y || window.innerHeight / 2,
                            transform: 'translate(-50%, -50%)',
                            width: `${elementSizes.browser.w}px`,
                            height: `${elementSizes.browser.h}px`,
                            pointerEvents: 'auto',
                            zIndex: getZIndex('browser')
                        }}
                        onMouseDown={(e) => handleMouseDown(e, 'browser')}
                    >
                        <div className="absolute inset-0 spark-noise opacity-10 pointer-events-none mix-blend-overlay z-10"></div>
                        <div className="relative z-20 w-full h-full">
                            <BrowserWindow
                                imageSrc={browserData.image}
                                logs={browserData.logs}
                                onClose={() => setShowBrowserWindow(false)}
                                socket={socket}
                            />
                        </div>
                    </div>
                )}


                {isAuthenticated && !isLockScreenVisible && socketConnected && liveState.state === 'connected' &&
                    <LivePeopleRecognition key={currentProject} socket={socket} project={currentProject}
                        videoRef={videoRef} cameraActive={isVideoOn} micRef={peopleMicRef}
                        micActive={!isMuted} browserAudio={audioTransport === 'browser_aec'}/>}
                {/* Chat Module */}
                <ChatModule
                    onOpenSource={(url) => ipcRenderer.invoke('spark:open-grounding-source', url)
                        .catch(() => addMessage('System', 'Unable to open source in default browser.'))}
                    messages={messages}
                    inputValue={inputValue}
                    setInputValue={setInputValue}
                    handleSend={handleSend}
                    isModularMode={isModularMode}
                    activeDragElement={activeDragElement}
                    position={elementPositions.chat}
                    width={elementSizes.chat.w}
                    height={elementSizes.chat.h}
                    onMouseDown={(e) => handleMouseDown(e, 'chat')}
                />

                {/* Footer Controls / Tools Module */}
                <div className="z-20 flex justify-center pb-10 pointer-events-none">
                    <ToolsModule
                        isConnected={isConnected}
                        isMuted={isMuted}
                        isVideoOn={isVideoOn}
                        isHandTrackingEnabled={isHandTrackingEnabled}
                        showSettings={showSettings}
                        onTogglePower={togglePower}
                        onToggleMute={toggleMute}
                        onToggleVideo={toggleVideo}
                        onToggleSettings={() => setShowSettings(!showSettings)}
                        onToggleHand={() => setIsHandTrackingEnabled(!isHandTrackingEnabled)}
                        onToggleKasa={toggleKasaWindow}
                        showKasaWindow={showKasaWindow}
                        onTogglePrinter={togglePrinterWindow}
                        showPrinterWindow={showPrinterWindow}
                        onToggleCad={() => setShowCadWindow(!showCadWindow)}
                        showCadWindow={showCadWindow}
                        onToggleBrowser={() => {
                            if (!showBrowserWindow) setBrowserData({ image: null, logs: [] });
                            setShowBrowserWindow(!showBrowserWindow);
                        }}
                        showBrowserWindow={showBrowserWindow}
                        activeDragElement={activeDragElement}
                        position={elementPositions.tools}
                        onMouseDown={(e) => handleMouseDown(e, 'tools')}
                    />
                </div>

                {/* Kasa Window */}
                {showKasaWindow && (
                    <KasaWindow
                        socket={socket}
                        position={elementPositions.kasa}
                        activeDragElement={activeDragElement}
                        setActiveDragElement={setActiveDragElement}
                        devices={kasaDevices}
                        onClose={() => setShowKasaWindow(false)}
                        onMouseDown={(e) => handleMouseDown(e, 'kasa')}
                        zIndex={getZIndex('kasa')}
                    />
                )}

                {/* Printer Window */}
                {showPrinterWindow && (
                    <PrinterWindow
                        socket={socket}
                        onClose={() => setShowPrinterWindow(false)}
                        position={elementPositions.printer}
                        onMouseDown={(e) => handleMouseDown(e, 'printer')}
                        activeDragElement={activeDragElement}
                        setActiveDragElement={setActiveDragElement}
                        zIndex={getZIndex('printer')}
                    />
                )}

                {/* Memory Prompt removed - memory is now actively saved to project */}


            </div>
        </div>
    );
}

export default App;
