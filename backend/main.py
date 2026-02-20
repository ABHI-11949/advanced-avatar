from fastapi import FastAPI, WebSocket, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import uvicorn
from loguru import logger
import os

from .config import settings
from .api.websocket import AvatarWebSocket
from .services.stt_service import SpeechToTextService
from .services.tts_service import TextToSpeechService
from .services.viseme_service import VisemeService
from .services.lipsync_service import LipSyncService
from .services.avatar_service import AvatarRenderService

# Initialize FastAPI
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI Avatar Communication System"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory=settings.STATIC_DIR), name="static")
app.mount("/avatars", StaticFiles(directory=settings.AVATAR_DIR), name="avatars")
app.mount("/outputs", StaticFiles(directory=settings.OUTPUT_DIR), name="outputs")

# Initialize services
stt_service = SpeechToTextService(engine=settings.STT_ENGINE)
tts_service = TextToSpeechService(engine=settings.TTS_ENGINE)
viseme_service = VisemeService()
lipsync_service = LipSyncService(avatar_path=settings.DEFAULT_AVATAR)
render_service = AvatarRenderService(output_dir=settings.OUTPUT_DIR)

# WebSocket handler
ws_handler = AvatarWebSocket(
    stt_service=stt_service,
    tts_service=tts_service,
    viseme_service=viseme_service,
    lipsync_service=lipsync_service,
    render_service=render_service
)

@app.get("/")
async def root():
    return FileResponse("frontend/index.html")

@app.get("/dashboard")
async def dashboard():
    return FileResponse("frontend/dashboard.html")

@app.get("/api/avatars")
async def get_avatars():
    """Get list of available avatars"""
    avatars = []
    for category in settings.AVATAR_MODELS:
        category_path = os.path.join(settings.AVATAR_DIR, category)
        if os.path.exists(category_path):
            for avatar in os.listdir(category_path):
                if os.path.isdir(os.path.join(category_path, avatar)):
                    avatars.append({
                        "id": f"{category}/{avatar}",
                        "name": avatar.replace("_", " ").title(),
                        "category": category,
                        "thumbnail": f"/avatars/{category}/{avatar}/thumbnail.jpg"
                    })
    return JSONResponse({"avatars": avatars})

@app.post("/api/sessions/create")
async def create_session(avatar_id: str):
    """Create a new avatar session"""
    import uuid
    session_id = str(uuid.uuid4())
    return JSONResponse({
        "session_id": session_id,
        "avatar_id": avatar_id,
        "websocket_url": f"ws://{settings.HOST}:{settings.PORT}/ws/{session_id}"
    })

@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    await ws_handler.handle_connection(websocket, client_id)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": settings.APP_VERSION}

if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )