import React, {useEffect, useRef, useState} from 'react';
import {Database, GitBranch, Mail, Search, X} from 'lucide-react';

const sources = [
    {id:'graphify', label:'Graphify', icon:GitBranch, placeholder:'Search symbols, repositories or paths'},
    {id:'gmail', label:'Gmail', icon:Mail, placeholder:'Search Gmail, for example has:attachment'},
    {id:'google-drive', label:'Google Drive', icon:Database, placeholder:'Search file names'},
];

export default function CockpitNodes({load, onClose}) {
    const dialog = useRef(null);
    const [source, setSource] = useState(sources[0]);
    const [draft, setDraft] = useState('');
    const [request, setRequest] = useState({query:'', pages:['']});
    const [parent, setParent] = useState(null);
    const [result, setResult] = useState(null);
    const [error, setError] = useState('');
    const cursor = request.pages.at(-1);
    const selected = request.selected;

    useEffect(() => {
        dialog.current.showModal();
    }, []);

    useEffect(() => {
        let current = true;
        setResult(null);
        setError('');
        Promise.resolve().then(() => load({source:source.id, query:request.query, cursor, id:selected?.id || ''}))
            .then(page => {
                if (!current) return;
                if (page.error) setError(page.error);
                else setResult(page);
            }).catch(() => {
                if (current) setError('Could not load these nodes. Check the connection and try again.');
            });
        return () => { current = false; };
    }, [load, source, request, cursor, selected]);

    function selectSource(next) {
        setSource(next);
        setDraft('');
        setParent(null);
        setRequest({query:'', pages:['']});
    }

    return (
        <dialog ref={dialog} className="spark-node-browser" aria-labelledby="spark-node-title"
            onCancel={event => {event.preventDefault(); onClose();}}>
            <header>
                <h2 id="spark-node-title">Brain Map nodes</h2>
                <button type="button" aria-label="Close Brain Map nodes" onClick={onClose}><X size={19}/></button>
            </header>
            <nav aria-label="Node sources">
                {sources.map(({icon: Icon, ...entry}) => (
                    <button type="button" key={entry.id} aria-pressed={source.id===entry.id} onClick={()=>selectSource(entry)}>
                        <Icon size={15}/>{entry.label}
                    </button>
                ))}
            </nav>
            {selected ? (
                <div className="spark-node-selection">
                    <button type="button" onClick={() => {setRequest(parent); setParent(null);}}>Back to results</button>
                    <strong>{selected.label}</strong>
                    <span>{source.id==='gmail'?'Attachments':'Linked nodes'}</span>
                </div>
            ) : (
                <form onSubmit={event => { event.preventDefault(); setRequest({query:draft.trim(), pages:['']}); }}>
                    <input aria-label={source.placeholder} placeholder={source.placeholder} maxLength={500}
                        value={draft} onChange={event=>setDraft(event.target.value)}/>
                    <button type="submit"><Search size={16}/>Search</button>
                </form>
            )}
            <div className="spark-node-notice" role="status">
                {error || (!result ? 'Loading nodes…' : typeof result.total==='number' ?
                    `${result.total.toLocaleString()} nodes` :
                    result.partial ? 'Google returned an incomplete Drive listing.' : `${result.nodes.length} items on this page`)}
            </div>
            <ul className="spark-node-results">
                {result?.nodes.map((node, index) => (
                    <li key={node.id || index}>
                        {!selected && source.id!=='google-drive' ? (
                            <button type="button" onClick={() => {
                                setParent(request);
                                setRequest({query:'', pages:[''], selected:node});
                            }}>
                                <strong>{node.label}</strong>
                                <span>{node.detail}</span>
                            </button>
                        ) : (
                            <div><strong>{node.label}</strong><span>{node.detail}</span></div>
                        )}
                    </li>
                ))}
                {result?.nodes.length===0&&<li>No matching nodes on this page.</li>}
            </ul>
            <footer>
                <button type="button" disabled={request.pages.length===1}
                    onClick={()=>setRequest({...request, pages:request.pages.slice(0,-1)})}>Previous</button>
                <span>Page {request.pages.length}</span>
                <button type="button" disabled={!result?.next}
                    onClick={()=>setRequest({...request, pages:[...request.pages,result.next]})}>Next</button>
            </footer>
        </dialog>
    );
}
