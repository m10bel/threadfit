import pytest
from httpx import AsyncClient
from app.config import logger
from .utils import PASSWORD, get_base_url

@pytest.mark.asyncio
async def test_generate_users_json():
    async with AsyncClient(base_url=get_base_url(), verify=False) as client:
        # Registro y login
        email = f"genuser_{pytest.uuid.uuid4().hex}@example.com"
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204
        client.cookies.update(login.cookies)

        # Generar usuarios sintéticos en JSON
        resp = await client.post(
            "/synthetic/users?format=json",
            json={"num_users": 3, "seed": 123, "speed_multiplier": 100}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "data" in data
        assert isinstance(data["data"], list)
        assert len(data["data"]) == 3

@pytest.mark.asyncio
async def test_generate_users_csv():
    async with AsyncClient(base_url=get_base_url(), verify=False) as client:
        email = f"genusercsv_{pytest.uuid.uuid4().hex}@example.com"
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204
        client.cookies.update(login.cookies)

        resp = await client.post(
            "/synthetic/users?format=csv",
            json={"num_users": 2, "seed": 42, "speed_multiplier": 100}
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/csv")

@pytest.mark.asyncio
async def test_generate_users_pdf():
    async with AsyncClient(base_url=get_base_url(), verify=False) as client:
        email = f"genuserpdf_{pytest.uuid.uuid4().hex}@example.com"
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204
        client.cookies.update(login.cookies)

        resp = await client.post(
            "/synthetic/users?format=pdf",
            json={"num_users": 2, "seed": 99, "speed_multiplier": 100}
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/pdf")

@pytest.mark.asyncio
async def test_generate_users_none():
    async with AsyncClient(base_url=get_base_url(), verify=False) as client:
        email = f"genusernone_{pytest.uuid.uuid4().hex}@example.com"
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204
        client.cookies.update(login.cookies)

        resp = await client.post(
            "/synthetic/users?format=none",
            json={"num_users": 1, "seed": 1, "speed_multiplier": 100}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "msg" in data

@pytest.mark.asyncio
async def test_generate_posts_json():
    async with AsyncClient(base_url=get_base_url(), verify=False) as client:
        # Registro y login
        email = f"genpost_{pytest.uuid.uuid4().hex}@example.com"
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204
        client.cookies.update(login.cookies)

        # Generar usuarios para obtener un user_id válido
        resp_users = await client.post(
            "/synthetic/users?format=json",
            json={"num_users": 1, "seed": 2, "speed_multiplier": 100}
        )
        user_id = resp_users.json()["data"][0]["id"]

        # Generar posts sintéticos
        resp = await client.post(
            "/synthetic/posts?format=json",
            json={"num_posts": 2, "user_id": user_id, "seed": 2, "speed_multiplier": 100}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "data" in data
        assert isinstance(data["data"], list)
        assert len(data["data"]) == 2

@pytest.mark.asyncio
async def test_generate_comments_json():
    async with AsyncClient(base_url=get_base_url(), verify=False) as client:
        # Registro y login
        email = f"gencomment_{pytest.uuid.uuid4().hex}@example.com"
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201
        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204
        client.cookies.update(login.cookies)

        # Generar usuario y post para obtener IDs válidos
        resp_users = await client.post(
            "/synthetic/users?format=json",
            json={"num_users": 1, "seed": 3, "speed_multiplier": 100}
        )
        user_id = resp_users.json()["data"][0]["id"]
        resp_posts = await client.post(
            "/synthetic/posts?format=json",
            json={"num_posts": 1, "user_id": user_id, "seed": 3, "speed_multiplier": 100}
        )
        post_id = resp_posts.json()["data"][0]["id"]

        # Generar comentarios sintéticos
        resp = await client.post(
            "/synthetic/comments?format=json",
            json={"num_comments": 2, "post_id": post_id, "seed": 3, "speed_multiplier": 100}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "data" in data
        assert isinstance(data["data"], list)
        assert len(data["data"]) == 2