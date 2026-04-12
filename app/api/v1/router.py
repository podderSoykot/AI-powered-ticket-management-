from fastapi import APIRouter

from app.features.admin.router import router as admin_router
from app.features.assistant.router import router as assistant_router
from app.features.auth.router import router as auth_router
from app.features.media.router import router as media_router
from app.features.tickets.router import router as tickets_router
from app.features.transport.admin_router import router as transport_admin_router
from app.features.transport.public_router import router as transport_public_router
from app.features.users.router import router as users_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(assistant_router)
api_router.include_router(media_router)
api_router.include_router(users_router)
api_router.include_router(tickets_router)
api_router.include_router(admin_router)
api_router.include_router(transport_public_router)
api_router.include_router(transport_admin_router)
