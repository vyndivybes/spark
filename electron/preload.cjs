const { contextBridge, ipcRenderer } = require('electron');

const INVOKE_CHANNELS = new Set([
    'spark:jarvis',
    'spark:voicestudio:render',
    'spark:phone-usb',
    'spark:workspace-token',
    'spark:rea-preview',
    'spark:brain-display',
    'spark:cockpit-nodes',
    'spark:local-records',
    'spark:open-experience',
    'spark:spatial-launch',
    'spark:open-grounding-source',
    'spark:open-external',
    'spark:copy-diagnostics',
    'spark:save-transcript',
    'spark:scan-rea-reports',
    'spark:copy-rea-inventory',
]);

const SEND_CHANNELS = new Set([
    'window-minimize',
    'window-minibot',
    'window-fullscreen',
    'window-maximize',
    'window-close',
]);

contextBridge.exposeInMainWorld('sparkElectron', {
    invoke(channel, ...args) {
        if (!INVOKE_CHANNELS.has(channel)) {
            return Promise.reject(new Error(`Blocked IPC invoke channel: ${channel}`));
        }
        return ipcRenderer.invoke(channel, ...args);
    },
    send(channel, ...args) {
        if (!SEND_CHANNELS.has(channel)) {
            throw new Error(`Blocked IPC send channel: ${channel}`);
        }
        ipcRenderer.send(channel, ...args);
    },
});
