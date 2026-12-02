import asyncio
import base64
import json
import uuid

import requests
import streamlit as st
import websockets


# ============================================================
# CONFIGURATION
# ============================================================

API_URL = "http://127.0.0.1:8000"

VOICE_WS_URL = "ws://127.0.0.1:8000/voice"


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Turf Booking Agent",
    page_icon="🏟️",
    layout="centered",
)


# ============================================================
# SESSION STATE
# ============================================================

if "messages" not in st.session_state:
    st.session_state.messages = []


if "session_id" not in st.session_state:
    st.session_state.session_id = str(
        uuid.uuid4()
    )


if "speech_enabled" not in st.session_state:
    st.session_state.speech_enabled = False


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def play_audio(audio_base64):
    """
    Play a base64 encoded WAV response.

    Audio playback is controlled by the speech toggle.
    """

    if not st.session_state.speech_enabled:
        return

    if not audio_base64:
        return

    try:

        audio_bytes = base64.b64decode(
            audio_base64
        )

        st.audio(
            audio_bytes,
            format="audio/wav",
            autoplay=True,
        )

    except Exception as error:

        st.warning(
            f"Unable to play audio: {error}"
        )


# ============================================================
# BOOKING DETAILS
# ============================================================

def extract_booking_details(response):
    """
    Extract booking confirmation information.
    """

    if not response:
        return None

    if "BOOKING CONFIRMED" not in response.upper():
        return None

    details = {}

    for line in response.splitlines():

        line = line.strip()

        if ":" not in line:
            continue

        key, value = line.split(
            ":",
            1
        )

        key = key.strip().lower()

        value = value.strip()

        if key:
            details[key] = value

    return details


# ============================================================
# BOOKING CONFIRMATION
# ============================================================

def display_booking_confirmation(response):

    details = extract_booking_details(
        response
    )

    if not details:
        return

    st.success(
        "BOOKING CONFIRMED"
    )

    booking_id = details.get(
        "booking id"
    )

    resource = details.get(
        "resource"
    )

    booking_date = (
        details.get("date")
        or details.get("booking date")
    )

    booking_time = (
        details.get("time")
        or details.get("start time")
    )

    status = details.get(
        "status"
    )

    total_price = (
        details.get("total price")
        or details.get("price")
    )

    if booking_id:
        st.write(
            f"**Booking ID:** {booking_id}"
        )

    if resource:
        st.write(
            f"**Resource:** {resource}"
        )

    if booking_date:
        st.write(
            f"**Date:** {booking_date}"
        )

    if booking_time:
        st.write(
            f"**Time:** {booking_time}"
        )

    if status:
        st.write(
            f"**Status:** {status}"
        )

    if total_price:
        st.write(
            f"**Total Price:** {total_price}"
        )


# ============================================================
# VOICE WEBSOCKET
# ============================================================

async def send_voice_audio(
    audio_bytes,
    session_id,
):
    """
    Send WAV audio to the existing FastAPI voice endpoint.

    The same Streamlit session_id used by the text chat is
    passed to the voice WebSocket so that voice and text
    conversations share the same agent conversation state.
    """

    async with websockets.connect(
        VOICE_WS_URL,
        max_size=None
    ) as websocket:

        # ----------------------------------------------
        # Receive session_ready
        # ----------------------------------------------

        session_ready_message = await websocket.recv()

        try:

            session_ready_data = json.loads(
                session_ready_message
            )

        except json.JSONDecodeError:

            session_ready_data = {}

        if session_ready_data.get("type") != "session_ready":

            raise RuntimeError(
                "Voice service did not return session_ready."
            )

        # ----------------------------------------------
        # Initialize the SAME session used by Streamlit
        # ----------------------------------------------

        await websocket.send(
            json.dumps(
                {
                    "type": "session_init",
                    "session_id": session_id
                }
            )
        )

        # ----------------------------------------------
        # Receive session initialization confirmation
        # ----------------------------------------------

        session_initialized_message = (
            await websocket.recv()
        )

        try:

            session_initialized_data = json.loads(
                session_initialized_message
            )

        except json.JSONDecodeError:

            raise RuntimeError(
                "Invalid response received while "
                "initializing the voice session."
            )

        if (
            session_initialized_data.get("type")
            != "session_initialized"
        ):

            error_message = (
                session_initialized_data.get(
                    "message",
                    "Unable to initialize voice session."
                )
            )

            raise RuntimeError(
                error_message
            )

        # ----------------------------------------------
        # Send audio
        # ----------------------------------------------

        await websocket.send(
            audio_bytes
        )

        # ----------------------------------------------
        # Receive voice response
        # ----------------------------------------------

        response = await websocket.recv()

        try:

            return json.loads(
                response
            )

        except json.JSONDecodeError:

            raise RuntimeError(
                "Invalid response received from voice service."
            )


# ============================================================
# HEADER
# ============================================================

st.title(
    "🏟️ Turf Booking Agent"
)

st.caption(
    "Your AI assistant for turf and facility bookings"
)


# ============================================================
# RESET BUTTON
# ============================================================

if st.button(
    "↻ New conversation",
    key="new_conversation"
):

    try:

        requests.post(
            f"{API_URL}/reset",
            json={
                "session_id": (
                    st.session_state.session_id
                )
            },
            timeout=10
        )

    except Exception:
        pass

    # ----------------------------------------------
    # Clear frontend conversation
    # ----------------------------------------------

    st.session_state.messages = []

    # ----------------------------------------------
    # Create a new session
    # ----------------------------------------------

    st.session_state.session_id = str(
        uuid.uuid4()
    )

    # ----------------------------------------------
    # Keep TTS muted after reset
    # ----------------------------------------------

    st.session_state.speech_enabled = False

    st.rerun()


# ============================================================
# CHAT HISTORY
# ============================================================

for message in st.session_state.messages:

    role = message.get(
        "role"
    )

    content = message.get(
        "content",
        ""
    )

    with st.chat_message(
        role
    ):

        st.write(
            content
        )


# ============================================================
# CHAT CONTROLS
# ============================================================

st.markdown(
    "### "
)


control_col, input_col = st.columns(
    [0.20, 0.80],
    vertical_alignment="bottom"
)


# ============================================================
# TEXT-TO-SPEECH TOGGLE
# ============================================================

with control_col:

    st.session_state.speech_enabled = st.toggle(
        "🔊 Speak",
        value=st.session_state.speech_enabled,
        key="speech_toggle",
        help=(
            "When enabled, the assistant will "
            "automatically speak its response."
        ),
    )


# ============================================================
# CHAT INPUT
# ============================================================

with input_col:

    prompt = st.chat_input(
        "Message Turf Booking Agent...",
        accept_audio=True,
        audio_sample_rate=16000,
        key="turf_chat_input",
    )


# ============================================================
# PROCESS CHAT INPUT
# ============================================================

if prompt is not None:

    # ========================================================
    # READ TEXT INPUT
    # ========================================================

    user_message = ""

    try:

        user_message = (
            prompt.get("text", "")
            or ""
        ).strip()

    except AttributeError:

        user_message = ""


    # ========================================================
    # READ AUDIO INPUT
    # ========================================================

    voice_audio = None

    try:

        voice_audio = prompt.get(
            "audio"
        )

    except AttributeError:

        voice_audio = None


    # ========================================================
    # AUDIO MESSAGE
    # ========================================================

    if voice_audio is not None:

        with st.spinner(
            "🎙️ Processing your voice..."
        ):

            try:

                audio_bytes = (
                    voice_audio.getvalue()
                )

                # ------------------------------------------
                # IMPORTANT:
                # Pass the SAME session_id used by text chat.
                # ------------------------------------------

                result = asyncio.run(
                    send_voice_audio(
                        audio_bytes,
                        st.session_state.session_id,
                    )
                )

                if result.get(
                    "type"
                ) == "voice_response":

                    response_text = result.get(
                        "text",
                        ""
                    )

                    response_audio = result.get(
                        "audio",
                        ""
                    )

                    # ------------------------------------------
                    # Store user voice message
                    # ------------------------------------------

                    st.session_state.messages.append(
                        {
                            "role": "user",
                            "content": "🎙️ Voice message"
                        }
                    )

                    # ------------------------------------------
                    # Store assistant response
                    # ------------------------------------------

                    if response_text:

                        st.session_state.messages.append(
                            {
                                "role": "assistant",
                                "content": response_text
                            }
                        )

                    # ------------------------------------------
                    # Display user voice message
                    # ------------------------------------------

                    with st.chat_message(
                        "user"
                    ):

                        st.write(
                            "🎙️ Voice message"
                        )

                    # ------------------------------------------
                    # Display assistant response
                    # ------------------------------------------

                    with st.chat_message(
                        "assistant"
                    ):

                        st.write(
                            response_text
                        )

                        # --------------------------------------
                        # Optional TTS playback
                        # --------------------------------------

                        play_audio(
                            response_audio
                        )

                        # --------------------------------------
                        # Booking confirmation
                        # --------------------------------------

                        display_booking_confirmation(
                            response_text
                        )

                else:

                    error_message = result.get(
                        "message",
                        "Unexpected response from voice service."
                    )

                    st.warning(
                        error_message
                    )

            except Exception as error:

                st.error(
                    f"Voice connection failed: {error}"
                )


    # ========================================================
    # TEXT MESSAGE
    # ========================================================

    elif user_message:

        # ----------------------------------------------------
        # Store user message
        # ----------------------------------------------------

        st.session_state.messages.append(
            {
                "role": "user",
                "content": user_message
            }
        )

        # ----------------------------------------------------
        # Display user message
        # ----------------------------------------------------

        with st.chat_message(
            "user"
        ):

            st.write(
                user_message
            )

        # ----------------------------------------------------
        # Backend request
        # ----------------------------------------------------

        try:

            with st.chat_message(
                "assistant"
            ):

                with st.spinner(
                    "Thinking..."
                ):

                    response = requests.post(
                        f"{API_URL}/chat",
                        json={
                            "message": user_message,
                            "session_id": (
                                st.session_state.session_id
                            )
                        },
                        timeout=120
                    )

                # ------------------------------------------------
                # Backend error
                # ------------------------------------------------

                if response.status_code != 200:

                    st.error(
                        "The booking service is currently unavailable."
                    )

                else:

                    data = response.json()

                    assistant_response = data.get(
                        "response",
                        ""
                    )

                    audio_base64 = data.get(
                        "audio",
                        ""
                    )

                    # --------------------------------------------
                    # Text response
                    # --------------------------------------------

                    st.write(
                        assistant_response
                    )

                    # --------------------------------------------
                    # Optional TTS
                    # --------------------------------------------

                    play_audio(
                        audio_base64
                    )

                    # --------------------------------------------
                    # Store assistant message
                    # --------------------------------------------

                    st.session_state.messages.append(
                        {
                            "role": "assistant",
                            "content": assistant_response
                        }
                    )

                    # --------------------------------------------
                    # Booking confirmation
                    # --------------------------------------------

                    display_booking_confirmation(
                        assistant_response
                    )

        except requests.RequestException:

            st.error(
                "Unable to connect to the booking backend."
            )

        except Exception as error:

            st.error(
                f"Unexpected error: {error}"
            )