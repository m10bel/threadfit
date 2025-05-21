# auth_socket.py
import jwt
from app.config import logger, settings
def verify_cookie_jwt(token: str | bytes | None) -> str | None:
    if not token:
        return None
    if isinstance(token, str):
        token = token.encode()

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            audience="fastapi-users:auth",        #  ←  ¡aquí la audiencia!
        )
        return payload.get("sub")
    except jwt.InvalidAudienceError:
        logger.warning("JWT con audiencia inválida")
        return None
    except jwt.PyJWTError:
        return None
