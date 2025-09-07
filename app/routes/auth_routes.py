# Módulo: auth_routes
# Expone las rutas de autenticación proporcionadas por fastapi-users:
#  - /auth/login  (POST) -> Inicia sesión, gestiona cookies JWT
#  - /auth/logout (POST) -> Cierra sesión, limpia la cookie
#  - /auth/register (POST) -> Registra un nuevo usuario
# Este módulo sólo ensambla y expone las rutas; la lógica está en auth_service / fastapi-users.

from fastapi import APIRouter  # Router para agrupar endpoints bajo un prefijo
from app.routes.schemas import UserCreate, UserRead  # Esquemas Pydantic para entrada/salida
from app.services.auth_service import auth_backend, fastapi_users  # Backend y factory de rutas

# Router principal de autenticación, con prefijo común y etiqueta para la documentación.
auth_router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

# Rutas de autenticación (login/logout):
#  Usa el backend configurado (JWT en cookie) definido en auth_service.
auth_router.include_router(
    fastapi_users.get_auth_router(auth_backend)
)

# Ruta de registro:
#  Acepta un UserCreate y retorna un UserRead (control de qué campos se exponen).
auth_router.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate)
)


