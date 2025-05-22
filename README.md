# ThreadFit

**ThreadFit** es una API moderna para la gestión de publicaciones, usuarios y generación de datos sintéticos, lista para despliegue en Docker y Kubernetes con autoescalado (HPA). Incluye autenticación segura, exportación de datos en múltiples formatos y soporte para WebSockets.

---

## Tabla de Contenidos

- [Características principales](#características-principales)
- [Arquitectura y tecnologías](#arquitectura-y-tecnologías)
- [Instalación y ejecución local](#instalación-y-ejecución-local)
- [Variables de entorno](#variables-de-entorno)
- [Migraciones de base de datos](#migraciones-de-base-de-datos)
- [Despliegue en Kubernetes](#despliegue-en-kubernetes)
- [Pruebas automáticas](#pruebas-automáticas)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Ejemplos de uso](#ejemplos-de-uso)
- [Notas adicionales](#notas-adicionales)

---

## 🚀 Características principales

- **FastAPI** con autenticación JWT y cookies seguras.
- **PostgreSQL** como base de datos principal.
- **Generación de datos sintéticos** (usuarios, posts, comentarios).
- **WebSockets** para generación y exportación en tiempo real.
- **Exportación de datos** en JSON, CSV y PDF.
- **Preparado para despliegue en Docker y Kubernetes**.
- **Autoescalado con HPA** (Horizontal Pod Autoscaler).
- **Certificados TLS de desarrollo incluidos**.
- **Pruebas automáticas** con Pytest y WebSockets.

---

## 🏗️ Arquitectura y tecnologías

- **Backend:** FastAPI + SQLAlchemy + Alembic
- **Base de datos:** PostgreSQL
- **Autenticación:** FastAPI Users (JWT + Cookies)
- **Datos sintéticos:** Faker
- **Exportación:** CSV, PDF (ReportLab), JSON
- **WebSockets:** Generación y exportación en tiempo real
- **Contenedores:** Docker, Docker Compose
- **Orquestación:** Kubernetes (manifiestos en `k8s/`)
- **Certificados:** TLS de desarrollo en `certs/`
- **Frontend de prueba:** HTML para WebSocket en `frontend/`

---

## 🐳 Instalación y ejecución local

### 1. Requisitos previos

- Docker y Docker Compose instalados.
- Certificados TLS de desarrollo en el directorio `certs/` (ya incluidos).

### 2. Variables de entorno

Crea un archivo `.env` en la raíz del proyecto con:

```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=threadfit_data
DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres-db:5432/threadfit_data
JWT_SECRET_KEY=tu_clave_supersecreta
JWT_LIFETIME_SECONDS=3600
ALLOWED_ORIGINS=https://localhost:8000/
COOKIE_NAME=threadfit_cookie
```

> **Nota:** El servicio espera conectarse a la base de datos en el host `postgres-db`.

### 3. Construcción y ejecución

```bash
docker compose up --build
```

Esto levantará:

- **fastapi-server** (FastAPI): [https://localhost:8000](https://localhost:8000)
- **postgres-db** (PostgreSQL): solo accesible en la red interna de Docker.

### 4. Puertos expuestos

- **8000:** API FastAPI (HTTPS)

### 5. Persistencia y certificados

- Los datos de PostgreSQL se almacenan en el volumen `pgdata`.
- Los certificados TLS están en `certs/`.

---

## 🛠️ Migraciones de base de datos

Antes de usar la API, asegúrate de que las tablas estén creadas y migradas con Alembic.

```bash
docker compose exec fastapi-server alembic upgrade head
```

---

## ☸️ Despliegue en Kubernetes (con HPA)

### 1. Requisitos previos

- Un clúster Kubernetes (Minikube, Kind, GKE, etc.).
- `kubectl` configurado.
- (Opcional) `minikube` para pruebas locales.

### 2. Archivos de despliegue

- Manifiestos en `k8s/`:
  - `deployments.yaml`: despliegue de FastAPI y PostgreSQL.
  - `services.yaml`: servicios para exponer la API y la base de datos.
  - `ingress.yaml`: acceso externo vía Ingress (TLS).
  - `hpa.yaml`: configuración de autoescalado horizontal.
  - `secret.yaml`, `configmap.yaml`: configuración y secretos.

### 3. Despliegue rápido

```bash
cd k8s
./deploy.sh
```

Este script:
- Crea el namespace `threadfit`.
- Aplica todos los recursos de `k8s/`.
- Configura el HPA.
- Muestra el estado de los recursos.

### 4. Acceso y pruebas

- Añade en tu `/etc/hosts`:
  ```
  127.0.0.1 threadfit.local
  ```
- Accede a [https://threadfit.local](https://threadfit.local) en tu navegador.
- Para probar el HPA, genera carga con:
  ```bash
  kubectl run -i --tty load-generator --rm --image=busybox -- /bin/sh
  # Dentro del pod:
  while true; do wget -q -O- http://threadfit-service:8000/; done
  ```
- Observa el escalado con:
  ```bash
  kubectl get hpa -n threadfit
  kubectl get pods -n threadfit
  ```

---

## 🧪 Pruebas automáticas

- Ejecuta los tests con Pytest (incluye pruebas de endpoints y WebSockets):

```bash
pytest
```

---

## 📂 Estructura del proyecto

```
app/
  config/
  db/
  routes/
  services/
  socket/
certs/
frontend/
k8s/
tests/
main.py
compose.yaml
Dockerfile
alembic.ini
pytest.ini
.env
```

---

## 💡 Ejemplos de uso

### Registro y login de usuario

```http
POST /auth/register
{
  "email": "usuario@ejemplo.com",
  "password": "contraseña_segura"
}
```

```http
POST /auth/login
Content-Type: application/x-www-form-urlencoded

username=usuario@ejemplo.com&password=contraseña_segura
```

### Crear publicación

```http
POST /posts/create_post
{
  "title": "Mi primer post",
  "content": "¡Hola mundo!",
  "is_published": true
}
```

### Generar usuarios sintéticos

```http
POST /synthetic/users?format=json
{
  "num_users": 5,
  "speed_multiplier": 1.0
}
```

### Exportar usuarios en PDF vía WebSocket

1. Conéctate a `wss://localhost:8000/ws/synthetic` (usa el archivo `frontend/frontend-socket-test.html`).
2. Envía:
   ```json
   {
     "command": "export",
     "payload": { "entity": "user", "format": "pdf" }
   }
   ```

---

## 📑 Endpoints principales

- `/auth/register` — Registro de usuario
- `/auth/login` — Login de usuario
- `/user/profile` — Perfil del usuario autenticado
- `/posts/create_post` — Crear publicación
- `/posts/all_posts` — Listar publicaciones paginadas
- `/interactions/{post_id}/comments` — Comentar y listar comentarios
- `/synthetic/users` — Generar usuarios sintéticos
- `/synthetic/posts` — Generar publicaciones sintéticas
- `/synthetic/comments` — Generar comentarios sintéticos
- `/ws/synthetic` — WebSocket para generación/exportación en tiempo real

Consulta la documentación interactiva en [https://localhost:8000/docs](https://localhost:8000/docs).

---

## 📄 Notas adicionales

- La aplicación está configurada para desarrollo y producción.
- Puedes modificar los certificados en `certs/` para tu entorno.
- El autoescalado (HPA) requiere métricas habilitadas en tu clúster Kubernetes.
- El frontend de prueba para WebSockets está en [`frontend/frontend-socket-test.html`](frontend/frontend-socket-test.html).

---

¡Listo para escalar y probar en local o en la nube! 🚀
