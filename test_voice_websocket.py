import asyncio
from pathlib import Path

import websockets


async def test_voice_connection():

    uri = "ws://127.0.0.1:8000/voice"

    async with websockets.connect(uri) as websocket:

        print("Connected to voice WebSocket.")

        # ----------------------------------------------------
        # Receive session confirmation
        # ----------------------------------------------------

        message = await websocket.recv()

        print("SERVER:", message)

        # ----------------------------------------------------
        # Load real microphone recording
        # ----------------------------------------------------

        audio_path = Path("test_microphone.wav")

        if not audio_path.exists():

            raise FileNotFoundError(
                f"Audio file not found: {audio_path}"
            )

        audio_bytes = audio_path.read_bytes()

        print(
            "Sending audio:",
            len(audio_bytes),
            "bytes"
        )

        # ----------------------------------------------------
        # Send audio
        # ----------------------------------------------------

        await websocket.send(audio_bytes)

        print("Audio sent.")

        # ----------------------------------------------------
        # Receive agent response
        # ----------------------------------------------------

        message = await websocket.recv()

        print("SERVER RESPONSE RECEIVED")

        print(message)


asyncio.run(test_voice_connection())