import React, {useEffect, useMemo, useRef, useState} from 'react';
import {layoutBrain, voiceBands, NODE_COLORS, SPECTRUM_COLORS} from '../utils/brainGalaxy.mjs';
import {computeSpeakPower, drawJarvisSpeakOrb} from '../utils/jarvisSpeakOrb.mjs';
import {createFullBrainRenderer} from '../utils/fullBrainRenderer.mjs';

export default function Visualizer({graph, graphError='', getSpectrum, isListening=false, intensity=0, width=600, height=400, active=true, interactive=true}) {
    const mount=useRef(null), topology=useRef(null), host=useRef(null), caption=useRef(null);
    const signal=useRef({getSpectrum,isListening,intensity});
    const [unavailable,setUnavailable]=useState(false);
    const [hover,setHover]=useState(null);
    const model=useMemo(()=>layoutBrain(graph),[graph]);
    useEffect(()=>{signal.current={getSpectrum,isListening,intensity};},[getSpectrum,isListening,intensity]);
    useEffect(()=>{
        if(!active)return undefined;
        const canvas=mount.current, element=host.current;
        const ctx=canvas.getContext('2d',{alpha:true});
        if(!ctx){setUnavailable(true);return undefined;}
        const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');
        const full=Boolean(graph?.full);
        const gpu=full?createFullBrainRenderer(topology.current,model):null;
        const featured=model.nodes.flatMap((node,index)=>node.featured?[index]:[]);
        const flows=model.edges.filter(edge=>edge.kind==='data-flow');
        const points=model.nodes.map(()=>({x:0,y:0,z:0,size:0}));
        const stars=Array.from({length:360},(_,i)=>({
            angle:i*2.39996323, radius:.18+Math.sqrt((i+.5)/360)*1.9,
            z:Math.sin(i*9.41)*.8, size:.35+(i%5)*.22
        }));
        const pointer={x:0,y:0,tx:0,ty:0}, bands=[0,0,0,0], pulses=[];
        const rotation={yaw:0, pitch:0, targetYaw:0, targetPitch:0, idle:0};
        let drag=null, projectFrame=null, zoom=1, zoomTarget=1, highlightedEdges=[];
        let w=1,h=1,frame=0,last=0,elapsed=0,lastPulse=-1,selected=-1;
        const resize=()=>{
            const b=canvas.getBoundingClientRect();w=Math.max(1,b.width);h=Math.max(1,b.height);
            const dpr=Math.min(window.devicePixelRatio||1,1.5);
            canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);
            if(topology.current){
                topology.current.width=canvas.width;
                topology.current.height=canvas.height;
            }
        };
        const observer=new ResizeObserver(resize);observer.observe(canvas);resize();
        const move=e=>{
            if(drag?.id===e.pointerId){
                rotation.targetYaw+=(e.clientX-drag.x)*.003;
                rotation.targetPitch=Math.max(-1,Math.min(1,rotation.targetPitch+(e.clientY-drag.y)*.003));
                drag.x=e.clientX;
                drag.y=e.clientY;
                return;
            }
            const b=canvas.getBoundingClientRect();
            pointer.tx=(e.clientX-b.left)/b.width-.5;pointer.ty=(e.clientY-b.top)/b.height-.5;
            const x=e.clientX-b.left,y=e.clientY-b.top;
            let hit=-1, distance=full?36:144;
            if(full&&projectFrame){
                model.nodes.forEach((node,index)=>{
                    const p=projectFrame(node.x,node.y,node.z);
                    const square=(p.x-x)**2+(p.y-y)**2;
                    const score=node.featured?square/4:square;
                    if(score<distance){hit=index;distance=score;}
                });
            }else{
                hit=points.findIndex(p=>(p.x-x)**2+(p.y-y)**2<distance);
            }
            if(hit!==selected){
                selected=hit;
                highlightedEdges=full&&hit>=0?model.edges.filter(edge=>(edge.s===hit||edge.t===hit)&&edge.kind!=='data-flow'):[];
                setHover(hit<0?null:model.nodes[hit]);
            }
        };
        const leave=()=>{pointer.tx=pointer.ty=0;selected=-1;highlightedEdges=[];setHover(null);};
        const beginDrag=e=>{
            if(!interactive||!e.isPrimary||e.button!==0)return;
            canvas.setPointerCapture(e.pointerId);
            drag={id:e.pointerId,x:e.clientX,y:e.clientY};
            canvas.dataset.dragging='true';
            leave();
        };
        const endDrag=e=>{
            if(drag?.id!==e.pointerId)return;
            drag=null;
            delete canvas.dataset.dragging;
        };
        const rotateWithKeys=e=>{
            if(!interactive)return;
            const direction={ArrowLeft:[-.14,0],ArrowRight:[.14,0],ArrowUp:[0,-.12],ArrowDown:[0,.12]}[e.key];
            if(!direction)return;
            e.preventDefault();
            rotation.targetYaw+=direction[0];
            rotation.targetPitch=Math.max(-1,Math.min(1,rotation.targetPitch+direction[1]));
        };
        const zoomWithWheel=e=>{
            if(!full||!interactive||e.ctrlKey)return;
            e.preventDefault();
            zoomTarget=Math.max(.65,Math.min(8,zoomTarget*Math.exp(-e.deltaY*.0015)));
        };
        const listeners={pointermove:move,pointerleave:leave,pointerdown:beginDrag,
            pointerup:endDrag,pointercancel:endDrag,lostpointercapture:endDrag,keydown:rotateWithKeys,wheel:zoomWithWheel};
        for(const [event,handler] of Object.entries(listeners))canvas.addEventListener(event,handler,false);
        const draw=now=>{
            frame=requestAnimationFrame(draw);
            if(document.hidden||now-last<(full&&!gpu?90:33))return;
            const dt=Math.min((now-last)/1000,.05);last=now;
            if(!reduced.matches)elapsed+=dt;
            const t=elapsed;
            const measured=voiceBands(signal.current.isListening?signal.current.getSpectrum?.():null);
            for(let i=0;i<4;i++)bands[i]+=(measured[i]-bands[i])*.24;
            const energy=Math.max(...bands);
            if(!full && !reduced.matches && signal.current.isListening && energy>.07 && t-lastPulse>3){
                pulses.push({at:t,band:bands.indexOf(energy),power:energy});
                lastPulse=t;
            }
            while(pulses.length && t-pulses[0].at>8)pulses.shift();
            pointer.x+=(pointer.tx-pointer.x)*.055;pointer.y+=(pointer.ty-pointer.y)*.055;
            const px=reduced.matches?0:pointer.x,py=reduced.matches?0:pointer.y;
            element.style.setProperty('--galaxy-look-x',`${-py*13}deg`);
            element.style.setProperty('--galaxy-look-y',`${px*17}deg`);
            element.style.setProperty('--galaxy-voice',String(1+energy*.055));
            if(!drag&&!reduced.matches)rotation.idle+=dt*.016;
            const rotationEase=reduced.matches?1:1-Math.exp(-dt*7);
            zoom+=(zoomTarget-zoom)*rotationEase;
            const scale=Math.min(w*.35,h*.35)*zoom, cx=w*.5,cy=h*.47;
            rotation.yaw+=(rotation.targetYaw-rotation.yaw)*rotationEase;
            rotation.pitch+=(rotation.targetPitch-rotation.pitch)*rotationEase;
            const yaw=rotation.idle+rotation.yaw+px*.09,tilt=rotation.pitch+py*.08;
            const angles=[Math.cos(yaw),Math.sin(yaw),Math.cos(tilt),Math.sin(tilt)];
            const project=(x,y,z)=>{
                const a=x*angles[0]-z*angles[1],b=x*angles[1]+z*angles[0];
                const yy=y*angles[2]-b*angles[3],zz=y*angles[3]+b*angles[2];
                const perspective=3.8/(3.8-zz);
                return {x:cx+a*scale*perspective+px*13,y:cy+yy*scale*perspective+py*9,z:zz};
            };
            projectFrame=project;
            ctx.clearRect(0,0,w,h);
            ctx.globalCompositeOperation='lighter';
            // Decorative star field. Knowledge nodes and links below come only
            // from the supplied Atlas graph, never from generated connections.
            for(let i=0;i<stars.length;i++){
                const s=stars[i],a=s.angle+t*.012*(i%2?1:-1);
                const p=project(Math.cos(a)*s.radius,Math.sin(a)*s.radius*.68,s.z);
                ctx.fillStyle=`rgba(${i%4===0?'180,150,255':'150,208,244'},${.12+(i%11)/35})`;
                ctx.beginPath();ctx.arc(p.x,p.y,s.size,0,Math.PI*2);ctx.fill();
            }
            // Inclined orbital trails revolve in depth around the wordmark.
            for(let orbit=0;orbit<3;orbit++){
                ctx.strokeStyle=['#748aff18','#49d9ff20','#cf7eff15'][orbit];ctx.lineWidth=.35;ctx.beginPath();
                for(let k=0;k<=100;k++){
                    const a=k/100*Math.PI*2+t*(.008+orbit*.002),r=.72+orbit*.23;
                    const p=project(Math.cos(a)*r,Math.sin(a)*r*(.3+orbit*.14),Math.sin(a+orbit)*.5);
                    if(k===0)ctx.moveTo(p.x,p.y);else ctx.lineTo(p.x,p.y);
                }ctx.stroke();
                const a=t*(.035+orbit*.012)+orbit*2;
                const p=project(Math.cos(a)*(1+orbit*.14),Math.sin(a)*(.35+orbit*.14),Math.sin(a+orbit)*.5);
                ctx.fillStyle=['#86a6ff','#8ff6e5','#f6b2ff'][orbit];ctx.beginPath();ctx.arc(p.x,p.y,.9,0,Math.PI*2);ctx.fill();
            }
            const drawFullPoint=i=>{
                const n=model.nodes[i];
                points[i]={...project(n.x,n.y,n.z),size:n.featured?2.5:1};
            };
            if(full){
                const rendered=gpu?.draw({width:w,height:h,scale,cx,cy,px,py,rotation:angles});
                if(!rendered){
                    for(let i=0;i<model.nodes.length;i++)drawFullPoint(i);
                    ctx.beginPath();
                    for(const {s,t} of model.edges){
                        ctx.moveTo(points[s].x,points[s].y);
                        ctx.lineTo(points[t].x,points[t].y);
                    }
                    ctx.strokeStyle='#70a6da29';ctx.lineWidth=.3;ctx.stroke();
                    for(const [group,type] of model.groups.entries()){
                        ctx.fillStyle=NODE_COLORS[type]||'#a4c9de';
                        ctx.globalAlpha=.45;
                        model.nodes.forEach((node,index)=>{
                            if(node.group===group)ctx.fillRect(points[index].x,points[index].y,.75,.75);
                        });
                    }
                    ctx.globalAlpha=1;
                }
                for(const i of featured)drawFullPoint(i);
                for(const {s,t} of [...flows,...highlightedEdges]){
                    drawFullPoint(s);
                    drawFullPoint(t);
                }
                if(selected>=0)drawFullPoint(selected);
            }else model.nodes.forEach((n,i)=>{
                const a=n.group/Math.max(1,model.groups.length)*Math.PI*2;
                const gx=Math.cos(a)*.92,gy=Math.sin(a)*.59;
                const expansion=1+bands[n.group%4]*.14;
                const self=t*(.012+n.group*.002),dx=(n.x-gx)*expansion,dz=n.z*expansion;
                const p=project(gx+dx*Math.cos(self)-dz*Math.sin(self),gy+(n.y-gy)*expansion,dx*Math.sin(self)+dz*Math.cos(self));
                points[i]={...p,size:n.size*(1+(p.z+1)*.18)+Math.min(n.degree,12)*.11};
            });
            for(const e of full?[...flows,...highlightedEdges]:model.edges){
                const a=points[e.s],b=points[e.t];
                const highlighted=selected===e.s||selected===e.t;
                ctx.strokeStyle=highlighted?'#b8f2ff88':(e.kind==='data-flow'?'#91e4ab78':'#70a6da29');ctx.lineWidth=highlighted?.6:.3;
                ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();
                // A voice-triggered wave advances hop by hop along real edges.
                for(const pulse of pulses){
                    const progress=(t-pulse.at)*.36-e.hop*.14;
                    if(progress<0||progress>1)continue;
                    const start=a, end=b;
                    const x=start.x+(end.x-start.x)*progress,y=start.y+(end.y-start.y)*progress;
                    ctx.strokeStyle=SPECTRUM_COLORS[pulse.band];ctx.globalAlpha=.28+pulse.power*.22;
                    ctx.lineWidth=.38;ctx.beginPath();
                    ctx.moveTo(start.x+(end.x-start.x)*Math.max(0,progress-.05),start.y+(end.y-start.y)*Math.max(0,progress-.05));ctx.lineTo(x,y);ctx.stroke();
                    ctx.fillStyle=SPECTRUM_COLORS[pulse.band];ctx.beginPath();ctx.arc(x,y,.6+pulse.power*.3,0,Math.PI*2);ctx.fill();ctx.globalAlpha=1;
                }
            }
            const drawNode=(p,i)=>{
                const n=model.nodes[i],color=NODE_COLORS[n.type]||'#a4c9de';
                const boost=bands[n.group%4];
                ctx.globalAlpha=.55+Math.min(.45,(p.z+1)*.14+boost*.5);ctx.fillStyle=color;
                ctx.beginPath();ctx.arc(p.x,p.y,p.size+boost*3,0,Math.PI*2);ctx.fill();
                ctx.globalAlpha=.09+boost*.13;ctx.beginPath();ctx.arc(p.x,p.y,p.size*3+boost*7,0,Math.PI*2);ctx.fill();ctx.globalAlpha=1;
            };
            if(full){
                for(const i of featured)drawNode(points[i],i);
                if(selected>=0&&!model.nodes[selected].featured)drawNode(points[selected],selected);
            }else points.forEach(drawNode);
            const occupied=[{x:cx-175,y:cy-65,w:350,h:140}];
            const labelIndices=full?(selected>=0&&!model.nodes[selected].featured?[selected,...featured]:featured):model.nodes.map((_,i)=>i);
            const labels=labelIndices.map(i=>({n:model.nodes[i],i})).filter(({n,i})=>n.featured||n.degree>8||i===selected)
                .sort((a,b)=>Number(b.i===selected)-Number(a.i===selected)||
                    Number(b.n.type==='operation')-Number(a.n.type==='operation')||
                    Number(Boolean(b.n.featured))-Number(Boolean(a.n.featured))||b.n.degree-a.n.degree).slice(0,24);
            ctx.font='10px Segoe UI';ctx.fillStyle='#b6cfdfb0';
            for(const {n,i} of labels){
                const p=points[i],text=n.label.slice(0,27);
                const box={x:p.x+p.size+6,y:p.y-8,w:ctx.measureText(text).width+7,h:17};
                if(box.x<15||box.x+box.w>w-15||box.y<20||occupied.some(b=>box.x<b.x+b.w&&box.x+box.w>b.x&&box.y<b.y+b.h&&box.y+box.h>b.y))continue;
                occupied.push(box);
                ctx.fillStyle=n.featured?NODE_COLORS[n.type]:'#b6cfdfb0';
                ctx.fillText(text,box.x,box.y+11);
            }
            // Frequency bars are actual measured band energies, silent at rest.
            for(let i=0;i<4;i++){
                ctx.fillStyle=SPECTRUM_COLORS[i];ctx.globalAlpha=.4+bands[i]*.6;
                for(let k=0;k<7;k++){
                    const bar=Math.max(1,bands[i]*(11-Math.abs(k-3)*1.7));
                    ctx.fillRect(cx-49+i*28+k*3,cy+Math.min(w,h)*.12-bar,1.5,bar);
                }
            }
            // Spinning JARVIS-style HUD reactor orb driven by speech intensity & bands.
            const speakPower = computeSpeakPower(signal.current.intensity, bands);
            drawJarvisSpeakOrb(ctx, cx, cy, Math.min(w, h) * 0.31, t, speakPower, bands, reduced.matches);
            ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';
            if(caption.current)caption.current.textContent=unavailable?'Visualization unavailable':signal.current.isListening?(energy>.025?'Speaking':'Listening…'):'Standby';
        };
        frame=requestAnimationFrame(draw);
        return ()=>{
            cancelAnimationFrame(frame);
            observer.disconnect();
            for(const [event,handler] of Object.entries(listeners))canvas.removeEventListener(event,handler);
            if(drag&&canvas.hasPointerCapture(drag.id))canvas.releasePointerCapture(drag.id);
            delete canvas.dataset.dragging;
            gpu?.dispose();
        };
    },[active,interactive,model,graph?.full]);
    return <div ref={host} className={`spatial-core brain-galaxy${graph?.full?' brain-galaxy-full':''}`} style={{width,height}}>
        <div className="galaxy-nebula" aria-hidden="true"/>
        {graph?.full&&<canvas ref={topology} className="spatial-core-scene galaxy-topology" aria-hidden="true"/>}
        <canvas ref={mount} className="spatial-core-scene"
            data-interactive={active&&interactive?'true':undefined}
            tabIndex={active&&interactive?0:undefined}
            aria-hidden={!active||!interactive}
            aria-label={`Brain Map. Drag or use the arrow keys to rotate.${graph?.full?' Scroll to zoom.':''}`}/>
        <div className="galaxy-wordmark" aria-label="SPARK"><div className="galaxy-wordmark-depth" aria-hidden="true">{[0,1,2,3,4,5].map(i=><span key={i} style={{transform:`translateZ(${-i*2}px)`}}>SPARK</span>)}</div><strong>SPARK</strong><small>NEURAL UNIVERSE</small></div>
        {hover&&<div className="galaxy-node-detail"><strong>{hover.label}</strong><span>{hover.type} · {hover.degree} connections</span></div>}
        <div className="galaxy-provenance">
            {graph?.nodes?.length?`${graph.source} · ${graph.nodes.length.toLocaleString()} nodes · ${graph.edges.length.toLocaleString()} links`:graphError||'No brain graph loaded'}
            {graph?.kind==='graphify'&&<div className="galaxy-map-key" aria-label="Brain Map legend">
                {Object.entries({operation:'Agent operations',integration:'Connectors',data:'Data sources',analytics:'Business analytics'}).map(([type,label])=>(
                    <span key={type} style={{color:NODE_COLORS[type]}}>{label}</span>
                ))}
            </div>}
        </div>
        <span ref={caption} className="spatial-core-caption">{unavailable?'Visualization unavailable':'Standby'}</span>
        <div className="galaxy-frequency-key" aria-label="Voice frequency colours">{['80–300 Hz','300–1500 Hz','1.5–5 kHz','5–10 kHz'].map((label,i)=><span key={label} style={{color:SPECTRUM_COLORS[i]}}>{label}</span>)}</div>
    </div>;
}
