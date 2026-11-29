from __future__ import annotations

import re
from pathlib import Path

import pymupdf

from .modelos import Cumpleanos
from .texto import MESES, sin_acentos

LINEA = re.compile(
    r"^(?:día\s*)?(\d{1,2})\s*(?:de\s+[a-záéíóú]+)?\s*[:.\-–—]\s*(.+)$",
    re.IGNORECASE,
)
LINEA_NOMBRE = re.compile(r"^(\d{1,2})\s+([A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.'-]+(?:\s+[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.'-]+){1,5})$")


def leer_cumpleanos(ruta: str, actual: Cumpleanos | None = None) -> Cumpleanos:
    texto = _leer_texto(ruta)
    personas = []
    vistos: set[tuple[int, str]] = set()
    for crudo in texto.splitlines():
        linea = re.sub(r"\s+", " ", crudo).strip(" •·-\t")
        if not linea:
            continue
        hallado = LINEA.match(linea) or LINEA_NOMBRE.match(linea)
        if not hallado:
            continue
        dia = int(hallado.group(1))
        nombre = re.sub(r"\s+", " ", hallado.group(2)).strip(" .")
        if not 1 <= dia <= 31 or len(nombre) < 5 or "@" in nombre:
            continue
        clave = (dia, nombre.casefold())
        if clave in vistos:
            continue
        vistos.add(clave)
        personas.append((dia, nombre))
    if not personas:
        raise ValueError("El archivo de cumpleaños no tiene una lista reconocible (por ejemplo, «3: Itzel Guadalupe Aguilera Infante»).")
    personas.sort(key=lambda persona: (persona[0], persona[1]))
    mes = _mes(texto) or (actual.month if actual else "")
    if not mes:
        raise ValueError("El archivo de cumpleaños no dice el mes. Déjalo escrito, por ejemplo «Cumpleaños de diciembre».")
    return Cumpleanos(
        month=mes,
        people=personas,
        verse=actual.verse if actual else None,
        reference=actual.reference if actual else None,
    )


def _leer_texto(ruta: str) -> str:
    path = Path(ruta)
    if path.suffix.casefold() in {".txt", ".text"}:
        crudo = path.read_bytes()
        for codificacion in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                return crudo.decode(codificacion)
            except UnicodeDecodeError:
                continue
        return crudo.decode("latin-1")
    documento = pymupdf.open(ruta)
    try:
        return "\n".join(pagina.get_text() for pagina in documento)
    finally:
        documento.close()


def _mes(texto: str) -> str:
    plano = sin_acentos(texto).casefold()
    for nombre in MESES:
        if nombre in plano:
            return nombre
    return ""
