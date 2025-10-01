# Módulo: auth_service
# Proporciona la configuración y utilidades de autenticación basadas en fastapi-users:
#  - Adaptador SQLAlchemy para el modelo User
#  - UserManager personalizado
#  - Backend de autenticación con JWT en cookies (httpOnly + secure)
#  - Dependencias para obtener el usuario actual
#  - Helper para extraer el token desde la cookie

from fastapi import HTTPException, Request, status, Depends
from fastapi_users import FastAPIUsers, BaseUserManager, UUIDIDMixin
from fastapi_users.authentication import (
    CookieTransport,
    AuthenticationBackend,
    JWTStrategy,
)
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session, User
from app.config import settings
import uuid
from typing import AsyncGenerator
from uuid import UUID

# UserManager:
#  - Extiende UUIDIDMixin para usar UUID como identificador primario.
#  - BaseUserManager aporta la lógica central (crear usuarios, verificar, reset password, etc.)
#  - Define los secretos usados para generar tokens de verificación y restablecimiento.
class UserManager(UUIDIDMixin, BaseUserManager[User, UUID]):
    """
    UserManager personalizado para FastAPI Users.
    Define los secretos para reset y verificación de tokens.
    """
    reset_password_token_secret = settings.JWT_SECRET_KEY
    verification_token_secret = settings.JWT_SECRET_KEY

# Dependencia asíncrona:
#  Crea un adaptador entre SQLAlchemy y fastapi-users (CRUD sobre el modelo User).
#  Se inyecta una sesión asíncrona de la BD.
async def get_user_db(
    session: AsyncSession = Depends(get_db_session),
) -> AsyncGenerator[SQLAlchemyUserDatabase[User, UUID], None]:
    """Crea el adaptador de FastAPI Users para SQLAlchemy."""
    yield SQLAlchemyUserDatabase(session, User)

# Dependencia:
#  Instancia el UserManager para cada request (scope controlado por FastAPI).
async def get_user_manager(
    user_db: SQLAlchemyUserDatabase[User, UUID] = Depends(get_user_db),
) -> AsyncGenerator[UserManager, None]:
    """Instancia el UserManager personalizado."""
    yield UserManager(user_db)

# Estrategia JWT:
#  - secret: clave usada para firmar y validar tokens.
#  - lifetime_seconds: controla expiración (revocado automáticamente al expirar).
def get_jwt_strategy() -> JWTStrategy:
    """Retorna la estrategia JWT configurada con los parámetros del entorno."""
    return JWTStrategy(
        secret=settings.JWT_SECRET_KEY,
        lifetime_seconds=settings.JWT_LIFETIME_SECONDS,
    )

# CookieTransport:
#  - cookie_secure=True: requiere HTTPS (en desarrollo local puede necesitar ajuste).
#  - cookie_httponly=True: mitiga ataques XSS (el JS del cliente no accede al token).
#  - cookie_name: nombre consistente con el frontend.
#  - cookie_max_age: alinea expiración de cookie con el lifetime del JWT.
#  - cookie_samesite="lax": Mitiga CSRF básico manteniendo funcionalidad
cookie_transport = CookieTransport(
    cookie_name=settings.COOKIE_NAME,
    cookie_max_age=settings.JWT_LIFETIME_SECONDS,
    cookie_secure=True,
    cookie_httponly=True,
    cookie_samesite="lax"  # Mitiga CSRF básico manteniendo funcionalidad
)

# Backend de autenticación:
#  - Usa transporte por cookie + estrategia JWT.
#  - name="jwt" sirve para identificar el backend (útil si hay múltiples).
auth_backend = AuthenticationBackend(
    name="jwt",
    transport=cookie_transport,
    get_strategy=get_jwt_strategy,
)

# fastapi_users:
#  - Genera rutas y dependencias reutilizables (login, registro, etc.)
fastapi_users = FastAPIUsers[User, uuid.UUID](
    get_user_manager,
    [auth_backend],
)

# Dependencia que exige usuario autenticado y activo.
current_active_user = fastapi_users.current_user(active=True)

# Helper para obtener el token desde la cookie manualmente (útil para endpoints
# que necesiten manipular/verificar el token bruto).
def get_token_from_cookie(request: Request) -> str:
    token = request.cookies.get(settings.COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticación no encontrado en las cookies.",
        )
    return token