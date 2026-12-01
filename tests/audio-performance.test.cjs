const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname,'..');
const read = p => fs.readFileSync(path.join(root,p),'utf8');

test('large raw PCM arrays are not serialized to Socket.IO solely for animations',()=>{
 const server=read('backend/server.py');
 const app=read('src/App.jsx');
 assert.doesNotMatch(server,/list\(data_bytes\)/);
 assert.match(server,/audio_level/);
 assert.match(app,/socket\.on\('audio_level'/);
 assert.doesNotMatch(app,/socket\.on\('audio_data'/);
});
test('visualizer consumes existing capture at a throttled canvas cadence without main-App meter state',()=>{
 const app=read('src/App.jsx');
 const visualizer=read('src/components/Visualizer.jsx');
 const bridge=read('src/audio/BrowserEchoAudio.mjs');
 assert.doesNotMatch(app,/startMicVisualizer|setMicAudioData|TopAudioBar/);
 assert.match(app,/audioBridgeRef\.current\?\.readSpectrum\(\)/);
 assert.match(bridge,/readSpectrum\(\)/);
 assert.match(visualizer,/if\(document\.hidden\|\|now-last<33\)return/);
 const draw=visualizer.slice(visualizer.indexOf('const draw=now=>'),visualizer.indexOf('frame=requestAnimationFrame(draw);\n        return'));
 assert.doesNotMatch(draw,/\bset(?:Hover|Unavailable|MicAudioData|AiAudioData)\s*\(/);
});
test('Gemini turn completion does not delete queued speaker audio',()=>{
 const spark=read('backend/spark.py');
 const section=spark.slice(spark.indexOf('# Turn/Response Loop Finished'),spark.indexOf('async def play_audio'));
 assert.doesNotMatch(section,/audio_in_queue\.get_nowait\(\)/);
 assert.match(spark,/def clear_audio_queue/); // explicit interruption still supported
});
