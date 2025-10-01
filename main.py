from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

# Importación de routers de la aplicación
from app.routes.auth_routes import auth_router
from app.routes.profile_routes import profile_router
from app.routes.posts_routes import posts_router
from app.routes.interactions_routes import interactions_router
from app.routes.generation_routes import synthetic_router
from app.socket.websocket_service import router as synthetic_ws_router
from app.socket.socketio_service import socketio_app

# Configuración y logging
from app.config import logger, settings

# Inicialización de la aplicación FastAPI
app = FastAPI(
    title="ThreadFit",
    description="Servicios para gestionar publicaciones, interacciones, autenticación y perfiles.",
    version="1.0.0",
)

# Redirección raíz a la documentación interactiva
@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs")

# Configuración del middleware CORS
# En producción, settings.ALLOWED_ORIGINS debe ser una lista de dominios permitidos
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Sirve la carpeta 'frontend' en la ruta '/frontend'
app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp: Response = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Permissions-Policy", "geolocation=()")
        resp.headers.setdefault("X-XSS-Protection", "0")
        return resp

app.add_middleware(SecurityHeadersMiddleware)

def register_routers(app: FastAPI):
    """
    Registra todos los routers de la aplicación.
    """
    app.include_router(auth_router)
    app.include_router(profile_router)
    app.include_router(posts_router)
    app.include_router(interactions_router)
    app.include_router(synthetic_router)
    app.include_router(synthetic_ws_router)  

# Registro de routers
register_routers(app)
# Montar Socket.IO (ruta separada para no interferir con /ws existente)
app.mount("/ws-io", socketio_app)

logger.info("Todos los routers han sido registrados.")

# Eventos de ciclo de vida de la aplicación
@app.on_event("startup")
async def startup_event():
    logger.info("La aplicación ThreadFit ha iniciado.")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("La aplicación ThreadFit se está cerrando.")
