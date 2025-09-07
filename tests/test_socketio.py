import asyncio
import types
import pytest

from app.socket import socketio_service as svc


@pytest.fixture(autouse=True)
def cleanup():
    # Limpia usuarios conectados y restaura despues de cada test
    svc._connected_users.clear()
    yield
    svc._connected_users.clear()


@pytest.fixture
def capture_emits(monkeypatch):
    """
    Captura todas las llamadas a sio.emit.
    events: lista de tuplas (event_name, data_dict, to_sid)
    """
    events = []

    async def fake_emit(event, data, to=None, **kwargs):
        events.append((event, data, to, kwargs))

    monkeypatch.setattr(svc.sio, "emit", fake_emit)
    return events


@pytest.fixture
def mock_auth_success(monkeypatch):
    monkeypatch.setattr(svc, "verify_cookie_jwt", lambda token: "user-123")


@pytest.fixture
def mock_auth_fail(monkeypatch):
    monkeypatch.setattr(svc, "verify_cookie_jwt", lambda token: None)


@pytest.fixture
def fast_sleep(monkeypatch):
    async def no_sleep(_):
        return
    monkeypatch.setattr(asyncio, "sleep", no_sleep)


class FakeSession:
    def __init__(self):
        self.closed = False
        self.commits = 0

    async def commit(self):
        self.commits += 1

    async def close(self):
        self.closed = True


class FakeUserManager:
    pass


@pytest.fixture
def mock_dependencies(monkeypatch):
    async def acquire_db():
        return FakeSession()

    async def acquire_um():
        return FakeUserManager()

    monkeypatch.setattr(svc, "_acquire_db_session", acquire_db)
    monkeypatch.setattr(svc, "_acquire_user_manager", acquire_um)


@pytest.mark.asyncio
async def test_connect_success(mock_auth_success):
    sid = "SID1"
    environ = {"HTTP_COOKIE": "threadfit_cookie=validtoken"}
    await svc.connect(sid, environ, auth=None)
    assert svc._connected_users[sid] == "user-123"


@pytest.mark.asyncio
async def test_connect_failure(mock_auth_fail):
    sid = "SID2"
    environ = {"HTTP_COOKIE": "threadfit_cookie=bad"}
    with pytest.raises(ConnectionRefusedError):
        await svc.connect(sid, environ, auth=None)
    assert sid not in svc._connected_users


@pytest.mark.asyncio
async def test_echo_requires_auth(capture_emits):
    # No se hace connect => no autenticado
    await svc.echo("NOAUTH", {"message": "hola"})
    assert len(capture_emits) == 1
    event, data, to, _ = capture_emits[0]
    assert event == "error"
    assert data["message"] == "Not authenticated"


@pytest.mark.asyncio
async def test_echo_ok(mock_auth_success, capture_emits):
    sid = "SID3"
    await svc.connect(sid, {"HTTP_COOKIE": "threadfit_cookie=x"}, None)
    await svc.echo(sid, {"message": "hola"})
    (event, data, to, _) = capture_emits[-1]
    assert event == "echo_response"
    assert data["echo"] == "hola"
    assert data["user_id"] == "user-123"
    assert to == sid


@pytest.mark.asyncio
async def test_unknown_command(mock_auth_success, mock_dependencies, capture_emits):
    sid = "SID4"
    await svc.connect(sid, {"HTTP_COOKIE": "threadfit_cookie=x"}, None)
    await svc.synthetic_command(sid, {"command": "no_existe"})
    (event, data, to, _) = capture_emits[-1]
    assert event == "error"
    assert "Unknown command" in data["message"]
    assert to == sid


@pytest.mark.asyncio
async def test_create_user_command_flow(
    mock_auth_success,
    mock_dependencies,
    fast_sleep,
    capture_emits,
    monkeypatch
):
    # Mock create_fake_user y to_dict_user
    created_seq = []

    async def fake_create_user(db, user_manager):
        obj = types.SimpleNamespace(id=f"user{len(created_seq)+1}")
        created_seq.append(obj)
        return obj

    def fake_to_dict_user(obj):
        return {"id": obj.id, "username": f"{obj.id}_name"}

    monkeypatch.setattr(svc, "create_fake_user", fake_create_user)
    monkeypatch.setattr(svc, "to_dict_user", fake_to_dict_user)

    sid = "SID5"
    await svc.connect(sid, {"HTTP_COOKIE": "threadfit_cookie=x"}, None)

    await svc.synthetic_command(
        sid,
        {
            "command": "create_user",
            "payload": {"num_users": 2, "speed_multiplier": 999},
        },
    )

    # Filtra eventos relevantes
    progress_events = [e for e in capture_emits if e[0] == "progress"]
    final_events = [e for e in capture_emits if e[0] == "user_created"]

    assert len(progress_events) == 2
    assert len(final_events) == 1

    # Verifica progresos
    for idx, (event, data, to, _) in enumerate(progress_events, start=1):
        assert data["status"] == "progress"
        assert data["type"] == "user"
        assert data["current"] == idx
        assert data["total"] == 2
        assert "user" in data

    # Evento final
    event, data, to, _ = final_events[0]
    assert data["status"] == "user_created"
    assert len(data["users"]) == 2
    assert to == sid


@pytest.mark.asyncio
async def test_create_comment_requires_post_id(
    mock_auth_success, mock_dependencies, capture_emits, monkeypatch
):
    # Simple mocks para funciones no usadas
    monkeypatch.setattr(svc, "create_fake_comment", lambda *a, **k: None)
    monkeypatch.setattr(svc, "to_dict_comment", lambda *a, **k: {})

    sid = "SID6"
    await svc.connect(sid, {"HTTP_COOKIE": "threadfit_cookie=x"}, None)

    await svc.synthetic_command(
        sid,
        {
            "command": "create_comment",
            "payload": {"num_comments": 1},  # Falta post_id
        },
    )

    (event, data, to, _) = capture_emits[-1]
    assert event == "error"
    assert "post_id" in data["message"]
    assert to == sid


@pytest.mark.asyncio
async def test_export_unsupported_entity(
    mock_auth_success, mock_dependencies, capture_emits
):
    sid = "SID7"
    await svc.connect(sid, {"HTTP_COOKIE": "threadfit_cookie=x"}, None)

    await svc.synthetic_command(
        sid,
        {"command": "export", "payload": {"entity": "otro", "format": "json"}},
    )

    (event, data, to, _) = capture_emits[-1]
    assert event == "error"
    assert "Unsupported entity" in data["message"]