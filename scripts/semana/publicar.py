from __future__ import annotations

from pathlib import Path

from .modelos import Boletin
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
) -> dict:
    boletin = leer_boletin(str(triptico))
    vigente = cumpleanos_vigentes(raiz)
    if cumpleanos_pdf:
        cumpleanos = leer_cumpleanos(str(cumpleanos_pdf), vigente)
        origen_cumpleanos = "pdf"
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
    return {
        "boletin": boletin,
        "sitio": sitio,
        "obs": str(paquete),
        "holyrics": str(copiado) if copiado else None,
        "cumpleanos": origen_cumpleanos,
        "imagen": sitio["imagen"],
    }


def resumen(resultado: dict) -> str:
    boletin: Boletin = resultado["boletin"]
    horas = ", ".join(orden.time for orden in boletin.ordenes)
    lineas = [
        f"Domingo {boletin.fecha.isoformat()}",
        f"Órdenes: {horas}",
        f"Avisos: {resultado['sitio']['avisos']}",
        f"Cumpleaños: {resultado['cumpleanos']}"
        + (f" ({resultado['sitio']['cumpleanos']})" if resultado["sitio"]["cumpleanos"] else ""),
        f"Imagen de la predicación: {'sí' if resultado['imagen'] else 'no se actualizó'}",
        f"OBS y Holyrics: {resultado['obs']}",
    ]
    if resultado["holyrics"]:
        lineas.append(f"Copiado al repo de Holyrics: {resultado['holyrics']}")
    return "\n".join(lineas)
