"""Keep Socket.IO binary packets and their attachments in wire order."""

import asyncio
from contextvars import ContextVar

import socketio


class SparkSocketServer(socketio.AsyncServer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._write_lock = asyncio.Lock()
        self._emitting = ContextVar("spark_socket_emitting", default=False)

    async def emit(self, event, data=None, *args, **kwargs):
        async with self._write_lock:
            token = self._emitting.set(True)
            try:
                # The manager sends attachments using child tasks. Finish the
                # batch even if the originating application task is cancelled.
                sending = asyncio.create_task(super().emit(event, data, *args, **kwargs))
                try:
                    return await asyncio.shield(sending)
                except asyncio.CancelledError:
                    await sending
                    raise
            finally:
                self._emitting.reset(token)

    async def _send_packet(self, eio_sid, pkt):
        # Callback events already hold the lock in the manager's child task.
        if self._emitting.get():
            return await super()._send_packet(eio_sid, pkt)
        async with self._write_lock:
            return await super()._send_packet(eio_sid, pkt)

    async def _handle_eio_message(self, eio_sid, data):
        awaiting_attachment = eio_sid in self._binary_packet
        if awaiting_attachment != isinstance(data, bytes):
            self._binary_packet.pop(eio_sid, None)
            self.logger.debug("Discarded out-of-sequence Socket.IO message")
            return

        try:
            await super()._handle_eio_message(eio_sid, data)
        except (ValueError, TypeError, IndexError, RecursionError):
            self._binary_packet.pop(eio_sid, None)
            self.logger.debug("Discarded invalid Socket.IO message")

    async def _handle_eio_disconnect(self, eio_sid, reason):
        self._binary_packet.pop(eio_sid, None)
        await super()._handle_eio_disconnect(eio_sid, reason)
