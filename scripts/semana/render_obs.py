from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .modelos import Boletin, Orden
from .render_sitio import _orden_de_la_imagen

ANCHO = 1920
ALTO = 1080
TINTA = (37, 43, 40)
ORO = (178, 138, 85)
CREMA = (245, 240, 232)
LADRILLO = (148, 61, 46)


def escribir_obs(boletin: Boletin, destino: Path, imagen: Path | None = None) -> Path:
    if destino.exists():
        shutil.rmtree(destino)
    banners = destino / "banners"
    banners.mkdir(parents=True)
    orden_imagen = _orden_de_la_imagen(boletin)
    materiales = []
    for orden in boletin.ordenes:
        nombre = f"orden-{orden.time.replace(':', '-')}.txt"
        (destino / nombre).write_text(_texto_orden(boletin, orden), encoding="utf-8")
        banner = banners / f"{orden.time.replace(':', '-')}.png"
        propia = imagen if orden is orden_imagen else None
        _banner(banner, boletin, orden, propia)
        materiales.append({"hora": orden.time, "titulo": orden.title, "orden": nombre, "banner": f"banners/{banner.name}"})
    (destino / "manifest.json").write_text(
        json.dumps({"fecha": boletin.fecha.isoformat(), "materiales": materiales}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (destino / "LEEME.txt").write_text(_leeme(boletin), encoding="utf-8")
    return destino


def copiar_a_holyrics(paquete: Path, repo: Path) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    base = next((repo / nombre for nombre in ("semanas", "obs", "ordenes") if (repo / nombre).is_dir()), repo / "semanas")
    destino = base / paquete.name
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(paquete, destino)
    return destino


def _texto_orden(boletin: Boletin, orden: Orden) -> str:
    fecha = boletin.fecha.strftime("%d/%m/%Y")
    bloques = [
        f"; Holyrics / OBS — {orden.time} {orden.title}",
        f"; {fecha}",
        "; Cada bloque entre líneas --- es una diapositiva.",
        "",
        "---",
        orden.time,
        orden.title,
    ]
    if orden.theme:
        bloques.append(orden.theme)
    bloques.append("---")
    for elemento in orden.elements:
        bloques.append(elemento.title)
        if elemento.detail:
            bloques.append(elemento.detail)
        bloques.append("---")
    if orden.preacher:
        bloques.extend(["Predica", orden.preacher, "---"])
    if orden.director:
        bloques.extend(["Dirige", orden.director, "---"])
    bloques.append("")
    return "\n".join(bloques)


def _banner(destino: Path, boletin: Boletin, orden: Orden, imagen: Path | None) -> None:
    if imagen and imagen.exists():
        _banner_desde_imagen(destino, imagen)
        return
    lienzo = Image.new("RGB", (ANCHO, ALTO), TINTA)
    dibujo = ImageDraw.Draw(lienzo)
    dibujo.rectangle((0, 0, 18, ALTO), fill=LADRILLO)
    dibujo.rectangle((120, 150, 420, 156), fill=ORO)
    fuente_chica = _fuente(28)
    fuente_media = _fuente(42)
    fuente_grande = _fuente(78, negrita=True)
    fuente_pasaje = _fuente(40)
    y = 190
    dibujo.text((120, y), "IGLESIA PRESBITERIANA REFORMADA GETHSEMANÍ", font=fuente_chica, fill=ORO)
    y += 70
    dibujo.text((120, y), f"{orden.time}  ·  {orden.title}", font=fuente_media, fill=CREMA)
    y += 130
    titulo = orden.sermon_title or orden.title
    for linea in _cortar(titulo, 28):
        dibujo.text((120, y), linea, font=fuente_grande, fill=CREMA)
        y += 92
    y += 20
    if orden.sermon_passage:
        dibujo.text((120, y), orden.sermon_passage, font=fuente_pasaje, fill=ORO)
        y += 70
    if orden.preacher:
        dibujo.text((120, y), orden.preacher, font=fuente_media, fill=CREMA)
    meses = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
    pie = f"{boletin.fecha.day} de {meses[boletin.fecha.month - 1]} de {boletin.fecha.year}"
    dibujo.text((120, ALTO - 120), pie, font=fuente_chica, fill=ORO)
    lienzo.save(destino, "PNG")


def _banner_desde_imagen(destino: Path, origen: Path) -> None:
    with Image.open(origen) as imagen:
        rgb = imagen.convert("RGB")
        escala = max(ANCHO / rgb.width, ALTO / rgb.height)
        nuevo = rgb.resize((round(rgb.width * escala), round(rgb.height * escala)), Image.Resampling.LANCZOS)
        izquierda = max(0, (nuevo.width - ANCHO) // 2)
        arriba = max(0, (nuevo.height - ALTO) // 2)
        nuevo.crop((izquierda, arriba, izquierda + ANCHO, arriba + ALTO)).save(destino, "PNG")


def _cortar(texto: str, limite: int) -> list[str]:
    palabras = texto.split()
    lineas: list[str] = []
    actual = ""
    for palabra in palabras:
        propuesta = palabra if not actual else f"{actual} {palabra}"
        if len(propuesta) > limite and actual:
            lineas.append(actual)
            actual = palabra
        else:
            actual = propuesta
    if actual:
        lineas.append(actual)
    return lineas or [texto]


def _fuente(tamano: int, negrita: bool = False) -> ImageFont.ImageFont:
    candidatos = [
        "/usr/share/fonts/truetype/macos/Inter-Bold.ttf" if negrita else "/usr/share/fonts/truetype/macos/Inter-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if negrita else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrita else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/Library/Fonts/Arial Bold.ttf" if negrita else "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if negrita else "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    for ruta in candidatos:
        if Path(ruta).exists():
            return ImageFont.truetype(ruta, tamano)
    return ImageFont.load_default()


def _leeme(boletin: Boletin) -> str:
    return (
        f"Material del {boletin.fecha.isoformat()} para Holyrics y OBS.\n\n"
        "Holyrics: abre cada orden-*.txt y crea una presentación de texto.\n"
        "Una línea que solo dice --- separa las diapositivas.\n\n"
        "OBS: usa los PNG de banners/ como fuente de imagen,\n"
        "en 1920×1080, antes de la predicación o del estudio.\n"
        "Si hubo imagen de la predicación, el banner de las 12:00 es esa imagen.\n"
    )
