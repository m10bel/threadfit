import pytest
import uuid
import json
from httpx import AsyncClient
from websockets import connect as ws_connect
from tests.utils import PASSWORD, get_base_url

@pytest.mark.asyncio
async def test_websocket_set_seed_real():
    email = f"wsreal_{uuid.uuid4().hex}@example.com"
    password = PASSWORD
    base_url = get_base_url().replace("https", "ws").replace("http", "ws")
    http_base_url = get_base_url()

    async with AsyncClient(base_url=http_base_url, verify=False, follow_redirects=True) as client:
        # Registro y login
        reg = await client.post("/auth/register", json={"email": email, "password": password})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": password})
        assert login.status_code == 204
        cookies = login.cookies

        ws_url = f"{base_url}/ws/synthetic"
        headers = {"cookie": "; ".join([f"{k}={v}" for k, v in cookies.items()])}

        async with ws_connect(ws_url, extra_headers=headers, ssl=False) as ws:
            # Envía el comando set_seed
            await ws.send(json.dumps({"command": "set_seed", "payload": {"seed": 123}}))
            data = await ws.recv()
            data_json = json.loads(data)
            assert data_json["status"] == "seed_set"
            assert data_json["seed"] == 123

@pytest.mark.asyncio
async def test_websocket_export_users_json_real():
    email = f"wsreal2_{uuid.uuid4().hex}@example.com"
    password = PASSWORD
    base_url = get_base_url().replace("https", "ws").replace("http", "ws")
    http_base_url = get_base_url()

    async with AsyncClient(base_url=http_base_url, verify=False, follow_redirects=True) as client:
        reg = await client.post("/auth/register", json={"email": email, "password": password})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": password})
        assert login.status_code == 204
        cookies = login.cookies

        ws_url = f"{base_url}/ws/synthetic"
        headers = {"cookie": "; ".join([f"{k}={v}" for k, v in cookies.items()])}

        async with ws_connect(ws_url, extra_headers=headers, ssl=False) as ws:
            # Exporta usuarios (debería estar vacío o contener solo el usuario actual)
            await ws.send(json.dumps({"command": "export", "payload": {"entity": "user", "format": "json"}}))
            data = await ws.recv()
            data_json = json.loads(data)
            assert data_json["status"] == "export_ready"
            assert data_json["entity"] == "user"
            assert data_json["format"] == "json"
            assert "data" in data_json