from __future__ import annotations

import re
import unicodedata

from .referencias import corregir_rango_doble_dos_puntos, normalizar_referencia, parece_referencia_biblica

MESES = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}
MES_POR_NUMERO = {numero: nombre for nombre, numero in MESES.items()}
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def limpiar(texto: str) -> str:
    texto = texto.replace("«", "“").replace("»", "”")
    texto = corregir_rango_doble_dos_puntos(texto)
    texto = re.sub(r"(\d)\s+:\s*", r"\1:", texto)
    texto = re.sub(r"(\d):\s+", r"\1:", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def sin_acentos(texto: str) -> str:
    normal = unicodedata.normalize("NFD", texto)
    return "".join(c for c in normal if unicodedata.category(c) != "Mn")


def titulo_servicio(texto: str) -> str:
    if "escuela" in sin_acentos(texto).casefold():
        palabras = []
        minusculas = {"de", "del", "la", "las", "el", "los", "y", "e", "a"}
        for indice, palabra in enumerate(texto.split()):
            base = palabra.capitalize()
            if indice and sin_acentos(palabra).casefold() in minusculas:
                base = palabra.casefold()
            palabras.append(base)
        titulo = " ".join(palabras)
        return re.sub(r"\bAntioquía\b", "“Antioquía”", titulo)
    return texto.capitalize()


def parece_referencia(texto: str) -> bool:
    if len(texto) > 120:
        return False
    if normalizar_referencia(texto.strip()):
        return True
    return bool(re.fullmatch(r"\d+:\d+", texto.strip()))


_NUEVO_RENGLON = re.compile(
    r"^(?:·|•|Preludio|Llamamiento|Oración|Himno|Lectura|Saludos|Mensaje|Texto|Estudio|Avisos|Bendición|Doxología|Dirige\b|DIRIGE|AVISOS|DICIEMBRE|CUMPLEA|NUESTROS|LAS FLORES|BOLETÍN|Maestra\b|Maestro\b)",
    re.IGNORECASE,
)
_CAMPO_NUEVO = re.compile(r"^(?:En |Por |Cuauhtémoc|Tel\.)")


def unir_renglones(renglones: list[str]) -> list[str]:
    """Une solo los cortes de línea que siguen siendo la misma frase."""
    unidos: list[str] = []
    for renglon in renglones:
        pieza = renglon.strip()
        if not pieza:
            continue
        if unidos and _continua(unidos[-1], pieza):
            unidos[-1] = f"{unidos[-1]} {pieza}"
        else:
            unidos.append(pieza)
    return [limpiar(pieza) for pieza in unidos]


def _continua(anterior: str, pieza: str) -> bool:
    if re.fullmatch(r"\d{1,2}:\d{2}", anterior) or re.fullmatch(r"\d{1,2}:\d{2}", pieza):
        return False
    clave = sin_acentos(pieza).casefold()
    if _NUEVO_RENGLON.match(pieza) or _NUEVO_RENGLON.match(clave) or _CAMPO_NUEVO.match(pieza):
        return False
    if clave.startswith("cumplean"):
        return False
    if pieza[:1].islower() or anterior.endswith((",", ";", "—", "–")):
        return True
    if re.search(r"\b(de|del|la|el|y|e|mi)$", anterior, re.IGNORECASE) and not _CAMPO_NUEVO.match(pieza):
        return True
    if anterior.count("“") > anterior.count("”") or anterior.count("«") > anterior.count("»"):
        return True
    if anterior.upper() == anterior or re.search(r"\bpor$", anterior, re.IGNORECASE):
        return False
    if anterior.rstrip().endswith(":") and parece_referencia(pieza):
        return True
    if (
        not re.search(r"[.!?…:”»\"]$", anterior)
        and pieza[:1].isupper()
        and pieza.upper() != pieza
        and "," not in pieza
        and len(pieza.split()) <= 3
        and len(pieza) <= 40
    ):
        return True
    return False


def normalizar_detalle_referencia(texto: str | None) -> str | None:
    if not texto:
        return None
    partes = [limpiar(p) for p in re.split(r"\s*·\s*", texto) if p.strip()]
    normalizadas = []
    for parte in partes:
        canon = normalizar_referencia(parte)
        normalizadas.append(canon if canon else parte)
    return " · ".join(normalizadas)
