from __future__ import annotations

import re
import statistics

import pymupdf

from .modelos import Reflexion
from .texto import MESES, limpiar, sin_acentos

_CONTINUA = re.compile(r"contin[uú]a al abrir|\(cont\.?\)", re.IGNORECASE)
_MARCA = re.compile(r"^(?:PARA PENSAR|ORACI[OÓ]N\s*:|VISITE NUESTRA)", re.IGNORECASE)


def leer_reflexion(ruta: str) -> Reflexion | None:
    documento = pymupdf.open(ruta)
    try:
        if documento.page_count < 1:
            return None
        portada = _lineas(documento[0], derecha=True)
        inicio = next((i for i, linea in enumerate(portada) if _es_boletin(linea["texto"])), None)
        if inicio is None:
            return None
        paginas = [portada[inicio + 1 :]]
        siguiente = next(
            (
                pagina
                for pagina in documento[1:]
                if len(pagina.get_text().strip()) > 40
            ),
            None,
        )
        if siguiente is not None:
            paginas.append(_lineas(siguiente, derecha=False))
    finally:
        documento.close()
    return reflexion_desde_lineas(paginas)


def reflexion_desde_lineas(paginas: list[list[dict]]) -> Reflexion | None:
    if not paginas:
        return None
    lineas = [linea for linea in paginas[0] if linea["texto"]]
    lineas = _sin_fecha(lineas)
    if not lineas:
        return None

    titulo_lineas: list[str] = []
    indice = 0
    while indice < len(lineas) and lineas[indice]["texto"][:1] not in "«“\"":
        if _MARCA.match(lineas[indice]["texto"]) or _CONTINUA.search(lineas[indice]["texto"]):
            break
        titulo_lineas.append(lineas[indice]["texto"])
        indice += 1
        if len(titulo_lineas) >= 3:
            break
    titulo = limpiar(" ".join(titulo_lineas))
    if not titulo:
        return None

    cita_lineas: list[str] = []
    while indice < len(lineas):
        texto = lineas[indice]["texto"]
        cita_lineas.append(texto)
        indice += 1
        if texto.startswith("(") or re.search(r"\d:\d", texto):
            break
        if len(cita_lineas) >= 6:
            break
    cita, referencia = _cita_y_referencia(" ".join(cita_lineas))

    lectura = None
    if indice < len(lineas) and sin_acentos(lineas[indice]["texto"]).casefold().startswith("lee "):
        lectura = limpiar(lineas[indice]["texto"])
        indice += 1

    cuerpo_paginas = [lineas[indice:]]
    cuerpo_paginas.extend(paginas[1:])
    grupos: list[str] = []
    for pagina in cuerpo_paginas:
        utiles = []
        for linea in pagina:
            if not linea["texto"]:
                continue
            if sin_acentos(linea["texto"]).upper().startswith("VISITE NUESTRA"):
                break
            if re.fullmatch(r"\d{1,2}:\d{2}", linea["texto"]):
                break
            utiles.append(linea)
        grupos.extend(_agrupar(utiles))

    parrafos: list[str] = []
    practica = None
    oracion = None
    seccion = "cuerpo"
    for grupo in grupos:
        clave = sin_acentos(grupo).upper()
        if _CONTINUA.search(grupo):
            continue
        if clave.startswith("PARA PENSAR"):
            seccion = "practica"
            practica = limpiar(re.sub(r"^PARA PENSAR Y PRACTICAR:\s*", "", grupo, flags=re.IGNORECASE)) or None
            continue
        if clave.startswith("ORACION"):
            seccion = "oracion"
            oracion = limpiar(re.sub(r"^ORACI[OÓ]N:\s*", "", grupo, flags=re.IGNORECASE)) or None
            continue
        if seccion == "practica":
            practica = limpiar(f"{practica or ''} {grupo}")
        elif seccion == "oracion":
            oracion = limpiar(f"{oracion or ''} {grupo}")
        else:
            parrafos.append(grupo)

    if not parrafos:
        return None
    return Reflexion(titulo, _pasaje_publicado(cita, referencia, lectura), parrafos, practica, oracion)


def _lineas(pagina, derecha: bool) -> list[dict]:
    ancho = pagina.rect.width
    lineas = []
    for bloque in pagina.get_text("dict")["blocks"]:
        if bloque.get("type") != 0:
            continue
        for linea in bloque["lines"]:
            texto = "".join(span["text"] for span in linea["spans"]).replace("\xa0", " ")
            texto = re.sub(r"\s+", " ", texto).strip()
            if not texto:
                continue
            x0, y0, _, _ = linea["bbox"]
            if derecha and x0 < ancho * 0.62:
                continue
            if not derecha and x0 > ancho / 3:
                continue
            lineas.append({"y": y0, "texto": texto})
    lineas.sort(key=lambda linea: linea["y"])
    return lineas


def _es_boletin(texto: str) -> bool:
    return sin_acentos(texto).upper().startswith("BOLETIN SEMANAL")


def _sin_fecha(lineas: list[dict]) -> list[dict]:
    indice = 0
    meses = "|".join(MESES)
    while indice < len(lineas):
        texto = lineas[indice]["texto"]
        clave = sin_acentos(texto).casefold()
        if re.match(rf"\d{{1,2}} de (?:{meses})\b", clave) or re.match(r"20\d{2}\b", texto):
            indice += 1
            continue
        break
    return lineas[indice:]


def _agrupar(lineas: list[dict]) -> list[str]:
    if not lineas:
        return []
    grupos: list[list[dict]] = [[lineas[0]]]
    pasos = [lineas[i]["y"] - lineas[i - 1]["y"] for i in range(1, len(lineas)) if lineas[i]["y"] > lineas[i - 1]["y"]]
    cercanos = [paso for paso in pasos if paso < 20]
    mediana = statistics.median(cercanos) if cercanos else 15
    for anterior, linea in zip(lineas, lineas[1:]):
        paso = linea["y"] - anterior["y"]
        texto_anterior = grupos[-1][-1]["texto"]
        nueva = (
            paso <= 0
            or _MARCA.match(linea["texto"])
            or _MARCA.match(texto_anterior)
            or _CONTINUA.search(linea["texto"])
            or _CONTINUA.search(texto_anterior)
            or paso >= mediana + 3
            or (
                paso >= mediana + 0.6
                and re.search(r'[.!?…]["”»]?$', texto_anterior)
                and linea["texto"][:1].isupper()
            )
        )
        if nueva:
            grupos.append([linea])
        else:
            grupos[-1].append(linea)
    return [limpiar(" ".join(pieza["texto"] for pieza in grupo)) for grupo in grupos]


def _cita_y_referencia(texto: str) -> tuple[str | None, str | None]:
    cita = None
    hallada = re.search(r"[«“\"](.+?)[»”\"]", texto)
    if hallada:
        cita = hallada.group(1).strip(" .")
    referencia = None
    citada = re.search(r"\(([^)]+)\)", texto)
    if citada:
        referencia = citada.group(1).strip()
    else:
        suelta = re.search(
            r"((?:[1-3]\s*)?[A-ZÁÉÍÓÚÑ][A-Za-záéíóúñü]+\s+\d+:\d+(?:\s*[–-]\s*\d+)?)",
            texto,
        )
        if suelta:
            referencia = suelta.group(1)
    if referencia:
        referencia = re.sub(r"(?:,|\s*·\s*)\s*NBLA\.?$", "", referencia, flags=re.IGNORECASE)
        referencia = referencia.replace("–", "-").replace("—", "-").strip(" .")
    return cita, referencia


def _pasaje_publicado(cita: str | None, referencia: str | None, lectura: str | None) -> str | None:
    partes = []
    if cita:
        partes.append(f"“{cita}”")
    if referencia:
        partes.append(f"— {referencia}" if partes else referencia)
    texto = " ".join(partes) if partes else None
    if lectura:
        texto = f"{texto} · {lectura}" if texto else lectura
    return texto
