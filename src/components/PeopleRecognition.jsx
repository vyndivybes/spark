import React, {useEffect, useRef, useState} from 'react';

const prompts = [
    'Today I am setting up People Memory.',
    'Please remember my preferred name.',
    'This is how my voice sounds in conversation.',
];

async function recordVoice(stream) {
    const context = new AudioContext();
    try {
        const chunks = [];
        const recorder = new MediaRecorder(stream);
        const recorded = new Promise((resolve, reject)=>{
            recorder.ondataavailable = event=>chunks.push(event.data);
            recorder.onerror = ()=>reject(new Error('Microphone recording failed.'));
            recorder.onstop = ()=>resolve(new Blob(chunks));
        });
        recorder.start();
        const timeout = setTimeout(()=>{
            if(recorder.state==='recording') recorder.stop();
        }, 3100);
        let blob;
        try { blob = await recorded; }
        finally { clearTimeout(timeout); stream.getTracks().forEach(track=>track.stop()); }
        const audio = await context.decodeAudioData(await blob.arrayBuffer());
        const offline = new OfflineAudioContext(1, Math.min(80000, Math.floor(audio.duration*16000)), 16000);
        const source = offline.createBufferSource();
        source.buffer = audio;
        source.connect(offline.destination);
        source.start();
        const waveform = (await offline.startRendering()).getChannelData(0);
        return Int16Array.from(waveform, value=>Math.max(-32768,Math.min(32767,value*32768))).buffer;
    } finally { await context.close(); }
}

export default function PeopleRecognition({request, result, working, buttonStyle, panelStyle}) {
    const [profiles,setProfiles]=useState([]);
    const [profile,setProfile]=useState('');
    const [status,setStatus]=useState(null);
    const [match,setMatch]=useState(null);
    const [consent,setConsent]=useState(false);
    const [mode,setMode]=useState('test');
    const [modality,setModality]=useState('face');
    const [count,setCount]=useState(0);
    const [active,setActive]=useState('');
    const [error,setError]=useState('');
    const preview=useRef(null);
    const media=useRef(null);
    const samples=useRef([]);
    const testSamples=useRef({});
    const generation=useRef(0);

    function stopCapture(){
        generation.current+=1;
        media.current?.getTracks().forEach(track=>track.stop());
        media.current=null;
        if(preview.current) preview.current.srcObject=null;
        setActive('');
    }

    function reset(){
        stopCapture();
        samples.current=[];
        testSamples.current={};
        setCount(0);
        setError('');
    }

    useEffect(()=>()=>{generation.current+=1; media.current?.getTracks().forEach(track=>track.stop());},[]);
    useEffect(()=>{
        if(!active) return undefined;
        const guard=setInterval(()=>{
            if(!localCaptureAllowed()){
                reset();
                setError('Capture stopped because a live voice session or camera sharing is active.');
            }
        },100);
        return ()=>clearInterval(guard);
    },[active]);
    useEffect(()=>{
        if(result?.people_profiles) setProfiles(result.people_profiles);
        if(result?.operation==='people_recognize') setMatch(result.people_recognition);
        else if(result?.people_recognition) setStatus(result.people_recognition);
        if(result?.deleted) setProfiles(list=>list.filter(item=>item.id!==result.id));
        if(result?.name && result?.id && !result.needs_confirmation && !result.operation)
            setProfiles(list=>[...list.filter(item=>item.id!==result.id),result]);
    },[result]);

    async function startCapture(kind){
        if(!localCaptureAllowed()){
            setError('Stop the live voice session and turn off camera sharing before a local capture.');
            return;
        }
        setError('');
        const ticket=++generation.current;
        setActive(kind==='face'?'Starting camera':'Starting microphone');
        try {
            const stream=await navigator.mediaDevices.getUserMedia(kind==='face'
                ? {video:{width:{ideal:640},height:{ideal:480}},audio:false}
                : {audio:{channelCount:1,echoCancellation:true},video:false});
            if(ticket!==generation.current){stream.getTracks().forEach(track=>track.stop());return;}
            media.current=stream;
            if(kind==='face'){
                preview.current.srcObject=stream;
                await preview.current.play();
                if(ticket===generation.current) setActive('Camera active');
            } else {
                setActive('Microphone active');
                const sample=await recordVoice(stream);
                if(ticket===generation.current){stopCapture(); addSample(kind,sample);}
            }
        } catch {
            if(ticket===generation.current){stopCapture();setError('Capture failed. Check device access and try again.');}
        }
    }

    async function captureFace(){
        const video=preview.current;
        if(!video?.videoWidth) return;
        const canvas=document.createElement('canvas');
        const scale=Math.min(1,640/Math.max(video.videoWidth,video.videoHeight));
        canvas.width=Math.round(video.videoWidth*scale);
        canvas.height=Math.round(video.videoHeight*scale);
        canvas.getContext('2d').drawImage(video,0,0,canvas.width,canvas.height);
        const ticket=generation.current;
        const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',0.88));
        const sample=await blob?.arrayBuffer();
        if(sample && ticket===generation.current){stopCapture();addSample('face',sample);}
    }

    function addSample(kind,sample){
        if(mode==='test'){
            testSamples.current={...testSamples.current,[kind]:sample};
            setCount(Object.keys(testSamples.current).length);
        } else {
            samples.current=[...samples.current,sample];
            setCount(samples.current.length);
        }
    }

    const enabled=kind=>Boolean(status?.models[kind]?.configured);
    const canCapture=!working && !active && (mode==='test' ? !status?.paused : profile && consent && count<3);
    return <section className={panelStyle} aria-label="People recognition">
        <h3>People recognition</h3>
        <div className="flex flex-wrap gap-2">
            <button className={buttonStyle} disabled={working} onClick={()=>request('people_recognition_status')}>Check local models</button>
            {status && <button className={buttonStyle} disabled={working} onClick={()=>{
                reset();setMatch(null);request('people_recognition_pause',{paused:!status.paused});
            }}>{status.paused?'Resume recognition':'Pause recognition'}</button>}
        </div>
        {status && Object.entries(status.models).map(([kind,entry])=>
            <p key={kind}>{kind}: {entry.configured?'Local model configured':`Missing ${entry.missing.join(', ')}`}</p>)}
        <label>Mode <select value={mode} onChange={event=>{reset();setConsent(false);setMatch(null);setMode(event.target.value);}}>
            <option value="test">Test or identify current person</option><option value="enroll">Enroll or update</option>
        </select></label>
        {mode==='enroll' && <div>
            <label>Profile <select value={profile} onChange={event=>{reset();setConsent(false);setProfile(event.target.value);}}>
                <option value="">Select a saved profile</option>
                {profiles.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
            </select></label>
            <label>Modality <select value={modality} onChange={event=>{reset();setConsent(false);setModality(event.target.value);}}>
                <option value="face">Face</option><option value="voice">Voice</option>
            </select></label>
            <label className="block"><input type="checkbox" checked={consent} onChange={event=>{reset();setConsent(event.target.checked);}}/>
                I am the person being enrolled and agree to save this local recognition template.</label>
            {profile && status?.enrollments.some(item=>item.id===profile && item.modality===modality) &&
                <button className={buttonStyle} disabled={working} onClick={()=>{
                    if(window.confirm('Delete this local recognition enrollment?')){
                        reset();request('people_remove_enrollment',{profile_id:profile,modality,approved:true});
                    }
                }}>Delete enrollment</button>}
            <p>{count}/3 samples. {modality==='voice'?prompts[count]:['Look straight at the camera.','Turn slightly left.','Turn slightly right.'][count]}</p>
        </div>}
        <video ref={preview} muted playsInline autoPlay hidden={active!=='Camera active'} className="max-h-48 rounded"/>
        {active && <p role="status">{active}</p>}
        {error && <p role="alert">{error}</p>}
        <div className="flex flex-wrap gap-2">
            {(mode==='test'||modality==='face') && <button className={buttonStyle} disabled={!canCapture||!enabled('face')} onClick={()=>startCapture('face')}>Open camera</button>}
            {(mode==='test'||modality==='voice') && <button className={buttonStyle} disabled={!canCapture||!enabled('voice')} onClick={()=>startCapture('voice')}>Record phrase</button>}
            {active==='Camera active' && <button className={buttonStyle} onClick={captureFace}>Capture face</button>}
            {active && <button className={buttonStyle} onClick={stopCapture}>Stop capture</button>}
            {mode==='enroll' && <button className={buttonStyle} disabled={working||!consent||count!==3} onClick={()=>{
                const batch=samples.current;reset();setConsent(false);
                request('people_enroll',{profile_id:profile,modality,samples:batch,consent:true});
            }}>Save enrollment</button>}
            {mode==='test' && <button className={buttonStyle} disabled={working||!count||Boolean(active)||status?.paused} onClick={()=>{
                const batch=testSamples.current;reset();setMatch(null);request('people_recognize',{samples:batch});
            }}>Check match</button>}
        </div>
        {match && <div aria-live="polite">
            <strong>{match.name}</strong> {match.pronunciation} {match.relationship}
            {match.notes && <p>{match.notes}</p>}
            {match.reason && <p>{match.reason}. Confirm who is present.</p>}
            <label>Confirm or correct this result <select value={match.confirmed ? match.id : ''} onChange={event=>{
                const person=profiles.find(item=>item.id===event.target.value);
                if(person) setMatch({...person,confirmed:true});
            }}>
                <option value="">Select a profile</option>
                {profiles.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
            </select></label>
        </div>}
    </section>;
}

function localCaptureAllowed(){
    const detail={allowed:false};
    window.dispatchEvent(new CustomEvent('spark:people-capture-check',{detail}));
    return detail.allowed;
}
