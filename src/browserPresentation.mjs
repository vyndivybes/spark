// Deterministic and local: no model prompt, site content, or external request can
// generate browser control instructions. React invokes this only for user speech.

export function browserVoiceCommand(transcript) {
    if (!transcript ||
        !['user','you','human'].includes(
            String(transcript.sender || '').toLowerCase()
        )) return null;

    if (typeof transcript.text !== 'string' ||
        transcript.text.length > 240) return null;

    let phrase = transcript.text.toLowerCase()
        .trim()
        .replace(/^(?:i have|i've|i just) opened (?:the )?(?:local chromium website|local chromium browser|local browser|website|web page|browser)[.!]\s*/, '')
        .replace(/[,.!?]/g, ' ')
        .replace(/\s+/g, ' ')
        .trim()
        .replace(/^(?:(?:hey|okay|ok) )?spark\s+/, '')
        .replace(/^(?:please |can you |could you )+/, '');

    if (/^(?:show (?:me|us) the (?:whole|entire) (?:website|web page|page)|scroll (?:to the )?bottom)$/.test(phrase)) {
        return {
            action:'present_scroll',
            direction:'down',
            speed:'slow'
        };
    }

    const scroll = phrase.match(
        /^(?:start |begin )?scroll(?:ing)? (?:the (?:website|web page|page) )?(down|up)(?: (?:the )?(?:website|web page|page))?(?: (slowly|slow|normal|fast|quickly|faster))?$/
    );

    if (scroll) {
        return {
            action:'present_scroll',
            direction:scroll[1],
            speed:/fast|quickly/.test(scroll[2] || '') ?
                'fast' : scroll[2] === 'normal' ?
                'normal' : 'slow'
        };
    }

    if (/^(?:pause(?: here| scrolling)?|hold (?:here|scrolling))$/.test(phrase))
        return {action:'pause_scroll'};

    if (/^(?:resume(?: scrolling)?|continue(?: scrolling)?)$/.test(phrase))
        return {action:'resume_scroll'};

    if (/^(?:stop(?: scrolling)?|end (?:the )?presentation)$/.test(phrase))
        return {action:'stop_scroll'};

    if (/^(?:scroll )?(?:faster|speed up)$/.test(phrase))
        return {action:'speed_up'};

    if (/^(?:scroll )?(?:slower|slow down)$/.test(phrase))
        return {action:'slow_down'};

    if (phrase === 'zoom in') return {action:'zoom_in'};
    if (phrase === 'zoom out') return {action:'zoom_out'};

    return null;
}

export function createBrowserVoiceAccumulator() {
    let utterance = '';
    return {
        push(transcript) {
            if (!transcript || !['user', 'you', 'human'].includes(String(transcript.sender || '').toLowerCase())
                || typeof transcript.text !== 'string') return false;
            if (utterance.length + transcript.text.length > 240) {
                utterance = '';
                return false;
            }
            utterance += transcript.text;
            return true;
        },
        finish() {
            const command = browserVoiceCommand({ sender: 'User', text: utterance });
            utterance = '';
            return command;
        },
        clear() { utterance = ''; },
    };
}
