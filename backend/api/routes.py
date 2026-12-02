import base64
import json
import tempfile
from pathlib import Path

from fastapi import (
    APIRouter,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, Field

from backend.agent.agent import run_agent
from backend.voice.stt import speech_to_text
from backend.voice.tts import text_to_speech


router = APIRouter()


# ============================================================
# HEALTH CHECK
# ============================================================

@router.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


# ============================================================
# VOICE WEBSOCKET
# ============================================================

@router.websocket("/voice")
async def voice_websocket(websocket: WebSocket):
    """
    Voice communication endpoint.

    Receives audio bytes through WebSocket, converts the audio
    to text using faster-whisper, sends the text to the existing
    booking agent using the Streamlit conversation session_id,
    converts the agent response to speech using Piper, and sends
    the response back through WebSocket.
    """

    await websocket.accept()

    # --------------------------------------------------------
    # The frontend will provide the real Streamlit session_id
    # through a session_init message.
    #
    # Keep a fallback for compatibility if an older client
    # connects without sending session_init.
    # --------------------------------------------------------

    session_id = "voice-default"

    await websocket.send_json(
        {
            "type": "session_ready",
            "message": "Voice session connected."
        }
    )

    try:

        while True:

            message = await websocket.receive()

            # ------------------------------------------------
            # Handle client disconnect
            # ------------------------------------------------

            if message.get("type") == "websocket.disconnect":

                print(
                    "Voice client disconnected."
                )

                break

            # ------------------------------------------------
            # Text/control messages
            # ------------------------------------------------

            if message.get("text") is not None:

                text = message["text"].strip()

                if not text:
                    continue

                # ------------------------------------------------
                # SESSION INITIALIZATION
                # ------------------------------------------------
                #
                # Expected message:
                #
                # {
                #     "type": "session_init",
                #     "session_id": "..."
                # }
                #
                # This connects the voice conversation to the
                # same session used by the Streamlit text chat.
                # ------------------------------------------------

                try:

                    control_message = json.loads(text)

                except json.JSONDecodeError:

                    control_message = None

                if (
                    isinstance(control_message, dict)
                    and control_message.get("type")
                    == "session_init"
                ):

                    requested_session_id = str(
                        control_message.get(
                            "session_id",
                            ""
                        )
                    ).strip()

                    if not requested_session_id:

                        await websocket.send_json(
                            {
                                "type": "error",
                                "message": (
                                    "A valid session_id is required "
                                    "for the voice session."
                                )
                            }
                        )

                        continue

                    session_id = requested_session_id

                    print(
                        "VOICE SESSION:",
                        session_id
                    )

                    await websocket.send_json(
                        {
                            "type": "session_initialized",
                            "session_id": session_id
                        }
                    )

                    continue

                # ------------------------------------------------
                # Other text/control messages
                # ------------------------------------------------

                await websocket.send_json(
                    {
                        "type": "control_received",
                        "message": text
                    }
                )

                continue

            # ------------------------------------------------
            # Binary audio data
            # ------------------------------------------------

            if message.get("bytes") is not None:

                audio_bytes = message["bytes"]

                # ------------------------------------------------
                # Save received audio temporarily
                # ------------------------------------------------

                with tempfile.NamedTemporaryFile(
                    suffix=".wav",
                    delete=False
                ) as temp_file:

                    temp_file.write(
                        audio_bytes
                    )

                    audio_path = Path(
                        temp_file.name
                    )

                try:

                    # --------------------------------------------
                    # SPEECH TO TEXT
                    # --------------------------------------------

                    user_text = speech_to_text(
                        audio_path
                    )

                    print(
                        "VOICE USER:",
                        user_text
                    )

                    print(
                        "VOICE SESSION:",
                        session_id
                    )

                    # --------------------------------------------
                    # EXISTING BOOKING AGENT
                    #
                    # IMPORTANT:
                    # Use the session_id supplied by Streamlit
                    # instead of the hardcoded "voice-default".
                    # --------------------------------------------

                    response = run_agent(
                        user_text,
                        session_id=session_id
                    )

                    print(
                        "VOICE AGENT:",
                        response
                    )

                    # --------------------------------------------
                    # TEXT TO SPEECH
                    # --------------------------------------------

                    with tempfile.NamedTemporaryFile(
                        suffix=".wav",
                        delete=False
                    ) as output_file:

                        output_audio_path = Path(
                            output_file.name
                        )

                    try:

                        text_to_speech(
                            response,
                            output_audio_path
                        )

                        response_audio = (
                            output_audio_path.read_bytes()
                        )

                    finally:

                        if output_audio_path.exists():

                            output_audio_path.unlink()

                    # --------------------------------------------
                    # SEND VOICE RESPONSE
                    # --------------------------------------------

                    await websocket.send_json(
                        {
                            "type": "voice_response",
                            "text": response,
                            "audio": base64.b64encode(
                                response_audio
                            ).decode("utf-8")
                        }
                    )

                    print(
                        "VOICE RESPONSE SENT"
                    )

                finally:

                    if audio_path.exists():

                        audio_path.unlink()


    except WebSocketDisconnect:

        print(
            "Voice session disconnected."
        )


# ============================================================
# CHAT REQUEST
# ============================================================

class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        description="A non-empty customer message."
    )

    session_id: str = Field(
        default="default",
        min_length=1,
        description="Isolated conversation session identifier."
    )


# ============================================================
# RESET REQUEST
# ============================================================

class ResetRequest(BaseModel):
    session_id: str = Field(
        default="default",
        min_length=1,
        description="Conversation session to clear."
    )


# ============================================================
# CHAT ENDPOINT
# ============================================================

@router.post("/chat")
def chat(request: ChatRequest):

    if not request.message.strip():

        raise HTTPException(
            status_code=422,
            detail="Message must not be empty."
        )

    try:

        # --------------------------------------------------------
        # Run the existing booking agent
        # --------------------------------------------------------

        response = run_agent(
            request.message,
            session_id=request.session_id
        )

        # --------------------------------------------------------
        # Generate speech from the agent response
        # --------------------------------------------------------

        with tempfile.NamedTemporaryFile(
            suffix=".wav",
            delete=False
        ) as temp_file:

            audio_path = Path(
                temp_file.name
            )

        try:

            text_to_speech(
                response,
                audio_path
            )

            audio_bytes = audio_path.read_bytes()

            audio_base64 = base64.b64encode(
                audio_bytes
            ).decode("utf-8")

        finally:

            if audio_path.exists():

                audio_path.unlink()

    except Exception:

        raise HTTPException(
            status_code=503,
            detail=(
                "The booking service is currently unavailable. "
                "Please try again shortly."
            )
        )

    return {
        "response": response,
        "audio": audio_base64
    }


# ============================================================
# RESET ENDPOINT
# ============================================================

@router.post("/reset")
def reset(request: ResetRequest | None = None):

    from backend.agent.session import session_store

    session_id = (
        request.session_id
        if request
        else "default"
    )

    session_store.clear(
        session_id
    )

    return {
        "status": "success",
        "message": "Conversation reset successfully.",
        "session_id": session_id
    }