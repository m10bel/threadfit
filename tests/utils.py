from app.config import settings

PASSWORD = "securepassword123"

def get_base_url():
    origins = settings.ALLOWED_ORIGINS
    if isinstance(origins, list):
        return str(origins[0])
    return str(origins)