import pytest
from httpx import AsyncClient
from app.routes.schemas import UserRequest, PostRequest, CommentRequest
from tests.utils import PASSWORD, get_base_url
import uuid

@pytest.mark.asyncio
async def test_generate_users():
    """
    Test para el endpoint /synthetic/users que genera usuarios ficticios.
    """
    email = f"test_user_{uuid.uuid4().hex[:8]}@example.com"
    base_url = get_base_url()

    async with AsyncClient(base_url=base_url, verify=False,timeout=100) as client:
        # Registro y login del usuario
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201, f"Registro falló: {reg.text}"

        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204, f"Login falló: {login.text}"
        client.cookies.update(login.cookies)

        # Llamada al endpoint para generar usuarios
        request_payload = UserRequest(num_users=5,speed_multiplier=1.0).model_dump()
        response = await client.post("/synthetic/users", json=request_payload)
        assert response.status_code == 200, f"Generación de usuarios falló: {response.text}"

        # Validar la respuesta
        response_data = response.json()
        assert "data" in response_data, "La respuesta no contiene datos"
        assert len(response_data["data"]) == 5, "No se generaron 5 usuarios como se esperaba"
        for user in response_data["data"]:
            assert "id" in user and "email" in user, "Faltan campos en los datos del usuario generado"

@pytest.mark.asyncio
async def test_generate_posts():
    """
    Test para el endpoint /synthetic/posts que genera publicaciones ficticias.
    """
    email = f"test_post_{uuid.uuid4().hex[:8]}@example.com"
    base_url = get_base_url()

    async with AsyncClient(base_url=base_url, verify=False, timeout=100) as client:
        # Registro y login del usuario
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201, f"Registro falló: {reg.text}"

        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204, f"Login falló: {login.text}"
        client.cookies.update(login.cookies)

        # Obtener el id del usuario actual
        resp = await client.get("/user/profile")
        assert resp.status_code == 200
        user_id = resp.json()["id"]

        # Llamada al endpoint para generar posts
        request_payload = PostRequest(num_posts=3, user_id=user_id, speed_multiplier=1.0).model_dump()
        response = await client.post("/synthetic/posts", json=request_payload)
        assert response.status_code == 200, f"Generación de posts falló: {response.text}"

        response_data = response.json()
        assert "data" in response_data, "La respuesta no contiene datos"
        assert len(response_data["data"]) == 3, "No se generaron 3 posts como se esperaba"
        for post in response_data["data"]:
            assert "id" in post and "title" in post and "content" in post, "Faltan campos en los datos del post generado"

@pytest.mark.asyncio
async def test_generate_comments():
    """
    Test para el endpoint /synthetic/comments que genera comentarios ficticios.
    """
    email = f"test_comment_{uuid.uuid4().hex[:8]}@example.com"
    base_url = get_base_url()

    async with AsyncClient(base_url=base_url, verify=False, timeout=100) as client:
        # Registro y login del usuario
        reg = await client.post("/auth/register", json={"email": email, "password": PASSWORD})
        assert reg.status_code == 201, f"Registro falló: {reg.text}"

        login = await client.post("/auth/login", data={"username": email, "password": PASSWORD})
        assert login.status_code == 204, f"Login falló: {login.text}"
        client.cookies.update(login.cookies)

        # Crear un post para comentar
        resp = await client.post("/posts/create_post", json={"title": "Test", "content": "Test content"})
        assert resp.status_code == 201
        post_id = resp.json()["data"]["id"]

        # Llamada al endpoint para generar comentarios
        request_payload = CommentRequest(num_comments=4, post_id=post_id, speed_multiplier=1.0).model_dump()
        response = await client.post("/synthetic/comments", json=request_payload)
        assert response.status_code == 200, f"Generación de comentarios falló: {response.text}"

        response_data = response.json()
        assert "data" in response_data, "La respuesta no contiene datos"
        assert len(response_data["data"]) == 4, "No se generaron 4 comentarios como se esperaba"
        for comment in response_data["data"]:
            assert "id" in comment and "content" in comment and "post_id" in comment, "Faltan campos en los datos del comentario generado"
