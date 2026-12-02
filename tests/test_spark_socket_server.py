import asyncio

import pytest
import socketio
from socketio import packet

from spark_socket_server import SparkSocketServer


@pytest.mark.asyncio
async def test_binary_emission_keeps_attachments_ahead_of_concurrent_text(monkeypatch):
    server = SparkSocketServer(async_mode="asgi")
    output = []
    header_sent = asyncio.Event()
    release_attachment = asyncio.Event()

    async def emit(self, event, data, **kwargs):
        output.append(event)
        if event == "browser_audio":
            header_sent.set()
            await release_attachment.wait()
            output.append(data)

    async def send_packet(self, sid, message):
        output.append(message.data)

    monkeypatch.setattr(socketio.AsyncServer, "emit", emit)
    monkeypatch.setattr(socketio.AsyncServer, "_send_packet", send_packet)
    audio = asyncio.create_task(server.emit("browser_audio", b"PCM"))
    await header_sent.wait()
    text = asyncio.create_task(server.emit("transcription", {"text": "ready"}))
    ack = asyncio.create_task(server._send_packet("peer", packet.Packet(packet.ACK, data=[])))
    await asyncio.sleep(0)
    release_attachment.set()
    await asyncio.gather(audio, text, ack)
    assert output == ["browser_audio", b"PCM", "transcription", []]

@pytest.mark.asyncio
async def test_rejected_message_clears_only_its_pending_attachments(monkeypatch):
    server = SparkSocketServer(async_mode="asgi")
    unaffected = object()
    server._binary_packet.update({"peer": object(), "other": unaffected})
    handled = []

    async def receive(self, sid, data):
        if data == b"rejected":
            raise ValueError("Decoder rejected an attachment")
        handled.append((sid, data))

    monkeypatch.setattr(socketio.AsyncServer, "_handle_eio_message", receive)

    await server._handle_eio_message("peer", b"rejected")
    await server._handle_eio_message("peer", "next message")

    assert handled == [("peer", "next message")]
    assert server._binary_packet == {"other": unaffected}


@pytest.mark.asyncio
async def test_disconnect_discards_incomplete_attachments(monkeypatch):
    server = SparkSocketServer(async_mode="asgi")
    server._binary_packet["peer"] = object()

    async def disconnect(self, sid, reason):
        assert sid not in self._binary_packet

    monkeypatch.setattr(socketio.AsyncServer, "_handle_eio_disconnect", disconnect)

    await server._handle_eio_disconnect("peer", server.reason.CLIENT_DISCONNECT)
