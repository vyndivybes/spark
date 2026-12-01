import React, {useEffect, useRef, useState} from 'react';
import {Settings, Power, Hand, Lightbulb, Printer, Globe, Box, MoreHorizontal, X} from 'lucide-react';

export default function ToolsModule(props) {
    const [expanded,setExpanded]=useState(false);
    const root=useRef(null);
    useEffect(()=>{
        if(!expanded)return undefined;
        const outside=event=>{if(!root.current?.contains(event.target))setExpanded(false);};
        const escape=event=>{if(event.key==='Escape'){setExpanded(false);root.current?.querySelector('[aria-controls="cockpit-device-tools"]')?.focus();}};
        document.addEventListener('pointerdown',outside);document.addEventListener('keydown',escape);
        return ()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape);};
    },[expanded]);
    const devices=[
        [props.isConnected?'End voice session':'Start voice session',Power,props.onTogglePower,props.isConnected],
        ['Settings',Settings,props.onToggleSettings,props.showSettings],
        ['Hand tracking',Hand,props.onToggleHand,props.isHandTrackingEnabled],
        ['Lights',Lightbulb,props.onToggleKasa,props.showKasaWindow],
        ['Printers',Printer,props.onTogglePrinter,props.showPrinterWindow],
        ['CAD',Box,props.onToggleCad,props.showCadWindow],
        ['Browser',Globe,props.onToggleBrowser,props.showBrowserWindow],
    ];
    return <div id={props.embedded?undefined:'tools'} ref={root} className={props.embedded?'spatial-dock embedded-device-menu':'spatial-dock'} onMouseDown={props.embedded?undefined:props.onMouseDown} style={props.embedded?undefined:{left:props.position.x,top:props.position.y,transform:'translate(-50%, -50%)',pointerEvents:'auto'}}>
        <div className="spatial-dock-primary">
            <button type="button" aria-label="Device tools" aria-controls="cockpit-device-tools" aria-expanded={expanded} onClick={()=>setExpanded(value=>!value)}>{expanded?<X size={20}/>:<MoreHorizontal size={20}/>}</button>
        </div>
        {expanded&&<div id="cockpit-device-tools" className="spatial-device-tray" aria-label="Device tools">{devices.map(([name,Icon,action,active])=><button type="button" key={name} aria-pressed={Boolean(active)} onClick={()=>{action();setExpanded(false);}}><Icon size={17}/><span>{name}</span></button>)}</div>}
    </div>;
}
