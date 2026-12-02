
import re

class ResponseGate:

    MAX_AUDIO_BYTES = 8 * 1024 * 1024

    def __init__(self):
        self.audio = []
        self.output_chunks = []
        self.input_text = ""
        self.output_text = ""
        self.last_input = ""
        self.last_output = ""
        self.audio_bytes = 0
        self.overflow = False

    @staticmethod
    def merge(current, previous, value):
        if not value or value == previous:
            return current

        if value.startswith(current):
            return value

        return current + value

    def note_input(self, text):
        self.input_text = self.merge(
            self.input_text, self.last_input, text
        )
        self.last_input = text

    def note_output(self, text):
        if text:
            self.output_chunks.append(text)
            self.output_text = self.merge(
                self.output_text, self.last_output, text
            )
            self.last_output = text

    def note_audio(self, data):
        if self.overflow:
            return

        self.audio_bytes += len(data)

        if self.audio_bytes > self.MAX_AUDIO_BYTES:
            self.audio.clear()
            self.overflow = True
            return

        self.audio.append(data)

    def matches(self, expected):
        def normalize(value):
            return re.sub(
                r"\s+", " ", value.strip()
            ).casefold()

        return (
            not self.overflow
            and bool(self.audio)
            and bool(self.output_text)
            and normalize(self.output_text)
            == normalize(expected)
        )
