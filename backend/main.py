from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.routers.analyze import router as analyze_router
from backend.clients_api import router as clients_router
from backend.auth_google import router as auth_router
from backend.routers.chat_history import router as chat_router




app = FastAPI()
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(clients_router, prefix="/api")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze_router)
