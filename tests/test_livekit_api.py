import asyncio
import os

from dotenv import load_dotenv
from livekit import api


async def main():
    load_dotenv(".env.local")

    livekit_url = os.getenv("LIVEKIT_URL")
    api_key = os.getenv("LIVEKIT_API_KEY")
    api_secret = os.getenv("LIVEKIT_API_SECRET")

    print("LIVEKIT_URL present:", bool(livekit_url))
    print("LIVEKIT_API_KEY present:", bool(api_key))
    print("LIVEKIT_API_SECRET present:", bool(api_secret))

    lk = api.LiveKitAPI(
        url=livekit_url,
        api_key=api_key,
        api_secret=api_secret,
    )

    try:
        rooms = await lk.room.list_rooms(api.ListRoomsRequest())

        print("LiveKit API authentication: OK")
        print("Rooms:", len(rooms.rooms))

    finally:
        await lk.aclose()


if __name__ == "__main__":
    asyncio.run(main())