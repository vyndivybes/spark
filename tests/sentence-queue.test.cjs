const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

test('SentenceStreamSplitter splits streaming chunks into complete sentences', async () => {
    const { SentenceStreamSplitter, SequentialSpeechQueue } = await import(
        pathToFileURL(path.resolve(__dirname, '../src/audio/sentenceQueue.mjs')).href
    );
    const splitter = new SentenceStreamSplitter();
    assert.deepEqual(splitter.push('Opening the '), []);
    assert.deepEqual(splitter.push('stage. Adding '), ['Opening the stage.']);
    assert.deepEqual(splitter.push('engines now!'), ['Adding engines now!']);
    assert.deepEqual(splitter.push(' Final note'), []);
    assert.deepEqual(splitter.flush(), ['Final note']);

    const spoken = [];
    const queue = new SequentialSpeechQueue(async (text) => {
        spoken.push(text);
        await new Promise((r) => setTimeout(r, 15));
    });
    queue.enqueue('first');
    queue.enqueue('second');
    queue.interrupt();
    await new Promise((r) => setTimeout(r, 40));
    assert.deepEqual(spoken, ['first']);
});
