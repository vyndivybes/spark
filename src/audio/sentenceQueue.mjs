/**
 * Incremental sentence splitter and sequential TTS queue for streaming LLM replies.
 */
export class SentenceStreamSplitter {
    constructor() {
        this.buffer = '';
    }

    push(chunk) {
        if (!chunk) return [];
        this.buffer += String(chunk);
        const sentences = [];
        const pattern = /([^.!?\n]+(?:[.!?]+|\n+))(?=\s|$)/g;
        let lastIndex = 0;
        let match;
        while ((match = pattern.exec(this.buffer)) !== null) {
            const text = match[1].trim();
            if (text) sentences.push(text);
            lastIndex = pattern.lastIndex;
        }
        this.buffer = this.buffer.slice(lastIndex).replace(/^\s+/, '');
        return sentences;
    }

    flush() {
        const tail = this.buffer.trim();
        this.buffer = '';
        return tail ? [tail] : [];
    }
}

export class SequentialSpeechQueue {
    constructor(speakFn) {
        this.speakFn = speakFn;
        this.queue = [];
        this.speaking = false;
        this._generation = 0;
    }

    enqueue(sentence) {
        const text = String(sentence || '').trim();
        if (!text) return;
        this.queue.push(text);
        if (!this.speaking) {
            void this._drain();
        }
    }

    interrupt() {
        this._generation += 1;
        this.queue = [];
        this.speaking = false;
    }

    async _drain() {
        const gen = this._generation;
        this.speaking = true;
        try {
            while (this.queue.length > 0 && this._generation === gen) {
                const next = this.queue.shift();
                await this.speakFn(next);
            }
        } finally {
            if (this._generation === gen) {
                this.speaking = false;
            }
        }
    }
}
