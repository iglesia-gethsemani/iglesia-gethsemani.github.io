from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from .modelos import Boletin, Orden
from .parse_cumpleanos import leer_cumpleanos
from .parse_triptico import leer_boletin
from .render_obs import copiar_a_holyrics, escribir_obs
from .render_sitio import cumpleanos_vigentes, escribir_sitio


def publicar(
    raiz: Path,
    triptico: Path,
    imagen: Path | None = None,
    cumpleanos_pdf: Path | None = None,
    holyrics: Path | None = None,
    salida: Path | None = None,
    recargar_obs: bool = False,
) -> dict:
    boletin = leer_boletin(str(triptico))
    vigente = cumpleanos_vigentes(raiz)
    if cumpleanos_pdf:
        cumpleanos = leer_cumpleanos(str(cumpleanos_pdf), vigente)
        origen_cumpleanos = "archivo"
    else:
        cumpleanos = vigente
        origen_cumpleanos = "sin cambios" if vigente else "no había lista"
    sitio = escribir_sitio(raiz, boletin, triptico, imagen, cumpleanos)
    paquete = escribir_obs(
        boletin,
        (salida or raiz / "salida" / "holyrics") / boletin.fecha.isoformat(),
        imagen,
    )
    copiado = copiar_a_holyrics(paquete, holyrics) if holyrics else None
    letras = actualizar_letras(raiz, boletin, recargar_obs)
    return {
        "boletin": boletin,
        "sitio": sitio,
        "obs": str(paquete),
        "holyrics": str(copiado) if copiado else None,
        "cumpleanos": origen_cumpleanos,
        "imagen": sitio["imagen"],
        "letras": letras,
    }


def actualizar_letras(raiz: Path, boletin: Boletin, recargar: bool = False) -> dict:
    ordenes = _ordenes_para_letras(boletin)
    principal = next((orden for orden in ordenes if orden.time == "12:00"), ordenes[0])
    slug = _slug(boletin, principal)
    servicios = {_slug(boletin, orden): _ficha(orden, _slug(boletin, orden)) for orden in ordenes}
    carpeta = raiz / "scripts" / "lyrics"
    carpeta.mkdir(parents=True, exist_ok=True)
    banner = {**servicios[slug], "services": servicios}
    (carpeta / "banner.json").write_text(json.dumps(banner, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (carpeta / "last-service.json").write_text(
        json.dumps({"slug": slug, "day": date.today().isoformat()}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "slug": slug,
        "slugs": list(servicios),
        "recarga": _recargar_obs(slug) if recargar else "sin recargar",
    }


def _ordenes_para_letras(boletin: Boletin) -> list[Orden]:
    principales = [
        orden
        for orden in boletin.ordenes
        if orden.time in {"12:00", "18:00"} or "vespertino" in orden.title.casefold()
    ]
    if principales:
        return principales
    return [boletin.ordenes[0]]


def _slug(boletin: Boletin, orden: Orden) -> str:
    return f"{boletin.fecha.isoformat()}-{orden.slug}"


def _ficha(orden: Orden, slug: str) -> dict:
    return {
        "slug": slug,
        "director": orden.director or "",
        "preacher": orden.preacher or "",
        "sermonTitle": orden.sermon_title or "",
        "sermonPassage": orden.sermon_passage or "",
        "waitingTitle": "El culto comenzará en breve",
    }


def _recargar_obs(slug: str) -> str:
    url = "http://127.0.0.1:8099/api/reload?date=" + urllib.parse.quote(slug)
    try:
        with urllib.request.urlopen(url, timeout=4) as respuesta:
            if respuesta.status == 200:
                return "OBS recargó las letras de este culto"
    except (urllib.error.URLError, TimeoutError, OSError):
        pass
    return "OBS no estaba abierto; al abrirlo cargará este culto"


def resumen(resultado: dict) -> str:
    boletin: Boletin = resultado["boletin"]
    horas = ", ".join(orden.time for orden in boletin.ordenes)
    lineas = [
        f"Domingo {boletin.fecha.isoformat()}",
        f"Órdenes: {horas}",
        f"Avisos: {resultado['sitio']['avisos']}",
        f"Reflexión: {resultado['sitio'].get('reflexion') or 'no encontré la reflexión en el boletín'}",
        f"Cumpleaños: {resultado['cumpleanos']}"
        + (f" ({resultado['sitio']['cumpleanos']})" if resultado["sitio"]["cumpleanos"] else ""),
        f"Imagen de la predicación: {'sí' if resultado['imagen'] else 'no se actualizó'}",
        f"Letras de OBS: {', '.join(resultado['letras']['slugs'])}. {resultado['letras']['recarga']}",
    ]
    if resultado["holyrics"]:
        lineas.append(f"Copiado al repo de Holyrics: {resultado['holyrics']}")
    return "\n".join(lineas)
