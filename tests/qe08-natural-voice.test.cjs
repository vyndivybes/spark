
const {test} = require('node:test');
const assert = require('node:assert/strict');

test('natural browser voice requests', async () => {
    const {browserVoiceCommand} =
        await import('../src/browserPresentation.mjs');

    const say = text =>
        browserVoiceCommand({sender:'User', text});

    for (const phrase of [
        'I have opened the local Chromium website. Scroll down the website slowly.',
        'Spark, please scroll down the website slowly',
        'Scroll the page down slowly',
        'Scroll down slowly'
    ]) {
        assert.deepEqual(say(phrase), {
            action:'present_scroll',
            direction:'down',
            speed:'slow'
        });
    }
});

test('reject indirect and unsafe commands', async () => {
    const {browserVoiceCommand} =
        await import('../src/browserPresentation.mjs');

    for (const phrase of [
        'Do not scroll down',
        'Scroll down and buy everything',
        'Someone told me to scroll down',
        'Click buy now'
    ]) {
        assert.equal(browserVoiceCommand({
            sender:'User', text:phrase
        }), null);
    }

    assert.equal(browserVoiceCommand({
        sender:'SPARK', text:'Scroll down slowly'
    }), null);
});
