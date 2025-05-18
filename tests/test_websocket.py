import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

# ───────────────────────────────────────────────────────────────
#  Utilidades y dobles (stubs / fakes)
# ───────────────────────────────────────────────────────────────

class DummyUser:
    def __init__(self, user_id: int = 1):
        self.id = user_id


class DummySession:
    async def execute(self, *args, **kwargs):
        class _DummyScalarResult:
            def scalars(self_inner):
                return self_inner

            def all(self_inner):
                return []  

        return _DummyScalarResult()

    async def commit(self): ...
    async def rollback(self): ...
    async def close(self): ...


# ───────────────────────────────────────────────────────────────
#  Fixtures de prueba
# ───────────────────────────────────────────────────────────────


@pytest.fixture(scope="session")
def router():
    """
    Importa el router donde está definido el WebSocket.

    Ajusta el import a la ruta real de tu proyecto.
    """
    from app.socket.websocket_service import router as _router
    return _router


@pytest.fixture
def app(router, monkeypatch):
    """
    Crea una aplicación FastAPI para pruebas con todas las dependencias
    sustituidas por versiones controladas.
    """

    # --- Stubs de los servicios usados por el WebSocket -----------------

    async def fake_create_batch(db, user_id):
        return "batch_123"

    async def fake_create_fake_user(db):
        return {"id": "user_123", "email": "alice@example.com", "password": "secret"}

    async def fake_create_fake_post(db, user_id):
        return {"id": "post_123", "title": "Hello world", "content": "Test", "user_id": user_id}

    async def fake_create_fake_comment(db, user_id, post_id):
        return {"id": "comment_123", "content": "Nice post!", "user_id": user_id, "post_id": post_id}

    def fake_export_data(result, entity, fmt):
        # Para formato JSON devolvemos un dict serializable
        return {"data": []}

    # -- Parcheamos en *el módulo del router* (no en el service) ---------
    monkeypatch.setattr(router, "create_batch", fake_create_batch)
    monkeypatch.setattr(router, "create_fake_user", fake_create_fake_user)
    monkeypatch.setattr(router, "create_fake_post", fake_create_fake_post)
    monkeypatch.setattr(router, "create_fake_comment", fake_create_fake_comment)
    monkeypatch.setattr(router, "export_data", fake_export_data)

    # --- Dependency overrides ------------------------------------------

    from app.db import get_db_session
    from app.services.auth_service import current_active_user

    async def override_get_db_session():
        yield DummySession()

    def override_current_active_user():
        return DummyUser()

    test_app = FastAPI()
    test_app.include_router(router)

    test_app.dependency_overrides[get_db_session] = override_get_db_session
    test_app.dependency_overrides[current_active_user] = override_current_active_user

    return test_app


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


# ───────────────────────────────────────────────────────────────
#  Pruebas
# ───────────────────────────────────────────────────────────────


def test_set_seed_command(client):
    """Comprueba que el comando set_seed responde correctamente."""
    with client.websocket_connect("/ws/synthetic") as ws:
        ws.send_json({"command": "set_seed", "payload": {"seed": 42}})
        data = ws.receive_json()
        assert data == {"status": "seed_set", "seed": 42}


def test_create_batch_command(client):
    """Comprueba create_batch."""
    with client.websocket_connect("/ws/synthetic") as ws:
        ws.send_json({"command": "create_batch"})
        data = ws.receive_json()
        assert data["status"] == "batch_created"
        assert data["batch_id"] == "batch_123"


def test_unknown_command_returns_error(client):
    """El WebSocket debe avisar de comandos desconocidos."""
    with client.websocket_connect("/ws/synthetic") as ws:
        ws.send_json({"command": "unknown"})
        data = ws.receive_json()
        assert "error" in data
        assert data["error"].startswith("Unknown command")


def test_export_users_json(client):
    """Exportación en formato JSON de usuarios."""
    with client.websocket_connect("/ws/synthetic") as ws:
        ws.send_json(
            {"command": "export", "payload": {"entity": "user", "format": "json"}}
        )
        data = ws.receive_json()
        assert data["status"] == "export_ready"
        assert data["entity"] == "user"
        assert data["format"] == "json"
        assert data["data"] == []
