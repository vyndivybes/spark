import React, { useEffect, useRef } from 'react';
import {Mic, MicOff, Video, VideoOff, ArrowUp} from 'lucide-react';

const ChatModule = ({
    messages,
    inputValue,
    setInputValue,
    handleSend,
    isConnected, isMuted, isVideoOn, cameraPending, cameraPreview, onToggleMicrophone, onToggleVideo, deviceTools,
    onOpenSource,
    isModularMode,
    activeDragElement,
    position,
    width = 672, // default max-w-2xl
    height,
    onMouseDown
}) => {
    const messagesEndRef = useRef(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    return (
        <div
            id="chat"
            onMouseDown={onMouseDown}
            className={`absolute px-6 py-4 pointer-events-auto transition-all duration-200 ${isVideoOn ? 'has-camera' : ''} 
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

            <div
                className="spark-conversation-history flex flex-col gap-3 overflow-y-auto mb-4 scrollbar-hide mask-image-gradient relative z-10"
                style={{ height: height ? `calc(${height}px - 70px)` : '15rem' }}
            >
                {messages.slice(-5).map((msg, i) => (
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
                <div ref={messagesEndRef} />
            </div>

            {cameraPreview}
            <form onSubmit={handleSend} className="spark-conversation-composer unified-composer">
                <input
                    type="text"
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    placeholder="Ask Spark or describe a task…"
                    aria-label="Message Spark"
                    className="flex-1 bg-black/40 border border-cyan-700/30 rounded-lg p-3 text-cyan-50 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400/50 transition-all placeholder-cyan-800/50 backdrop-blur-sm"
                />
                <div className="unified-composer-actions">
                    {deviceTools}
                    <button type="button" className="unified-input-action" onClick={onToggleVideo} aria-label={cameraPending?'Cancel camera request':isVideoOn?'Turn camera off':'Open local camera'} title={cameraPending?'Cancel camera request':isVideoOn?'Turn camera off':'Open local camera'} aria-pressed={isVideoOn} data-pending={cameraPending || undefined}>{isVideoOn?<Video size={19}/>:<VideoOff size={19}/>}</button>
                    <button type="button" className="unified-input-action" onClick={onToggleMicrophone} aria-label={!isConnected?'Start voice session':isMuted?'Unmute microphone':'Mute microphone'} title={!isConnected?'Start voice session':isMuted?'Unmute microphone':'Mute microphone'} aria-pressed={isConnected&&!isMuted}>{isConnected&&!isMuted?<Mic size={19}/>:<MicOff size={19}/>}</button>
                    <button type="submit" className="unified-input-action unified-send" aria-label="Send message" disabled={!inputValue.trim()}><ArrowUp size={19}/></button>
                </div>
            </form>
            {isModularMode && <div className={`absolute -top-6 left-0 text-xs font-bold tracking-widest ${activeDragElement === 'chat' ? 'text-green-500' : 'text-yellow-500/50'}`}>CHAT MODULE</div>}
        </div>
    );
};

export default ChatModule;
