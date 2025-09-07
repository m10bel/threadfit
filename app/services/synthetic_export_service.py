"""Servicio de exportación de datos sintéticos en varios formatos (JSON, CSV, PDF).

Proporciona funciones para:
- Transformar modelos ORM (User, Post, Comment) a diccionarios serializables.
- Generar respuestas StreamingResponse para CSV y PDF.
- Unificar la lógica de exportación según entidad y formato.
"""

import csv
from io import BytesIO, StringIO
from fastapi.responses import StreamingResponse
from app.db import User, Post, Comment
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)
from typing import Literal


def to_dict_user(user: User) -> dict:
    """Convierte una instancia de User a un diccionario serializable."""
    return {
        "id": str(user.id),
        "email": user.email,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "is_verified": user.is_verified,
    }


def to_dict_post(post: Post) -> dict:
    """Convierte una instancia de Post a un diccionario serializable."""
    return {
        "id": str(post.id),
        "title": post.title,
        "content": post.content,
        "is_published": post.is_published,
        "user_id": str(post.user_id),
    }


def to_dict_comment(comment: Comment) -> dict:
    """Convierte una instancia de Comment a un diccionario serializable."""
    return {
        "id": str(comment.id),
        "content": comment.content,
        "post_id": str(comment.post_id),
        "user_id": str(comment.user_id),
    }


def csv_response(data: list, fieldnames: list, filename: str):
    """
    Genera una respuesta streaming con un CSV.

    data: lista de diccionarios.
    fieldnames: orden de las columnas.
    filename: nombre del archivo a descargar.
    """
    output = StringIO()                     # Buffer en memoria para texto (CSV)
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in data:
        writer.writerow(row)
    output.seek(0)                          # Regresar el cursor al inicio
    return StreamingResponse(
        output,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


def pdf_response(title: str, headers: list, rows: list, filename: str):
    """
    Genera una respuesta streaming con un PDF tabular.

    title: título del documento.
    headers: cabeceras de la tabla.
    rows: filas (listas de valores en orden).
    filename: nombre del archivo PDF.
    """
    buffer = BytesIO()  # Buffer binario para el PDF
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=36, rightMargin=36,
        topMargin=36, bottomMargin=36,
        title=title
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title, styles["Title"]),
        Spacer(1, 12),
    ]

    # Construcción de la tabla: primera fila = headers
    table = Table([headers] + rows, repeatRows=1)

    # Estilos de la tabla: colores, fuentes, alineación y rejilla
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("BACKGROUND", (0, 1), (-1, -1), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.black),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
    ]))

    elements.append(table)
    doc.build(elements)
    buffer.seek(0)  # Posicionar al inicio para la lectura por el cliente

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def export_data(
    data: list,
    entity: Literal["user", "post", "comment"],
    format: Literal["json", "csv", "pdf", "none"] = "json"
):
    """
    Punto de entrada genérico para exportar datos.

    data: lista de objetos ORM (User/Post/Comment).
    entity: tipo de entidad a procesar.
    format: formato de salida (json | csv | pdf | none).
      none: solo confirma que se generaron los datos (no exporta).
    """
    if format == "none":
        return {"msg": "Datos generados y guardados en la base de datos."}

    # Selección de transformadores y metadatos según la entidad
    if entity == "user":
        dicts = [to_dict_user(u) for u in data]
        fields = ["id", "email", "is_active", "is_superuser", "is_verified"]
        headers = ["ID", "Email", "Activo", "Superusuario", "Verificado"]
        filename = "users"
    elif entity == "post":
        dicts = [to_dict_post(p) for p in data]
        fields = ["id", "title", "content", "is_published", "user_id"]
        headers = ["ID", "Título", "Contenido", "Publicado", "User ID"]
        filename = "posts"
    elif entity == "comment":
        dicts = [to_dict_comment(c) for c in data]
        fields = ["id", "content", "post_id", "user_id"]
        headers = ["ID", "Contenido", "Post ID", "User ID"]
        filename = "comments"
    else:
        raise ValueError("Entidad no soportada")

    # Formatos soportados
    if format == "json":
        # Devuelve directamente los diccionarios (útil para APIs)
        return {"data": dicts}
    elif format == "csv":
        return csv_response(dicts, fields, f"{filename}.csv")
    elif format == "pdf":
        # Construye filas preservando el orden de 'fields'
        rows = [[d[f] for f in fields] for d in dicts]
        return pdf_response(f"{filename.capitalize()} generados", headers, rows, f"{filename}.pdf")
    else:
        raise ValueError("Formato no soportado")