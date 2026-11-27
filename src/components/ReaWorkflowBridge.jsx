import {useEffect} from 'react';
import {getIpcRenderer} from '../utils/electronBridge.mjs';
export default function ReaWorkflowBridge({socket}){
 useEffect(()=>{
  const run=async(data,ack)=>{
   if(typeof ack!=='function')return;
   try{
    if(!data||!['test','open'].includes(data.action))throw Error('Invalid preview operation.');
    const ipc=getIpcRenderer();
    if(!ipc)throw Error('Open the SPARK desktop app for previews.');
    const result=await ipc.invoke('spark:rea-preview',{action:data.action,project:data.project,id:data.id});
    ack({ok:true,message:data.action==='test'?`Hidden browser test ${result.state}; ${result.checks?.length||0} checks.`:'Opened the tested original notes app.'});
   }catch(e){ack({ok:false,message:e.message||'Preview failed.'});}
  };
  socket?.on('rea_workflow_preview',run);return()=>socket?.off('rea_workflow_preview',run);
 },[socket]);
 return null;
}
