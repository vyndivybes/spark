import React, {useEffect, useState} from 'react';

async function cameraSample(video) {
    if (!video?.srcObject || video.readyState < 2 || !video.videoWidth) return null;
    const scale = Math.min(1, 640 / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
    const jpeg = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.85));
    return jpeg?.arrayBuffer();
}

export default function LivePeopleRecognition({
    socket, project, videoRef, cameraActive, micRef, micActive, browserAudio,
}) {
    const [enabled, setEnabled] = useState(false);
    const [profiles, setProfiles] = useState([]);
    const [match, setMatch] = useState(null);
    const [message, setMessage] = useState('');

    useEffect(() => {
        setMatch(null);
        setMessage('');
        if (!enabled) return;
        let stopped = false;
        let pending = null;
        let timeout;
        let interval;
        let expires;
        let lastSample = 0;
        let voiced = 0;
        let sample = new Uint8Array(96000);
        let offset = 0;
        const prefix = `people-live-${crypto.randomUUID()}`;
        let counter = 0;
        const request = (action, payload = {}) => {
            const requestId = `${prefix}-${++counter}`;
            socket.emit('workspace_action', {
                workspace_token: socket.workspaceToken, request_id: requestId, action, project, payload,
            });
            return requestId;
        };

        async function recognize(voice, face) {
            if (pending || stopped) return;
            pending = 'capture';
            try {
                const image = face ? await cameraSample(videoRef.current) : null;
                if (stopped) return;
                if (face && !image) {
                    setMatch({name: 'Unknown person', needs_confirmation: true});
                    pending = null;
                    return;
                }
                const samples = {...(voice && {voice}), ...(image && {face: image})};
                pending = request('people_recognize', {samples});
                timeout = setTimeout(() => {
                    pending = null;
                    setMatch(null);
                    setMessage('Local recognition timed out.');
                }, 12000);
            } catch {
                if (!stopped) {
                    pending = null;
                    setMatch(null);
                    setMessage('Local camera capture failed.');
                }
            }
        }

        const statusId = request('people_recognition_status');
        const listId = request('people_list');
        function onResult(data) {
            if (data.request_id === listId && data.ok) setProfiles(data.result.people_profiles);
            if (data.request_id === pending) {
                clearTimeout(timeout);
                clearTimeout(expires);
                pending = null;
                setMatch(data.ok ? data.result.people_recognition : null);
                setMessage(data.ok ? '' : 'Local recognition is unavailable.');
                expires = setTimeout(() => setMatch(null), 8000);
            }
            if (data.request_id !== statusId) return;
            const status = data.result?.people_recognition;
            if (!data.ok || !status || status.paused) {
                setMessage(status?.paused ? 'People recognition is paused in this project.' : 'Local recognition is unavailable.');
                return;
            }
            const available = kind => status.models[kind]?.configured &&
                status.enrollments.some(item => item.modality === kind);
            const useFace = cameraActive && available('face');
            const useVoice = micActive && browserAudio && available('voice');
            if (micActive && !browserAudio && available('voice')) {
                setMessage('Live speaker recognition requires Chromium echo-cancelled audio.');
                return;
            }
            if (useVoice) {
                micRef.current = pcm => {
                    if (pending) return;
                    const now = performance.now();
                    const frame = new Int16Array(pcm);
                    let energy = 0;
                    for (const value of frame) energy += value * value;
                    const speaking = energy / frame.length > (32768 * 0.018) ** 2;
                    if (now - lastSample > 350 || (offset === 0 && !speaking)) {
                        offset = 0;
                        voiced = 0;
                    }
                    lastSample = now;
                    if (!offset && !speaking) return;
                    sample.set(new Uint8Array(pcm), offset);
                    offset += pcm.byteLength;
                    if (speaking) voiced += 1;
                    if (offset === sample.length) {
                        if (voiced >= 15) void recognize(sample.buffer, useFace);
                        sample = new Uint8Array(96000);
                        offset = 0;
                        voiced = 0;
                    }
                };
            } else if (useFace) {
                void recognize(null, true);
                interval = setInterval(() => void recognize(null, true), 3500);
            } else {
                setMessage('Turn on an enrolled camera or microphone to identify who is present.');
            }
        }
        socket.on('workspace_result', onResult);
        return () => {
            stopped = true;
            micRef.current = null;
            clearTimeout(timeout);
            clearTimeout(expires);
            clearInterval(interval);
            socket.off('workspace_result', onResult);
        };
    }, [enabled, socket, project, videoRef, cameraActive, micRef, micActive, browserAudio]);

    return <section className="absolute top-24 right-4 z-50 max-w-xs rounded bg-slate-950 p-2 text-sm text-slate-100"
        aria-label="Conversation People Memory">
        <label><input type="checkbox" checked={enabled} onChange={event => setEnabled(event.target.checked)}/>
            {' '}Identify people locally</label>
        {enabled && <div aria-live="polite">
            <p>{[cameraActive && 'Camera active', micActive && 'Microphone active'].filter(Boolean).join(' · ')}</p>
            {message && <p>{message}</p>}
            {match && <>
                <p><strong>{match.name}</strong> {match.pronunciation} {match.relationship}</p>
                {match.notes && <p>{match.notes}</p>}
                <label>{match.needs_confirmation ? 'Confirm who is present' : 'Correct match'}{' '}
                    <select value={match.confirmed ? match.id : ''} onChange={event => {
                        const person = profiles.find(item => item.id === event.target.value);
                        if (person) setMatch({...person, confirmed: true});
                    }}>
                        <option value="">Select a profile</option>
                        {profiles.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}
                    </select>
                </label>
            </>}
        </div>}
    </section>;
}
