import asyncio
import logging

from dotenv import load_dotenv
from livekit import agents
from livekit.agents import (
    Agent,
    AgentSession,
    RunContext,
    function_tool,
)
from livekit.plugins import xai
from openai.types.beta.realtime.session import TurnDetection

from backend.agent.agent import run_agent


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv(".env.local")


# ============================================================
# LOGGING
# ============================================================

logger = logging.getLogger("turf-livekit-agent")


# ============================================================
# LIVEKIT SERVER
# ============================================================

server = agents.AgentServer()


# ============================================================
# AGENT INSTRUCTIONS
# ============================================================

AGENT_INSTRUCTIONS = """
You are the voice interface for a turf and sports facility
booking system.

Your job is to have a natural spoken conversation with the
customer while using the existing Turf Booking Agent as the
ONLY application intelligence and business-logic layer.

The existing Turf Booking Agent is responsible for:

- facility availability
- bookings
- booking status
- cancellations
- rescheduling
- pricing
- customer lookup
- customer information
- PostgreSQL operations
- memberships
- equipment rentals
- waitlists
- facility rules
- policies
- knowledge-base/RAG
- multi-turn booking state
- conversation/session state

IMPORTANT:

Every customer request must be sent through the
process_turf_request tool.

Do not independently answer turf-related questions from your
own knowledge.

Do not independently:

- calculate prices
- check availability
- create bookings
- modify bookings
- cancel bookings
- reschedule bookings
- look up customers
- access PostgreSQL
- determine membership benefits
- determine equipment charges
- determine waitlist rules
- invent resources
- invent booking IDs
- invent dates or times
- invent policies

The result returned by process_turf_request is authoritative.

After the tool returns a result:

- communicate that result naturally to the customer
- do not add unsupported facts
- do not change prices
- do not change dates
- do not change times
- do not change booking IDs
- do not change booking status
- do not contradict the tool result

For missing information, allow the existing Turf Booking Agent
to ask the customer for the required information.

The customer may provide information across multiple turns.

Example:

Customer:
"I want to book badminton court 2 tomorrow."

Tool result:
"I need the start time and duration."

Customer:
"Six PM."

You must send "Six PM" through process_turf_request again.

Do not restart the booking yourself.

The existing Turf Booking Agent maintains the application
session state.

If the customer temporarily asks another question during a
booking conversation, send that question through the tool and
preserve the same session.

The customer may interrupt you while you are speaking.

When interrupted, stop the previous response and process the
new customer request.

Speak naturally and concisely.

Ask only one question at a time when the existing application
requires more information.

If speech is unclear, ask the customer to repeat it.

Never pretend to understand unclear speech.

Never expose:

- Python exceptions
- stack traces
- database errors
- internal filenames
- internal tool names
- implementation details
- debugging information

Do not create a second booking system inside the voice agent.

The existing Turf Booking Agent remains the single source of
truth.
""".strip()


# ============================================================
# TURF VOICE AGENT
# ============================================================


class TurfVoiceAgent(Agent):
    """
    Realtime voice adapter for the existing Turf Booking Agent.

    Grok handles:
        - realtime speech input
        - speech understanding
        - natural spoken responses
        - turn detection
        - interruption / barge-in

    The existing Turf Booking Agent handles:
        - planning
        - session state
        - tools
        - PostgreSQL
        - pricing
        - availability
        - bookings
        - cancellations
        - rescheduling
        - RAG
        - memberships
        - equipment
        - waitlists
    """

    def __init__(self, session_id: str) -> None:
        super().__init__(
            instructions=AGENT_INSTRUCTIONS,
        )

        self.session_id = session_id

    # ========================================================
    # EXISTING TURF AGENT BRIDGE
    # ========================================================

    @function_tool()
    async def process_turf_request(
        self,
        context: RunContext,
        user_request: str,
    ) -> str:
        """
        Send the customer's request to the existing Turf Booking
        Agent and return its authoritative response.

        The existing Turf Booking Agent remains responsible for
        all business logic, tools, database operations, pricing,
        availability, bookings, RAG, and session state.

        Args:
            user_request: The customer's spoken request or latest
                conversational response.
        """

        user_request = str(user_request).strip()

        if not user_request:
            return (
                "I didn't catch that. "
                "Could you please repeat your request?"
            )

        logger.info(
            "Grok -> Turf Agent | session=%s | request=%r",
            self.session_id,
            user_request,
        )

        try:
            response_text = await asyncio.to_thread(
                run_agent,
                user_request,
                session_id=self.session_id,
            )

        except Exception:
            logger.exception(
                "Existing Turf Booking Agent failed | session=%s",
                self.session_id,
            )

            return (
                "Sorry, I couldn't process that request right now. "
                "Please try again."
            )

        response_text = str(response_text).strip()

        if not response_text:
            logger.warning(
                "Existing Turf Booking Agent returned empty response | "
                "session=%s",
                self.session_id,
            )

            return (
                "Sorry, I couldn't get a response right now. "
                "Please try again."
            )

        logger.info(
            "Turf Agent -> Grok | session=%s | response=%r",
            self.session_id,
            response_text,
        )

        return response_text

    # ========================================================
    # SESSION ID
    # ========================================================

    def get_session_id(self) -> str:
        """
        Return the application session ID associated with this
        LiveKit voice conversation.
        """

        return self.session_id


# ============================================================
# LIVEKIT SESSION
# ============================================================


@server.rtc_session(
    agent_name="turf-voice-agent",
)
async def turf_voice_session(
    ctx: agents.JobContext,
) -> None:
    """
    Start one isolated realtime Turf Booking voice session.
    """

    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    logger.info(
        "Connecting to LiveKit room=%s",
        ctx.room.name,
    )

    await ctx.connect()

    participant = await ctx.wait_for_participant()

    # --------------------------------------------------------
    # APPLICATION SESSION ISOLATION
    # --------------------------------------------------------

    session_id = (
        f"livekit-{ctx.room.name}-"
        f"{participant.identity}"
    )

    logger.info(
        "Participant connected | participant=%s | session=%s",
        participant.identity,
        session_id,
    )

    # --------------------------------------------------------
    # GROK VOICE REALTIME MODEL
    # --------------------------------------------------------

    realtime_model = xai.realtime.RealtimeModel(
        model="grok-voice-latest",
        voice="Ara",
        turn_detection=TurnDetection(
            type="server_vad",
            threshold=0.5,
            prefix_padding_ms=300,
            silence_duration_ms=200,
            create_response=True,
            interrupt_response=True,
        ),
    )

    # --------------------------------------------------------
    # REALTIME AGENT SESSION
    # --------------------------------------------------------

    session = AgentSession(
        llm=realtime_model,
    )

    agent = TurfVoiceAgent(
        session_id=session_id,
    )

    # --------------------------------------------------------
    # START SESSION
    # --------------------------------------------------------

    await session.start(
        agent=agent,
        room=ctx.room,
    )

    logger.info(
        "Turf realtime voice session started | "
        "room=%s | session=%s | model=%s | voice=%s",
        ctx.room.name,
        session_id,
        "grok-voice-latest",
        "Ara",
    )


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================


if __name__ == "__main__":
    agents.cli.run_app(server)