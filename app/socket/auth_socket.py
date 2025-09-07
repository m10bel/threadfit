# auth_socket.py

import jwt
from app.config import logger, settings

def verify_cookie_jwt(token: str | bytes | None) -> str | None:
    """
    Verifica un JWT recibido (por ejemplo desde una cookie) y devuelve el subject (sub)
    si es válido. Si no es válido o falta algo, devuelve None.

    Parámetros:
        token: Cadena, bytes o None. El JWT sin el prefijo "Bearer".

    Retorna:
        str | None: El valor de 'sub' dentro del payload o None si falla la validación.
    """
    # Si no hay token, no se puede verificar
    if not token:
        return None

    # Normaliza a bytes porque jwt.decode admite ambos, pero dejamos consistente
    if isinstance(token, str):
        token = token.encode()

    try:
        # Decodifica el JWT:
        # - Clave secreta definida en settings
        # - Algoritmo especificado
        # - Audiencia (aud) esperada: "fastapi-users:auth"
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            audience="fastapi-users:auth",  # Audiencia requerida para que sea aceptado
        )
        # Devuelve el subject (usuario / ID) si existe
        return payload.get("sub")
    except jwt.InvalidAudienceError:
        # Caso específico: la 'aud' no coincide con la esperada
        logger.warning("JWT con audiencia inválida")
        return None
    except jwt.PyJWTError:
        # Cualquier otro error de PyJWT (firma inválida, expirado, etc.)
        return None
