const { app, BrowserWindow, ipcMain, shell, dialog, clipboard, session } = require('electron');
const fs = require('fs/promises');
const path = require('path');
const { spawn } = require('child_process');
const {trustedWorkspaceSender}=require('./workspace-auth.cjs');
const {createVoiceStudioClient}=require('./voicestudio-client.cjs');
const {createPhoneUsbBridge}=require('./phone-usb-bridge.cjs');
const {createMobilePersonalStore}=require('./mobile-personal-sync.cjs');
// Honor a deterministic launcher-provided token (parallel installs and
// vesting harnesses); otherwise generate a fresh per-launch token.
const workspaceToken=(process.env.SPARK_WORKSPACE_TOKEN
      && process.env.SPARK_WORKSPACE_TOKEN.length===64
      && /^[0-9a-f]+$/.test(process.env.SPARK_WORKSPACE_TOKEN))
    ? process.env.SPARK_WORKSPACE_TOKEN
    : require('node:crypto').randomBytes(32).toString('hex');
const {createExperienceManager}=require('./experience-manager.cjs');
const {classifyBackendWait}=require('./backend-health.cjs');
const {createWhatsAppWindow}=require('./whatsapp-window.cjs');
const {createJarvisBridge}=require('./jarvis-bridge.cjs');
const {createBusinessPortals}=require('./business-portals.cjs');
const {collectLocalReaSummaries,formatReaInventory}=require('./rea-evidence.cjs');
const {readBrainDisplay,readLocalRecords,readCockpitNodes}=require('./brain-display.cjs');
const {createReaPreview}=require('./rea-preview.cjs');

// A desktop click reuses the current application instead of starting another
// frontend/backend pair and competing for Chromium's cache and loopback ports.
if (!app.requestSingleInstanceLock()) {
    app.quit();
} else {

// Use ANGLE D3D11 backend - more stable on Windows while keeping WebGL working
// This fixes "GPU state invalid after WaitForGetOffsetInRange" error
app.commandLine.appendSwitch('use-angle', 'd3d11');
app.commandLine.appendSwitch('enable-features', 'Vulkan');
app.commandLine.appendSwitch('ignore-gpu-blocklist');
 // SPARK is a user-controlled local desktop cockpit. Its automatic audible
 // greeting is intentionally allowed before the user clicks the window.
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');

let mainWindow;
app.on('second-instance', () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
        if (mainWindow.isMinimized()) mainWindow.restore();
        mainWindow.show();
        mainWindow.focus();
    } else {
        createWindow();
    }
});
let pythonProcess;
let backendExitNotice=null;
let appQuitting=false;
let experienceManager;
let whatsappWindow;
let jarvisBridge,jarvisBridgeUrl;
let businessPortals;
let phoneUsbBridge;
let lastReaInventory=null;
const spatialWindows = new Map();
const spatialChildren = new Map();

// Packaged builds place backend/public/vendor under process.resourcesPath via
// electron-builder extraResources; in dev they sit next to the repo root.
function resolveResource(...segments){
    const base = app.isPackaged ? process.resourcesPath : path.join(__dirname, '..');
    return path.join(base, ...segments);
}

// Prefer the bundled relocatable Python runtime (python-runtime/) so packaged
// users need no system Python. Fall back to SPARK_PYTHON, local .venv, then PATH python.
function resolvePython(){
    if(process.env.SPARK_PYTHON) return process.env.SPARK_PYTHON;
    const bundled = resolveResource('python-runtime', 'python.exe');
    try { if(require('fs').existsSync(bundled)) return bundled; } catch(_) {}
    const venvPy = resolveResource('.venv', 'Scripts', 'python.exe');
    try { if(require('fs').existsSync(venvPy)) return venvPy; } catch(_) {}
    return 'python';
}

function resolveWindowIcon() {
    const icon = resolveResource('public', 'spark.ico');
    try { return require('fs').existsSync(icon) ? icon : undefined; }
    catch (_) { return undefined; }
}

function createWindow() {
    const windowIcon = resolveWindowIcon();
    mainWindow = new BrowserWindow({
        width: 1920,
        height: 1080,
        ...(windowIcon ? { icon: windowIcon } : {}),
        webPreferences: {
            nodeIntegration: false,
            contextIsolation: true,
            preload: path.join(__dirname, 'preload.cjs'),
            autoplayPolicy: 'no-user-gesture-required',
        },
        backgroundColor: '#0b1220',
        frame: false, // Frameless SPARK cockpit with custom chrome
        titleBarStyle: 'hidden',
        show: false, // Don't show until ready
    });

    // In dev, load Vite server. In prod, load index.html
    const isDev = process.env.NODE_ENV !== 'production';

    const loadFrontend = (retries = 3) => {
        const backendPort = process.env.SPARK_BACKEND_PORT || '8000';
        const voiceStudioActive=process.env.SPARK_VOICE_PROVIDER==='voicestudio';
        const url = isDev ? 'http://localhost:5173'+
            (voiceStudioActive?'?sparkVoiceProvider=voicestudio':'') : null;
        const loadPromise = isDev
            ? mainWindow.loadURL(url)
            : mainWindow.loadFile(path.join(__dirname, '../dist/index.html'), {query: {sparkBackendPort: backendPort,...(voiceStudioActive?{sparkVoiceProvider:'voicestudio'}:{})}});

        loadPromise
            .then(() => {
                console.log('Frontend loaded successfully!');
                windowWasShown = true;
                mainWindow.show();
                if(process.env.SPARK_OPEN_JARVIS==='1')jarvisBridge.open().catch(()=>console.warn('VAOS sign-in window could not open. Use the Jarvis panel to retry.'));
                if(process.env.SPARK_OPEN_WHATSAPP==='1')whatsappWindow.open().catch(()=>console.warn('WhatsApp could not open. Use the experience library to retry.'));
                // Developer tools intentionally remain opt-in. Auto-docking them
                // covered half the SPARK cockpit and triggered cramped card layout.
                if (isDev && process.env.SPARK_DEVTOOLS === '1') {
                    mainWindow.webContents.openDevTools();
                }
            })
            .catch((err) => {
                console.error(`Failed to load frontend: ${err.message}`);
                if (retries > 0) {
                    console.log(`Retrying in 1 second... (${retries} retries left)`);
                    setTimeout(() => loadFrontend(retries - 1), 1000);
                } else {
                    console.error('Failed to load frontend after all retries. Keeping window open.');
                    windowWasShown = true;
                    mainWindow.show(); // Show anyway so user sees something
                }
            });
    };

    loadFrontend();

    mainWindow.on('closed', () => {
        mainWindow = null;
        // Hidden account/experience windows must not keep the Windows cockpit
        // instance locked after its owner closes the main window.
        if (process.platform !== 'darwin') app.quit();
    });
}

function startPythonBackend() {
    const backendDir = resolveResource('backend');
    const scriptPath = path.join(backendDir, 'server.py');
    console.log(`Starting Python backend: ${scriptPath}`);

    // Assuming 'python' is in PATH. In prod, this would be the executable.
    backendExitNotice=null;
    pythonProcess = spawn(resolvePython(), [scriptPath], {
        cwd: backendDir,
        env: {...process.env,SPARK_WORKSPACE_TOKEN:workspaceToken,SPARK_JARVIS_BRIDGE_URL:jarvisBridgeUrl},
    });

    pythonProcess.on('error', (error) => {
        backendExitNotice={code:null,signal:null,error:error.message};
        console.error('SPARK core backend could not launch. Experience Deck remains available:', error.message);
    });
    pythonProcess.on('exit', (code, signal) => {
        backendExitNotice={code,signal};
        if(!appQuitting){
            console.warn(`SPARK core backend exited (code=${code ?? 'none'}, signal=${signal ?? 'none'}). The cockpit remains available; check Python dependencies.`);
        }
    });
    pythonProcess.stdout.on('data', (data) => {
        console.log(`[Python]: ${data}`);
    });

    pythonProcess.stderr.on('data', (data) => {
        console.error(`[Python Error]: ${data}`);
    });
}

app.whenReady().then(async () => {
    const dataRoot = process.env.SPARK_WORKSPACE_DATA_ROOT || path.join(
        process.env.LOCALAPPDATA || path.join(require('node:os').homedir(),'.spark'),
        'SPARK','workspace');
    const BRIDGE_MAP = {
        vaos: ['vaos', 'VAOS'],
        'vaos-jarvis': ['vaos', 'VAOS'],
        'vyndi-os': ['vyndi_os', 'VYNDI OS'],
        vyndi_os: ['vyndi_os', 'VYNDI OS'],
        vedm: ['vedm', 'VEDM'],
        whatsapp: ['whatsapp', 'WhatsApp'],
        obsidian: ['obsidian', 'Obsidian'],
        graphify: ['graphify', 'Graphify'],
        graphiti: ['graphiti', 'Graphiti'],
        gmail: ['gmail', 'Gmail'],
        'google-drive': ['gdrive', 'Google Drive'],
        gdrive: ['gdrive', 'Google Drive'],
        holo: ['holo_files', 'Holo PC Files'],
        holo_files: ['holo_files', 'Holo PC Files'],
        brain: ['brain_graph', 'Brain Graph'],
        brain_graph: ['brain_graph', 'Brain Graph'],
    };
    function assertBridgeEnabled(target) {
        const mapped = BRIDGE_MAP[String(target || '').toLowerCase()];
        if (!mapped) return;
        const [bridgeId, label] = mapped;
        try {
            const raw = require('node:fs').readFileSync(path.join(dataRoot, 'bridge-switches.json'), 'utf8');
            const parsed = JSON.parse(raw);
            if (parsed && parsed[bridgeId] && parsed[bridgeId].enabled === false) {
                throw new Error(`${label} is disabled by its bridge kill switch.`);
            }
        } catch (err) {
            if (err && String(err.message || '').includes('bridge kill switch')) throw err;
        }
    }

    whatsappWindow=createWhatsAppWindow({BrowserWindow});
    businessPortals=createBusinessPortals({BrowserWindow,session});
    jarvisBridge=createJarvisBridge({BrowserWindow,session,token:workspaceToken,origin:process.env.SPARK_VAOS_URL,
        businessRead:id=>{assertBridgeEnabled(id); return businessPortals.read(id);},
        whatsappStatus:()=>{assertBridgeEnabled('whatsapp'); return whatsappWindow.status();},
        whatsappRead:args=>{assertBridgeEnabled('whatsapp'); return whatsappWindow.readChats(args);}});
    jarvisBridgeUrl=await jarvisBridge.listen();
    ipcMain.handle('spark:jarvis',async(event,request)=>{
        if(!trustedWorkspaceSender(event,mainWindow,path.join(__dirname,'../dist/index.html'),process.env.NODE_ENV!=='production'))
            throw Error('Jarvis access requires the root SPARK cockpit.');
        switch(request?.action){
            case 'open-portal': assertBridgeEnabled(request.portal); return businessPortals.open(request.portal);
            case 'read-portal': assertBridgeEnabled(request.portal); return businessPortals.read(request.portal);
            case 'open': assertBridgeEnabled('vaos'); return jarvisBridge.open();
            case 'status': assertBridgeEnabled('vaos'); return jarvisBridge.status();
            case 'ask': assertBridgeEnabled('vaos'); return jarvisBridge.ask(request.question);
            case 'disconnect':return jarvisBridge.disconnect();
            default:throw Error('Unknown Jarvis operation.');
        }
    });
    ipcMain.handle('spark:voicestudio:render',async(event,text)=>{
        if(!trustedWorkspaceSender(event,mainWindow,path.join(__dirname,'../dist/index.html'),process.env.NODE_ENV!=='production'))
            throw Error('VOICESTUDIO_COCKPIT_DENIED');
        // Neither origin nor port nor audio file path is supplied by the page.
        // Local-only speech can never become a general proxy into private services.
        return createVoiceStudioClient().render(text);
    });
    const personalMobileStore=createMobilePersonalStore(path.join(app.getPath('userData'),'mobile-personal'));
    phoneUsbBridge=createPhoneUsbBridge({mobileSync:records=>personalMobileStore.merge(records),mobileChat:async({prompt,history})=>{
        // Only Electron owns the desktop workspace token. Android never sees it.
        const port=Number(process.env.SPARK_BACKEND_PORT||8000);
        if(!Number.isInteger(port)||port<1024||port>65535)
            throw Error('MOBILE_BACKEND_PORT_INVALID');
        const aborter=new AbortController();
        const timer=setTimeout(()=>aborter.abort(),40000);
        try{
            const response=await fetch('http://127.0.0.1:'+port+'/mobile/advisory',{
                method:'POST',redirect:'error',
                headers:{'Content-Type':'application/json','X-SPARK-Workspace-Token':workspaceToken},
                body:JSON.stringify({prompt,history}),signal:aborter.signal
            });
            if(!response.ok||Number(response.headers.get('content-length')||0)>8192)
                throw Error('MOBILE_ADVISORY_UNAVAILABLE');
            const raw=await response.text();
            if(raw.length>8192)throw Error('MOBILE_ADVISORY_TOO_LARGE');
            const result=JSON.parse(raw);
            if(!result||Object.keys(result).sort().join(',')!=='answer,provider')
                throw Error('MOBILE_ADVISORY_INVALID');
            return result;
        }finally{clearTimeout(timer);}
    }});

    ipcMain.handle('spark:phone-usb',async(event,request)=>{
        if(!trustedWorkspaceSender(event,mainWindow,path.join(__dirname,'../dist/index.html'),process.env.NODE_ENV!=='production'))
            throw Error('PHONE_USB_COCKPIT_DENIED');
        if(!request||typeof request!=='object'||Array.isArray(request)||
           !(
             (Object.keys(request).length===1&&
              ['start','stop','status','take','personal-list'].includes(request.action)) ||
             (Object.keys(request).sort().join(',')==='action,enabled'&&
              ['set-ai','set-sync'].includes(request.action)&&
              typeof request.enabled==='boolean')
           ))
            throw Error('PHONE_USB_ACTION_DENIED');
        switch(request.action){
            case 'start':return phoneUsbBridge.start();
            case 'stop':return phoneUsbBridge.stop();
            case 'status':return phoneUsbBridge.status();
            case 'take':return phoneUsbBridge.take();
            case 'set-ai':return phoneUsbBridge.setAiEnabled(request.enabled);
            case 'set-sync':return phoneUsbBridge.setSyncEnabled(request.enabled);
            case 'personal-list':return personalMobileStore.read();
        }
    });
    ipcMain.handle('spark:workspace-token',event=>{
        if(!trustedWorkspaceSender(event,mainWindow,path.join(__dirname,'../dist/index.html'),process.env.NODE_ENV!=='production'))
            throw new Error('Workspace access requires the root SPARK cockpit.');
        return workspaceToken;
    });
    const reaPreview=createReaPreview({BrowserWindow,session,root:dataRoot,recipeFile:resolveResource('backend','spark_rea_notes.html'),blueprintFile:resolveResource('backend','spark_rea_app.html')});
    ipcMain.handle('spark:rea-preview',async(event,request)=>{
        if(!trustedWorkspaceSender(event,mainWindow,path.join(__dirname,'../dist/index.html'),process.env.NODE_ENV!=='production'))
            throw Error('App previews require the owning SPARK cockpit.');
        if(!request||!['test','open'].includes(request.action)||Object.keys(request).sort().join(',')!=='action,id,project')
            throw Error('Invalid preview request.');
        return reaPreview[request.action](request.project,request.id);
    });
    ipcMain.handle('spark:brain-display', async (event, knownGraph) => {
        if(!trustedWorkspaceSender(event,mainWindow,path.join(__dirname,'../dist/index.html'),process.env.NODE_ENV!=='production'))
            throw Error('Brain display requires the SPARK cockpit.');
        return readBrainDisplay(app.isPackaged ? process.resourcesPath : path.resolve(__dirname,'..'),{dataRoot,knownGraph,python:resolvePython(),vayuDataRoot:path.join(app.getPath('userData'),'vayu-workspace')});
    });
    ipcMain.handle('spark:cockpit-nodes', async (event, request) => {
        const root = app.isPackaged ? process.resourcesPath : path.resolve(__dirname, '..');
        if(!trustedWorkspaceSender(event, mainWindow, path.join(__dirname, '../dist/index.html'), process.env.NODE_ENV!=='production'))
            throw Error('Node inventory requires the SPARK cockpit.');
        assertBridgeEnabled(request?.source || 'graphify');
        return readCockpitNodes(root, {dataRoot, python: resolvePython()}, request);
    });
    ipcMain.handle('spark:local-records', async event => {
        if(!trustedWorkspaceSender(event,mainWindow,path.join(__dirname,'../dist/index.html'),process.env.NODE_ENV!=='production'))
            throw Error('Local records require the SPARK cockpit.');
        return readLocalRecords(app.isPackaged ? process.resourcesPath : path.resolve(__dirname,'..'),{dataRoot,python:resolvePython(),vayuDataRoot:path.join(app.getPath('userData'),'vayu-workspace')});
    });
    experienceManager=createExperienceManager({
        root:path.resolve(__dirname,'..'),
        userData:app.getPath('userData'),
        vayuExportsDir:path.join(dataRoot,'vayu-exports'),
        python:resolvePython(),
        notesDir:process.env.SPARK_NOTES_DIR || path.join(dataRoot,'holo-notes'),
        BrowserWindow,
    });
    ipcMain.handle('spark:open-experience',async(event,name)=>{
        if(!mainWindow||event.sender.id!==mainWindow.webContents.id)
            throw new Error('Experience launch is only available from the SPARK cockpit.');
        assertBridgeEnabled(name);
        return name==='whatsapp' ? whatsappWindow.open() : experienceManager.open(name);
    });

    ipcMain.handle('spark:spatial-launch', async (event, mode) => {
        if (!mainWindow || event.sender.id !== mainWindow.webContents.id) {
            throw new Error('Spatial launch is only available from the SPARK cockpit.');
        }
        if (!['holo', 'brain'].includes(mode)) {
            throw new Error('Unknown spatial mode.');
        }
        assertBridgeEnabled(mode);
        if (spatialWindows.has(mode) && !spatialWindows.get(mode).isDestroyed()) {
            spatialWindows.get(mode).focus();
            return { opened: true, reused: true, mode };
        }
        const fsSync = require('node:fs');
        const os = require('node:os');
        const http = require('node:http');
        const { spawnSync } = require('child_process');
        const rootDir = app.isPackaged ? process.resourcesPath : path.resolve(__dirname, '..');
        const pyExe = resolvePython();
        const waitHttp = (port, ms = 10000) => new Promise((resolve, reject) => {
            const deadline = Date.now() + ms;
            const probe = () => {
                const req = http.get({ host: '127.0.0.1', port, path: '/', timeout: 800 }, (res) => {
                    res.resume();
                    if (res.statusCode === 200) return resolve();
                    if (Date.now() >= deadline) return reject(new Error('Spatial server returned ' + res.statusCode));
                    setTimeout(probe, 180);
                });
                req.on('error', () => (Date.now() >= deadline ? reject(new Error('Spatial server did not start')) : setTimeout(probe, 180)));
                req.on('timeout', () => req.destroy());
            };
            probe();
        });

        const obsidianCandidate = process.env.SPARK_OBSIDIAN_VAULT || path.join(os.homedir(), 'OneDrive', 'Dokumen', 'Obsidian Vault');
        const sampleNotes = path.join(rootDir, 'vendor', 'holo-gestures', 'sample-notes');
        const activeVault = fsSync.existsSync(obsidianCandidate) ? obsidianCandidate : sampleNotes;

        let targetUrl = '';
        let winTitle = '';
        if (mode === 'holo') {
            const port = 4890;
            const alreadyRunning = await checkBackendPort(port);
            if (!alreadyRunning) {
                const launcher = path.join(rootDir, 'scripts', 'holo_notes_launcher.py');
                const child = spawn(pyExe, [launcher], {
                    cwd: path.join(rootDir, 'vendor', 'holo-gestures'),
                    shell: false,
                    windowsHide: true,
                    stdio: 'ignore',
                    env: { ...process.env, HOLO_PORT: String(port), SPARK_HOLO_NOTES_DIR: activeVault, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
                });
                spatialChildren.set(mode, child);
            }
            await waitHttp(port, 10000);
            targetUrl = `http://127.0.0.1:${port}/`;
            winTitle = 'SPARK · HOLO 3D + HAND GESTURES';
        } else {
            const port = 4891;
            const outDir = path.join(app.getPath('userData'), 'spark-brain-map');
            fsSync.mkdirSync(outDir, { recursive: true });
            const atlasVault = path.join(app.getPath('userData'), 'neural-atlas-vault');
            const atlasScript = path.join(rootDir, 'scripts', 'neural_atlas_vault.py');
            const builder = path.join(rootDir, 'vendor', 'brain-map', 'build.py');
            let buildSource = activeVault;
            if (fsSync.existsSync(atlasScript)) {
                const gen = spawnSync(pyExe, [atlasScript, '--root', rootDir, '--out', atlasVault], {
                    cwd: rootDir, windowsHide: true, shell: false, timeout: 15000, env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
                });
                if (gen.status === 0 && fsSync.existsSync(atlasVault)) buildSource = atlasVault;
            }
            spawnSync(pyExe, [builder, '--vault', buildSource, '--out', outDir], {
                cwd: path.dirname(builder), windowsHide: true, shell: false, timeout: 20000, env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
            });
            const alreadyRunning = await checkBackendPort(port);
            if (!alreadyRunning) {
                const child = spawn(pyExe, ['-m', 'http.server', String(port), '--bind', '127.0.0.1', '--directory', outDir], {
                    cwd: outDir, shell: false, windowsHide: true, stdio: 'ignore', env: { ...process.env, PYTHONUTF8: '1' },
                });
                spatialChildren.set(mode, child);
            }
            await waitHttp(port, 10000);
            targetUrl = `http://127.0.0.1:${port}/`;
            winTitle = 'SPARK · 3D BRAIN GRAPH';
        }

        const win = new BrowserWindow({
            width: 1440,
            height: 900,
            backgroundColor: '#050810',
            title: winTitle,
            webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true, webSecurity: true, partition: 'spark-spatial-' + mode },
        });
        win.webContents.session?.setPermissionRequestHandler((_wc, permission, callback) => {
            callback(mode === 'holo' && permission === 'media');
        });
        win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
        spatialWindows.set(mode, win);
        win.on('closed', () => {
            spatialWindows.delete(mode);
            const c = spatialChildren.get(mode);
            if (c && c.pid && c.exitCode === null) {
                spawnSync('taskkill', ['/PID', String(c.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore', timeout: 3000 });
            }
            spatialChildren.delete(mode);
        });
        await win.loadURL(targetUrl);
        return { opened: true, reused: false, mode };
    });

    ipcMain.handle('spark:open-grounding-source', async (event, url) => {
        // Never load third-party webpages into the privileged SPARK
        // Electron renderer. Open only HTTPS sources in user's browser.
        if (!mainWindow || event.sender.id !== mainWindow.webContents.id ||
            typeof url !== 'string' || url.length > 2048) {
            throw new Error('Grounding source not allowed.');
        }
        let parsed;
        try { parsed = new URL(url); }
        catch { throw new Error('Invalid source URL.'); }
        if (parsed.protocol !== 'https:' || !parsed.hostname ||
            parsed.username || parsed.password) {
            throw new Error('Only HTTPS grounded sources may open.');
        }
        return shell.openExternal(parsed.href);
    });
    ipcMain.handle('spark:open-external', async (event, url) => {
        if (!mainWindow || event.sender.id !== mainWindow.webContents.id ||
            typeof url !== 'string' || url.length > 2048) {
            throw new Error('External URL not allowed.');
        }
        let parsed;
        try { parsed = new URL(url); }
        catch { throw new Error('Invalid external URL.'); }
        if ((parsed.protocol !== 'https:' && parsed.protocol !== 'http:') ||
            !parsed.hostname || parsed.username || parsed.password) {
            throw new Error('Only HTTP(S) URLs may open externally.');
        }
        return shell.openExternal(parsed.href);
    });
    ipcMain.handle('spark:copy-diagnostics', async (event, report) => {
        // Accept only a generated, whitelisted systems report, never raw
        // device secrets, chat, local files or unbounded provider output.
        if (!mainWindow || event.sender.id !== mainWindow.webContents.id ||
            typeof report !== 'string' || report.length > 4000 ||
            !report.startsWith('SPARK systems report — no keys or conversation content')) {
            throw new Error('Invalid diagnostic report');
        }
        clipboard.writeText(report);
        return {copied:true};
    });

    ipcMain.handle('spark:save-transcript', async (event, content) => {
        if (!mainWindow || event.sender.id !== mainWindow.webContents.id ||
            typeof content !== 'string' || content.length > 210000 ||
            !content.startsWith('# SPARK session transcript')) {
            throw new Error('Invalid transcript export');
        }
        const day = new Date().toISOString().slice(0,10);
        const result = await dialog.showSaveDialog(mainWindow, {
            title: 'Save SPARK conversation — may contain private data',
            defaultPath: 'SPARK-Session-'+day+'.md',
            filters: [{name:'Markdown',extensions:['md']}],
            properties:['showOverwriteConfirmation','createDirectory'],
        });
        if (result.canceled || !result.filePath) return {saved:false};
        await fs.writeFile(result.filePath, content, {encoding:'utf8'});
        return {saved:true};  // Do not leak the selected local path to renderer.
    });

    ipcMain.handle('spark:scan-rea-reports', async(event) => {
        if(!mainWindow || event.sender.id !== mainWindow.webContents.id)
            throw Error('Only the SPARK cockpit may request REA audit.');
        // Explicit UI-initiated, local-only read. No request-controlled paths.
        const result=await collectLocalReaSummaries({home:app.getPath('home')});
        lastReaInventory=result;
        return result;
    });
    ipcMain.handle('spark:copy-rea-inventory', async(event) => {
        if(!mainWindow || event.sender.id !== mainWindow.webContents.id ||
           !lastReaInventory || !lastReaInventory.report_count)
            throw Error('No approved REA inventory available.');
        clipboard.writeText(formatReaInventory(lastReaInventory));
        return {copied:true};
    });

    let savedNormalBounds = null;
    let miniBotActive = false;

    ipcMain.on('window-minibot', (_event, enable) => {
        if (!mainWindow) return;
        const target = typeof enable === 'boolean' ? enable : !miniBotActive;
        if (target && !miniBotActive) {
            if (mainWindow.isMaximized()) mainWindow.unmaximize();
            savedNormalBounds = mainWindow.getBounds();
            const { screen } = require('electron');
            const workArea = screen.getPrimaryDisplay().workArea;
            const w = 320;
            const h = 108;
            mainWindow.setAlwaysOnTop(true, 'floating');
            mainWindow.setResizable(false);
            mainWindow.setBounds({
                x: Math.max(16, workArea.x + workArea.width - w - 24),
                y: Math.max(16, workArea.y + workArea.height - h - 24),
                width: w,
                height: h,
            });
            miniBotActive = true;
        } else if (!target && miniBotActive) {
            mainWindow.setAlwaysOnTop(false);
            mainWindow.setResizable(true);
            if (savedNormalBounds) {
                mainWindow.setBounds(savedNormalBounds);
            } else {
                mainWindow.setSize(1440, 900);
                mainWindow.center();
            }
            miniBotActive = false;
        }
    });

    ipcMain.on('window-fullscreen', (event) => {
        if (mainWindow && event.sender === mainWindow.webContents) {
            mainWindow.setFullScreen(!mainWindow.isFullScreen());
        }
    });

    ipcMain.on('window-minimize', () => {
        if (mainWindow) mainWindow.minimize();
    });

    ipcMain.on('window-maximize', () => {
        if (mainWindow) {
            if (mainWindow.isMaximized()) {
                mainWindow.unmaximize();
            } else {
                mainWindow.maximize();
            }
        }
    });

    ipcMain.on('window-close', () => {
        if (mainWindow) mainWindow.close();
    });

    const backendPortNumber = Number(process.env.SPARK_BACKEND_PORT) || 8000;
    // Paint the cockpit while Python imports and initializes. Socket.IO reconnects
    // when the core becomes available; backend readiness must not hide the UI.
    createWindow();
    checkBackendPort(backendPortNumber).then((isTaken) => {
        if (isTaken) {
            console.log('Port '+backendPortNumber+' is taken. Assuming backend is already running manually.');
            waitForBackend();
        } else {
            startPythonBackend();
            waitForBackend();
        }
    });

    app.on('activate', () => {
        if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
});

function checkBackendPort(port) {
    return new Promise((resolve) => {
        const net = require('net');
        const server = net.createServer();
        server.once('error', (err) => {
            if (err.code === 'EADDRINUSE') {
                resolve(true);
            } else {
                resolve(false);
            }
        });
        server.once('listening', () => {
            server.close();
            resolve(false);
        });
        server.listen(port);
    });
}

function waitForBackend() {
    return new Promise((resolve) => {
        const started=Date.now();
        let completed=false;
        let startingNoticeShown=false;
        const ready=(available)=>{if(!completed){completed=true;resolve(available);}};
        const retry=()=>{
            if(completed)return;
            // A child that exited is a real failure, not a slow import. The exit
            // handler already logged the reason; stop probing and let the UI stay up.
            if(backendExitNotice){
                ready(false);
                return;
            }
            const childAlive=Boolean(pythonProcess && pythonProcess.pid
                && pythonProcess.exitCode===null && pythonProcess.signalCode===null);
            const state=classifyBackendWait({childAlive,elapsedMs:Date.now()-started});
            if(state.state==='offline'){
                console.warn(state.message);
                ready(false);
                return;
            }
            if(state.state==='starting'){
                if(!startingNoticeShown){
                    console.log(state.message);
                    startingNoticeShown=true;
                }
                setTimeout(check,2000);
                return;
            }
            setTimeout(check,1000);
        };
        const check=()=>{
            if(completed)return;
            const backendPort=process.env.SPARK_BACKEND_PORT||'8000';
            const request=require('http').get(`http://127.0.0.1:${backendPort}/status`,res=>{
                res.resume();
                if(res.statusCode===200)ready(true);
                else retry();
            });
            request.setTimeout(1500,()=>request.destroy());
            request.on('error',retry);
        };
        check();
    });
}

let windowWasShown = false;

app.on('window-all-closed', () => {
    // Only quit if the window was actually shown at least once
    // This prevents quitting during startup if window creation fails
    if (process.platform !== 'darwin' && windowWasShown) {
        app.quit();
    } else if (!windowWasShown) {
        console.log('Window was never shown - keeping app alive to allow retries');
    }
});

app.on('will-quit', () => {
    appQuitting=true;
    whatsappWindow?.close();
    jarvisBridge?.close();
    businessPortals?.close();
    void phoneUsbBridge?.stop();
    experienceManager?.stopAll();
    for (const win of spatialWindows.values()) {
        if (!win.isDestroyed()) win.close();
    }
    for (const child of spatialChildren.values()) {
        if (child && child.pid && child.exitCode === null) {
            require('child_process').spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore', timeout: 3000 });
        }
    }
    spatialWindows.clear();
    spatialChildren.clear();
    console.log('App closing... Killing Python backend.');
    if (pythonProcess) {
        // A missing-Python or crashed backend has already exited. Do not send
        // taskkill to a stale PID or produce a misleading shutdown error.
        if (pythonProcess.pid && pythonProcess.exitCode === null && pythonProcess.signalCode === null) {
            if (process.platform === 'win32') {
                const { spawnSync } = require('child_process');
                const stopped = spawnSync('taskkill',
                    ['/PID', String(pythonProcess.pid), '/T', '/F'],
                    { windowsHide: true, stdio: 'ignore', timeout: 3000 });
                if (stopped.error) console.warn('Could not stop SPARK Python backend:', stopped.error.message);
            } else {
                pythonProcess.kill('SIGTERM');
            }
        }
        pythonProcess = null;
    }
});
}
