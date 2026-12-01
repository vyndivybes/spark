import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const chat = read('./ChatModule.jsx');
const app = read('../App.jsx');
const tools = read('./ToolsModule.jsx');
test('one composer submits text and owns mic and local camera controls', () => {
  assert.match(chat, /<form[^>]*onSubmit=\{handleSend\}/);
  assert.match(chat, /type="submit"/);
  assert.match(chat, /onClick=\{onToggleMicrophone\}/);
  assert.match(chat, /onClick=\{onToggleVideo\}/);
  assert.match(app, /onToggleMicrophone=\{isConnected \? toggleMute : togglePower\}/);
  assert.match(app, /onToggleVideo=\{toggleVideo\}/);
});
test('device menu keeps session stop and does not repeat composer capture buttons', () => {
  assert.match(tools, /onTogglePower/);
  assert.doesNotMatch(tools, /onToggleMute|onToggleVideo/);
  assert.match(chat, /\{deviceTools\}/);
  assert.match(app, /deviceTools=\{!isModularMode \? renderDeviceTools\(true\) : null\}/);
});
test('camera sharing is still a separate explicit action', () => {
  assert.match(app, /onClick=\{toggleCameraSharing\}/);
  assert.match(app, /isCameraSharing \? 'STOP AI VIEW'/);
});

test('camera is mounted once inside the conversation and shares only with explicit approval', () => {
  assert.match(chat, /\{cameraPreview\}/);
  assert.match(app, /cameraPreview=\{renderCameraPreview\(\)\}/);
  assert.equal((app.match(/ref=\{videoRef\}/g)||[]).length, 1);
  assert.match(app, /hidden=\{!isVideoOn\}/);
  assert.match(app, /cameraGenerationRef\.current !== generation/);
  assert.match(app, /cameraGenerationRef\.current\+\+/);
});
test('visualizer consumes existing browser capture without opening a native duplicate stream', () => {
  assert.doesNotMatch(app, /startMicVisualizer|TopAudioBar/);
  assert.match(app, /audioBridgeRef\.current\?\.readSpectrum\(\)/);
  assert.match(app, /spectrumAvailable=\{audioTransport==='browser_aec'\}/);
});
