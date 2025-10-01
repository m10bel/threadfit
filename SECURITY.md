# Security Policy

## supported versions
Solo la rama main recibe correcciones de seguridad.

## reporte de vulnerabilidades
Envía un email a security@example.com (cambia este valor) con:
- Descripción clara
- Pasos de reproducción / PoC
- Impacto estimado
- Version / commit afectado
Tiempo de respuesta objetivo:
- 72h acuse recibo
- 7 días evaluación inicial
No abras issues públicos con detalles explotables.

## alcance
Incluye: API FastAPI, Socket.IO, scripts synthetic, Docker/K8s manifests (sin secretos).
Excluye: Infra externa de terceros.

## gestión de secretos
Nunca versionar:
- .env reales
- certs/* (*.pem, *.key)
- k8s/secret.yaml
Usar .env.example sin valores sensibles. Rotar claves tras exposición. Herramientas sugeridas: gitleaks, trufflehog.

## limpieza de historial (si hubo secretos)
1. git rm --cached .env certs/* k8s/secret.yaml
2. git commit -m "chore: remove secrets"
3. git filter-repo --path .env --path certs --path k8s/secret.yaml --invert-paths
   (o BFG Repo-Cleaner)
4. git push --force origin main
5. Rotar todas las claves y contraseñas.
6. Avisar a colaboradores para reclonar.

## dependencias
- Activar Dependabot / GitHub Advisory.
- Ejecutar semanal: pip-audit / safety.
- Actualizar librerías críticas (fastapi, sqlalchemy, cryptography) ante CVE.

## autenticación y sesión
- JWT en cookie httpOnly + secure.
- Rotar JWT_SECRET_KEY al menos cada 6-12 meses.
- Limitar lifetime (<= 1h) y refresco (si se implementa).
- Invalidar tokens sospechosos (lista de revocación opcional).

## cors y tiempo real
- cors_allowed_origins restringido a dominios confiables.
- Socket.IO: no usar "*" en producción.
- Verificar cookie en handshake (ya implementado).

## protección csrf
- Para métodos mutadores con cookies: doble submit token (cookie + header).
- Rechazar si mismatch.

## rate limiting
Aplicar límites por IP/usuario en:
- /auth/login /auth/register
- Endpoints de generación masiva
- Exportaciones
Backend recomendado: Redis + token bucket.

## validación de entrada
- Pydantic: límites de longitud y rangos numéricos.
- Recortar / normalizar strings antes de persistir.
- Rechazar payloads > tamaño razonable (ej. >256KB en JSON normal).

## exportaciones
- Limitar número de registros (p.ej. 5k).
- Truncar y señalar "truncated: true".
- Evitar streams gigantes en memoria (chunked si crece).

## cabeceras de seguridad
Asegurar en producción:
- Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
- X-Content-Type-Options: nosniff
- X-Frame-Options: DENY
- Referrer-Policy: same-origin
- Permissions-Policy: geolocation=()
- Content-Security-Policy (si añades frontend embebido)

## logging
- No loggear tokens, contraseñas, seeds sensibles.
- Nivel INFO en producción; DEBUG solo local.
- Sanitizar excepciones -> mensaje genérico al cliente.

## monitoreo
- Alertas sobre 401/403 anómalos.
- Métricas de tasa de generación sintética.

## handling de incidentes
1. Confirmar impacto (scope + vector).
2. Aislar (revocar claves, deshabilitar endpoints).
3. Parche rápido / hotfix.
4. Rotar secretos afectados.
5. Notificar (si aplica) y documentar.
6. Lección aprendida / mejora.

## política de divulgación responsable
No publicar detalles exploit hasta parche disponible en main. Atribución opcional bajo petición.

## checklist antes de release público
- [ ] Sin .env, certs, secrets en git log
- [ ] Claves rotadas tras limpieza
- [ ] .env.example actualizado
- [ ] Dependencias auditadas
- [ ] CORS y Socket.IO restringidos
- [ ] Rate limiting activo
- [ ] Validaciones y límites añadidos
- [ ] Headers de seguridad aplicados
- [ ] Tests pasan
- [ ] SECURITY.md presente

## herramientas recomendadas
- pre-commit (ruff, black, detect-secrets)
- gitleaks / trufflehog
- pip-audit / safety
- bandit (análisis estático)
- docker scout / trivy (imágenes)

## contacto urgente
miguelangeldiezbeltran@gmail.com – usar asunto: SECURITY REPORT