from __future__ import annotations

import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import pymupdf
from PIL import Image

from .modelos import Boletin, Cumpleanos, Orden, Reflexion

ANCHO_SERMON = 1280


def _valor_yaml(texto: str) -> str:
    texto = texto.strip()
    if len(texto) >= 2 and texto[0] == "'" and texto[-1] == "'":
        texto = texto[1:-1].replace("''", "'").strip()
        if len(texto) >= 2 and texto[0] == "'" and texto[-1] == "'":
            return _valor_yaml(texto)
        return texto
    if len(texto) >= 2 and texto[0] == '"' and texto[-1] == '"':
        return texto[1:-1].strip()
    return texto


def cumpleanos_vigentes(raiz: Path) -> Cumpleanos | None:
    carpeta = raiz / "src/content/announcements"
    if not carpeta.exists():
        return None
    archivos = sorted(carpeta.glob("*.md"))
    if not archivos:
        return None
    texto = archivos[-1].read_text(encoding="utf-8")
    if "birthdays:" not in texto:
        return None
    bloque = texto.split("birthdays:", 1)[1]
    mes = re.search(r"month:\s*(\S+)", bloque)
    personas = [(int(dia), _valor_yaml(nombre)) for dia, nombre in re.findall(r"-\s*day:\s*(\d+)\s*\n\s*name:\s*(.+)", bloque)]
    versiculo = re.search(r"verse:\s*(.+)", bloque)
    referencia = re.search(r"reference:\s*(.+)", bloque)
    if not mes or not personas:
        return None
    return Cumpleanos(
        month=mes.group(1),
        people=personas,
        verse=_valor_yaml(versiculo.group(1)) if versiculo else None,
        reference=_valor_yaml(referencia.group(1)) if referencia else None,
    )


def escribir_sitio(
    raiz: Path,
    boletin: Boletin,
    triptico: Path,
    imagen: Path | None,
    cumpleanos: Cumpleanos | None,
) -> dict:
    orden_imagen = _orden_de_la_imagen(boletin)
    ruta_imagen = None
    if imagen and orden_imagen and orden_imagen.sermon_title:
        ruta_imagen = _guardar_imagen(raiz, imagen, orden_imagen)

    for orden in boletin.ordenes:
        destino = raiz / "src/content/service-orders" / f"{boletin.fecha.isoformat()}-{orden.slug}.md"
        destino.parent.mkdir(parents=True, exist_ok=True)
        propia = ruta_imagen if orden is orden_imagen else None
        destino.write_text(_markdown_orden(boletin, orden, propia), encoding="utf-8")

    avisos = raiz / "src/content/announcements" / f"{boletin.fecha.isoformat()}.md"
    avisos.parent.mkdir(parents=True, exist_ok=True)
    avisos.write_text(_markdown_avisos(boletin, cumpleanos), encoding="utf-8")
    reflexion = _escribir_reflexion(raiz, boletin)
    _boletin_publico(raiz, triptico, boletin)
    og = _imagen_og(raiz)
    return {
        "ordenes": [orden.time for orden in boletin.ordenes],
        "avisos": len(boletin.avisos),
        "imagen": ruta_imagen,
        "cumpleanos": cumpleanos.month if cumpleanos else None,
        "reflexion": reflexion,
        "og": og,
    }


def _orden_de_la_imagen(boletin: Boletin) -> Orden | None:
    con_mensaje = [orden for orden in boletin.ordenes if orden.sermon_title and "escuela" not in orden.title.casefold()]
    for orden in con_mensaje:
        if orden.time == "12:00":
            return orden
    return con_mensaje[0] if con_mensaje else None


def _guardar_imagen(raiz: Path, origen: Path, orden: Orden) -> str:
    nombre = f"{_slug(orden.sermon_title or 'predicacion')}-{_slug(orden.sermon_passage or 'pasaje')}.jpg"
    carpeta = raiz / "public/images/sermons"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / nombre
    with Image.open(origen) as imagen:
        rgb = imagen.convert("RGB")
        rgb.thumbnail((ANCHO_SERMON, ANCHO_SERMON), Image.Resampling.LANCZOS)
        rgb.save(destino, "JPEG", quality=82, optimize=True)
    stem = destino.stem
    optimizada = raiz / "public/images/optimized"
    optimizada.mkdir(parents=True, exist_ok=True)
    with Image.open(destino) as jpg:
        for ancho in (640, 960, 1280):
            copia = jpg.copy()
            copia.thumbnail((ancho, ancho), Image.Resampling.LANCZOS)
            copia.save(optimizada / f"{stem}-{ancho}.webp", "WEBP", quality=86, method=6)
    return f"/images/sermons/{nombre}"


def _markdown_orden(boletin: Boletin, orden: Orden, imagen: str | None) -> str:
    hora, minuto = orden.time.split(":")
    fecha = f"{boletin.fecha.isoformat()}T{int(hora):02d}:{minuto}:00-06:00"
    lineas = [
        "---",
        f"title: {_yaml(orden.title)}",
        f"date: {fecha}",
        f"time: {_yaml(orden.time)}",
        "location: Templo Gethsemaní",
    ]
    if orden.theme:
        lineas.append(f"theme: {_yaml(orden.theme)}")
    if orden.sermon_title:
        lineas.append(f"sermonTitle: {_yaml(orden.sermon_title)}")
    if orden.sermon_passage:
        lineas.append(f"sermonPassage: {_yaml(orden.sermon_passage)}")
    if imagen:
        lineas.append(f"sermonImage: {imagen}")
        alt = f"Imagen de la predicación {orden.sermon_title}"
        if orden.sermon_passage:
            alt += f", {orden.sermon_passage}"
        lineas.append(f"sermonImageAlt: {_yaml(alt)}")
    if orden.preacher:
        lineas.append(f"preacher: {_yaml(orden.preacher)}")
    lineas.append("published: true")
    lineas.append("elements:")
    for elemento in orden.elements:
        lineas.append(f"  - label: {_yaml(elemento.label)}")
        lineas.append(f"    title: {_yaml(elemento.title)}")
        if elemento.detail:
            lineas.append(f"    detail: {_yaml(elemento.detail)}")
    lineas.append("---")
    lineas.append("")
    return "\n".join(lineas)


def _markdown_avisos(boletin: Boletin, cumpleanos: Cumpleanos | None) -> str:
    lineas = [
        "---",
        f"date: {boletin.fecha.isoformat()}T12:00:00-06:00",
        "published: true",
        "items:",
    ]
    for aviso in boletin.avisos:
        lineas.append(f"  - title: {_yaml(aviso.title)}")
        lineas.append(f"    when: {_yaml(aviso.when)}")
        if aviso.detail:
            lineas.append(f"    detail: {_yaml(aviso.detail)}")
    if boletin.flores:
        lineas.append("flowers:")
        lineas.append(f"  family: {_yaml(boletin.flores.family)}")
        if boletin.flores.note:
            lineas.append(f"  note: {_yaml(boletin.flores.note)}")
        if boletin.flores.verse:
            lineas.append(f"  verse: {_yaml(boletin.flores.verse)}")
        if boletin.flores.reference:
            lineas.append(f"  reference: {_yaml(boletin.flores.reference)}")
    if cumpleanos and cumpleanos.people:
        lineas.append("birthdays:")
        lineas.append(f"  month: {cumpleanos.month}")
        lineas.append("  people:")
        for dia, nombre in cumpleanos.people:
            lineas.append(f"    - day: {dia}")
            lineas.append(f"      name: {_yaml(nombre)}")
        if cumpleanos.verse:
            lineas.append(f"  verse: {_yaml(cumpleanos.verse)}")
        if cumpleanos.reference:
            lineas.append(f"  reference: {_yaml(cumpleanos.reference)}")
    lineas.append("---")
    lineas.append("")
    return "\n".join(lineas)


def _escribir_reflexion(raiz: Path, boletin: Boletin) -> str | None:
    if not boletin.reflexion:
        return None
    carpeta = raiz / "src/content/reflections"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = _archivo_reflexion(carpeta, boletin)
    destino.write_text(_markdown_reflexion(boletin, boletin.reflexion), encoding="utf-8")
    return boletin.reflexion.title


def _archivo_reflexion(carpeta: Path, boletin: Boletin) -> Path:
    fecha = boletin.fecha.isoformat()
    for archivo in carpeta.glob("*.md"):
        texto = archivo.read_text(encoding="utf-8")
        if re.search(rf"^date:\s*{re.escape(fecha)}", texto, re.MULTILINE):
            return archivo
    base = _slug(boletin.reflexion.title if boletin.reflexion else fecha)
    destino = carpeta / f"{base}.md"
    if destino.exists():
        return carpeta / f"{base}-{fecha}.md"
    return destino


def _markdown_reflexion(boletin: Boletin, reflexion: Reflexion) -> str:
    lineas = [
        "---",
        f"title: {_yaml(reflexion.title)}",
        f"date: {boletin.fecha.isoformat()}T12:00:00-06:00",
        f"description: {_yaml(reflexion.description)}",
    ]
    if reflexion.passage:
        lineas.append(f"passage: {_yaml(reflexion.passage)}")
    lineas.extend(
        [
            "author: Boletín Vida Abundante",
            "published: true",
            "---",
            "",
        ]
    )
    lineas.append("\n\n".join(reflexion.paragraphs))
    if reflexion.practice:
        lineas.extend(["", f"**Para pensar y practicar:** {reflexion.practice}"])
    if reflexion.prayer:
        lineas.extend(["", f"**Oración:** {reflexion.prayer}"])
    lineas.append("")
    return "\n".join(lineas)


def _boletin_publico(raiz: Path, triptico: Path, boletin: Boletin) -> None:
    documento = pymupdf.open(triptico)
    try:
        utiles = [pagina for pagina in documento if len(pagina.get_text().strip()) > 40]
        if len(utiles) < 2:
            raise ValueError("El tríptico necesita la cara exterior y la interior.")
        exterior, interior = utiles[0], utiles[1]
        pdf_dir = raiz / "public/docs/boletin"
        panel_dir = raiz / "public/images/bulletin"
        _vaciar(pdf_dir)
        _vaciar(panel_dir)
        fecha = boletin.fecha.isoformat()
        publico = pymupdf.open()
        try:
            publico.insert_pdf(documento, from_page=exterior.number, to_page=exterior.number)
            publico.insert_pdf(documento, from_page=interior.number, to_page=interior.number)
            publico.save(pdf_dir / f"boletin-{fecha}.pdf", garbage=4, deflate=True)
        finally:
            publico.close()
        paneles = {}
        tamano = (0, 0)
        for pagina, cara in ((exterior, "outside"), (interior, "inside")):
            pixmap = pagina.get_pixmap(dpi=220, alpha=False)
            hoja = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            tercio = hoja.width / 3
            for indice, posicion in enumerate(("left", "center", "right")):
                panel = hoja.crop((round(indice * tercio), 0, round((indice + 1) * tercio), hoja.height))
                nombre = f"{fecha}-{cara}-{posicion}.webp"
                panel.save(panel_dir / nombre, "WEBP", quality=82, method=6)
                paneles[f"{cara}{posicion.capitalize()}"] = f"/images/bulletin/{nombre}"
                tamano = panel.size
    finally:
        documento.close()
    meses = (
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    )
    etiqueta = f"{boletin.fecha.day} de {meses[boletin.fecha.month - 1]} de {boletin.fecha.year}"
    datos = {
        "date": boletin.fecha.isoformat(),
        "label": etiqueta,
        "pdf": f"/docs/boletin/boletin-{boletin.fecha.isoformat()}.pdf",
        "panelWidth": tamano[0],
        "panelHeight": tamano[1],
        "panels": paneles,
    }
    datos_path = raiz / "src/data/bulletin.json"
    datos_path.parent.mkdir(parents=True, exist_ok=True)
    datos_path.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _imagen_og(raiz: Path) -> str | None:
    script = raiz / "scripts/generate-og-orden.mjs"
    if not script.exists() or not shutil.which("node"):
        return None
    resultado = subprocess.run(["node", str(script)], cwd=raiz, capture_output=True, text=True)
    if resultado.returncode != 0:
        return None
    return "public/images/og/orden-del-culto.jpg"


def _vaciar(carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    for archivo in carpeta.iterdir():
        if archivo.is_file():
            archivo.unlink()


def _yaml(valor: str) -> str:
    return "'" + valor.replace("'", "''") + "'"


def _slug(texto: str) -> str:
    plano = unicodedata.normalize("NFD", texto.casefold())
    plano = "".join(c for c in plano if unicodedata.category(c) != "Mn")
    plano = re.sub(r"[^a-z0-9]+", "-", plano).strip("-")
    return plano[:80] or "predicacion"
