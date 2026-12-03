import React, { useEffect, useRef } from 'react';

export function ConversationHistory({messages, onOpenSource, style}) {
    const historyRef = useRef(null);
    useEffect(() => {
        const history = historyRef.current;
        if (history) history.scrollTop = history.scrollHeight;
    }, [messages]);

    return (
        <div
                className="spark-conversation-history flex flex-col gap-3 overflow-y-auto mb-4 scrollbar-hide mask-image-gradient relative z-10"
                style={style}
                ref={historyRef}
            >
                {messages.map((msg, i) => (
                    <div key={i} className="text-sm border-l-2 border-cyan-800/50 pl-3 py-1">
                        <span className="text-cyan-600 font-mono text-xs opacity-70">[{msg.time}]</span> <span className="font-bold text-cyan-300 drop-shadow-sm">{['SPARK','Spark'].includes(msg.sender)?'Spark':['User','You','user'].includes(msg.sender)?'You':msg.sender}</span>
                        <div className="text-gray-300 mt-1 leading-relaxed">{msg.text}</div>
                        {Array.isArray(msg.sources) && msg.sources.length > 0 && (
                            <div className="mt-2 flex flex-col gap-1">
                                {msg.sources.slice(0, 5).map((source, index) => (
                                    <button
                                        key={index}
                                        type="button"
                                        onClick={() => onOpenSource(source.url)}
                                        className="text-left text-xs text-sky-300 hover:text-white underline underline-offset-2 break-words"
                                        title={source.url}
                                    >
                                        {source.title || 'Grounded source'}
                                    </button>
                                ))}
                            </div>
                        )}
                    </div>
                ))}
            </div>
    );
}

export function ConversationComposer({inputValue = '', setInputValue, handleSend}) {
    return (
        <form className="spark-conversation-composer flex gap-2 relative z-10 absolute bottom-4 left-6 right-6"
            onSubmit={handleSend}>
            <input
                type="text"
                value={inputValue}
                onChange={event => setInputValue(event.target.value)}
                placeholder="Ask Spark or describe a task…"
                aria-label="Message Spark"
                className="flex-1 min-w-0 bg-black/40 border border-cyan-700/30 rounded-lg p-3 text-cyan-50 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400/50 placeholder-cyan-800/50"
            />
            <button type="submit" disabled={!inputValue.trim()}
                className="rounded-lg border border-cyan-700/50 px-3 text-cyan-100 hover:bg-cyan-900/40 disabled:opacity-40">Send</button>
        </form>
    );
}

const ChatModule = ({
    messages,
    inputValue,
    setInputValue,
    handleSend,
    onOpenSource,
    isModularMode,
    activeDragElement,
    position,
    width = 672, // default max-w-2xl
    height,
    onMouseDown
}) => {
    return (
        <div
            id="chat"
            onMouseDown={onMouseDown}
            className={`absolute px-6 py-4 pointer-events-auto transition-all duration-200
            backdrop-blur-xl bg-black/40 border border-white/10 shadow-2xl rounded-2xl
            ${isModularMode ? (activeDragElement === 'chat' ? 'ring-2 ring-green-500' : 'ring-1 ring-yellow-500/30') : ''}
        `}
            style={{
                left: position.x,
                top: position.y,
                transform: 'translate(-50%, 0)', // Aligned top-center
                width: width,
                height: height
            }}
        >
            <div className="spark-conversation-heading"><span>Conversation</span><small>Your current session</small></div>

            <ConversationHistory messages={messages.slice(-5)} onOpenSource={onOpenSource}
                style={{ height: height ? `calc(${height}px - 70px)` : '15rem' }}/>
            <ConversationComposer inputValue={inputValue} setInputValue={setInputValue} handleSend={handleSend}/>
            {isModularMode && <div className={`absolute -top-6 left-0 text-xs font-bold tracking-widest ${activeDragElement === 'chat' ? 'text-green-500' : 'text-yellow-500/50'}`}>CHAT MODULE</div>}
        </div>
    );
};

export default ChatModule;
