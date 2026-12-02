from fastapi import FastAPI

from backend.api.routes import router


# ============================================================
# FastAPI Application
# ============================================================

app = FastAPI(
    title="Turf Booking Agent API",
    description="Backend API for the Turf Booking Agent",
    version="1.0.0"
)


# ============================================================
# Register Routes
# ============================================================

app.include_router(router)