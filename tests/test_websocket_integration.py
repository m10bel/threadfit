import pytest
import uuid
import json
from httpx import AsyncClient
from websockets import connect as ws_connect
from tests.utils import PASSWORD
import ssl

@pytest.mark.asyncio
async def test_websocket_export_users_json_real():
    email = f"wsreal2_{uuid.uuid4().hex}@example.com"
    password = PASSWORD
    base_url = "wss://localhost:8000"
    http_base_url = "https://localhost:8000"

    async with AsyncClient(base_url=http_base_url, verify=False, follow_redirects=True) as client:
        reg = await client.post("/auth/register", json={"email": email, "password": password})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": password})
        assert login.status_code == 204
        cookies = login.cookies

        ws_url = f"{base_url}/ws/synthetic"
        cookie_header = "; ".join([f"{k}={v}" for k, v in cookies.items()])
        headers = [("Cookie", cookie_header)]

        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        async with ws_connect(ws_url, additional_headers=headers, ssl=ssl_context) as ws:
            # Exporta usuarios (debería estar vacío o contener solo el usuario actual)
            await ws.send(json.dumps({"command": "export", "payload": {"entity": "user", "format": "json"}}))
            data = await ws.recv()
            data_json = json.loads(data)
            assert data_json["status"] == "export_ready"
            assert data_json["entity"] == "user"
            assert data_json["format"] == "json"
            assert "data" in data_json

@pytest.mark.asyncio
async def test_websocket_export_users_csv_real():
    email = f"wsreal_csv_{uuid.uuid4().hex}@example.com"
    password = PASSWORD
    base_url = "wss://localhost:8000"
    http_base_url = "https://localhost:8000"

    async with AsyncClient(base_url=http_base_url, verify=False, follow_redirects=True) as client:
        reg = await client.post("/auth/register", json={"email": email, "password": password})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": password})
        assert login.status_code == 204
        cookies = login.cookies

        ws_url = f"{base_url}/ws/synthetic"
        cookie_header = "; ".join([f"{k}={v}" for k, v in cookies.items()])
        headers = [("Cookie", cookie_header)]  # <-- Usa "Cookie" con mayúscula

        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        async with ws_connect(ws_url, additional_headers=headers, ssl=ssl_context) as ws:
            await ws.send(json.dumps({"command": "export", "payload": {"entity": "user", "format": "csv"}}))
            data = await ws.recv()
            data_json = json.loads(data)
            assert data_json["status"] == "export_ready"
            assert data_json["entity"] == "user"
            assert data_json["format"] == "csv"
            assert "data_base64" in data_json
            assert "filename" in data_json

@pytest.mark.asyncio
async def test_websocket_export_users_pdf_real():
    email = f"wsreal_pdf_{uuid.uuid4().hex}@example.com"
    password = PASSWORD
    base_url = "wss://localhost:8000"
    http_base_url = "https://localhost:8000"

    async with AsyncClient(base_url=http_base_url, verify=False, follow_redirects=True) as client:
        reg = await client.post("/auth/register", json={"email": email, "password": password})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": password})
        assert login.status_code == 204
        cookies = login.cookies

        ws_url = f"{base_url}/ws/synthetic"
        cookie_header = "; ".join([f"{k}={v}" for k, v in cookies.items()])
        headers = [("Cookie", cookie_header)]  # <-- Usa "Cookie" con mayúscula

        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE

        async with ws_connect(ws_url, additional_headers=headers, ssl=ssl_context) as ws:
            await ws.send(json.dumps({"command": "export", "payload": {"entity": "user", "format": "pdf"}}))
            data = await ws.recv()
            data_json = json.loads(data)
            assert data_json["status"] == "export_ready"
            assert data_json["entity"] == "user"
            assert data_json["format"] == "pdf"
            assert "data_base64" in data_json
            assert "filename" in data_json