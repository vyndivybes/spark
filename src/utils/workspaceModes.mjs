/**
 * Mode-based cockpit presets (adapted from Brahma-AI---Modular-Chrome-OS).
 */
export const WORKSPACE_MODES = {
    focus: {
        id: 'focus',
        label: 'Focus',
        liveProfile: 'voice',
        accent: '#38bdf8',
        description: 'Minimal distraction mode with voice-first interaction and timer focus.',
    },
    dev: {
        id: 'dev',
        label: 'Developer',
        liveProfile: 'cinematic_tools',
        accent: '#22d3ee',
        description: 'Codebase inspection, terminal/workbench tools, and architecture graph.',
    },
    design: {
        id: 'design',
        label: 'CAD & Design',
        liveProfile: 'cinematic',
        accent: '#a78bfa',
        description: '3D CAD generation, printer telemetry, and hand-gesture viewport.',
    },
    research: {
        id: 'research',
        label: 'Research',
        liveProfile: 'cinematic_search',
        accent: '#34d399',
        description: 'Grounded web research, document synthesis, and knowledge notes.',
    },
};

export function getWorkspaceMode(modeId) {
    return WORKSPACE_MODES[modeId] || WORKSPACE_MODES.design;
}

export function listWorkspaceModes() {
    return Object.values(WORKSPACE_MODES);
}
