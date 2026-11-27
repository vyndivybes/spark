/**
 * Safe renderer-side bridge to Electron IPC exposed by electron/preload.cjs.
 * Falls back to window.require('electron') only when running in legacy/test shims.
 */
export function getIpcRenderer() {
    if (typeof window === 'undefined') return null;
    if (window.sparkElectron && typeof window.sparkElectron.invoke === 'function') {
        return window.sparkElectron;
    }
    try {
        return window.require?.('electron')?.ipcRenderer || null;
    } catch {
        return null;
    }
}

/**
 * Open an http(s) URL in the user's default browser via the main-process allowlist.
 */
export function openExternalUrl(url) {
    const ipc = getIpcRenderer();
    if (ipc && typeof ipc.invoke === 'function') {
        return ipc.invoke('spark:open-external', url);
    }
    if (typeof window !== 'undefined') {
        window.open(url, '_blank', 'noopener,noreferrer');
    }
    return Promise.resolve();
}
