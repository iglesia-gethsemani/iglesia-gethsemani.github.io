from __future__ import annotations

import re
from datetime import date

import pymupdf

from .modelos import Aviso, Boletin, Elemento, Flores, Orden
from .parse_reflexion import leer_reflexion
from .referencias import (
    extraer_referencia,
    extraer_referencia_final,
    normalizar_referencia,
    separar_cita_y_referencia,
)
from .texto import (
    DIAS,
    MESES,
    MES_POR_NUMERO,
    limpiar,
    normalizar_detalle_referencia,
    parece_referencia,
    sin_acentos,
    titulo_servicio,
    unir_renglones,
)

INICIO_ELEMENTO = re.compile(
    r"^(?:·|•)\s*(Preludio|Llamamiento|Oración|Himno|Lectura|Saludos|Mensaje|Texto|Estudio|Avisos|Bendición|Doxología)\b",
    re.IGNORECASE,
)


def leer_boletin(ruta: str) -> Boletin:
    documento = pymupdf.open(ruta)
    try:
        paginas = [_lineas(pagina) for pagina in documento if len(pagina.get_text().strip()) > 40]
    finally:
        documento.close()
    if not paginas:
        raise ValueError("El PDF del tríptico no tiene texto. ¿Es una imagen escaneada?")

    fecha = _fecha(paginas)
    ordenes = []
    flores = None
    avisos: list[Aviso] = []
    cumpleanos: list[tuple[int, str]] = []
    for columnas in paginas:
        for columna in columnas:
            if _es_orden(columna):
                ordenes.append(_orden(columna))
            if any("LAS FLORES" in sin_acentos(linea).upper() for linea in columna):
                flores = _flores(columna)
            if _contiene(columna, "AVISOS"):
                avisos, cumpleanos = _avisos(columna, fecha)
    ordenes.sort(key=lambda orden: orden.time)
    if not ordenes:
        raise ValueError("No encontré un orden de culto en el tríptico.")
    return Boletin(fecha, ordenes, avisos, flores, cumpleanos, leer_reflexion(ruta))


def _lineas(pagina) -> list[list[str]]:
    ancho = pagina.rect.width
    columnas: list[list[tuple[float, str]]] = [[], [], []]
    for bloque in pagina.get_text("dict")["blocks"]:
        if bloque.get("type") != 0:
            continue
        for linea in bloque["lines"]:
            texto = "".join(span["text"] for span in linea["spans"]).strip()
            if not texto:
                continue
            x0, y0, _, _ = linea["bbox"]
            indice = min(2, int(x0 / (ancho / 3)))
            columnas[indice].append((y0, texto))
    return [unir_renglones([texto for _, texto in sorted(columna)]) for columna in columnas]


def _fecha(paginas: list[list[list[str]]]) -> date:
    texto = "\n".join(linea for columnas in paginas for columna in columnas for linea in columna)
    meses = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
    # La portada dice «BOLETÍN SEMANAL / 27 de diciembre / 2026». Los avisos
    # pueden nombrar antes otra fecha, como «1 de enero».
    portada = re.search(
        rf"bolet[ií]n\s+semanal\s+(\d{{1,2}})\s+de\s+({meses})\s+(20\d{{2}})",
        texto,
        re.IGNORECASE,
    )
    if not portada:
        raise ValueError("No encontré la fecha del boletín (por ejemplo, «27 de diciembre 2026»).")
    return date(int(portada.group(3)), MESES[portada.group(2).casefold()], int(portada.group(1)))


def _contiene(columna: list[str], encabezado: str) -> bool:
    return any(encabezado in sin_acentos(linea).upper() for linea in columna[:8])


def _es_orden(columna: list[str]) -> bool:
    if not columna or not re.fullmatch(r"\d{1,2}:\d{2}", columna[0]):
        return False
    return any(INICIO_ELEMENTO.match(linea) for linea in columna)


def _orden(columna: list[str]) -> Orden:
    hora = columna[0]
    titulo_lineas = []
    tema_lineas = []
    cuerpo: list[str] = []
    fase = "titulo"
    for linea in columna[1:]:
        if sin_acentos(linea).upper().startswith("NUESTROS SERVICIOS"):
            break
        if (
            fase == "titulo"
            and not linea.startswith(("·", "•"))
            and linea.upper() == linea
            and len(linea) < 48
            and (
                not INICIO_ELEMENTO.match(linea)
                or (
                    titulo_lineas
                    and re.search(r"\b(Y|DE|DEL|LA|EL)$", sin_acentos(titulo_lineas[-1]).upper())
                )
            )
        ):
            titulo_lineas.append(linea)
            continue
        if fase == "titulo":
            fase = "tema"
        if fase == "tema" and not INICIO_ELEMENTO.match(linea) and sin_acentos(linea).upper() != "DIRIGE":
            tema_lineas.append(linea)
            continue
        fase = "cuerpo"
        cuerpo.append(linea)

    elementos, director, predicador_extra = _elementos(cuerpo)
    if director:
        elementos.append(Elemento("Dirección", director))
    sermon_title, sermon_passage, preacher = _predicacion(elementos, predicador_extra)
    tema = _tema(tema_lineas, sermon_title)
    for elemento in elementos:
        if elemento.detail and "serie: Guerra de palabras" in elemento.detail:
            tema = tema or "Guerra de palabras"
            elemento.detail = elemento.detail.replace(" · serie: Guerra de palabras", "")
    return Orden(
        time=hora,
        title=titulo_servicio(" ".join(titulo_lineas).replace("  ", " ")) or "Orden del culto",
        theme=tema,
        sermon_title=sermon_title,
        sermon_passage=sermon_passage,
        preacher=preacher,
        director=director,
        elements=elementos,
    )


def _elementos(cuerpo: list[str]) -> tuple[list[Elemento], str | None, str | None]:
    piezas: list[list[str]] = []
    director = None
    predicador = None
    indice = 0
    while indice < len(cuerpo):
        linea = cuerpo[indice]
        clave = sin_acentos(linea).casefold()
        if clave == "dirige" or clave.startswith("dirige:"):
            if clave.startswith("dirige:"):
                director = re.sub(r"^Dirige:\s*", "", linea, flags=re.IGNORECASE).strip()
            elif indice + 1 < len(cuerpo):
                director = cuerpo[indice + 1]
            indice += 1
            while indice < len(cuerpo):
                if _es_seccion_extra(cuerpo[indice]):
                    break
                indice += 1
            break
        if _es_seccion_extra(linea):
            break
        if re.match(r"^(?:·|•)\s*\S", linea):
            piezas.append([linea.lstrip("·• ").strip()])
        elif piezas:
            piezas[-1].append(linea)
        indice += 1

    elementos = []
    for pieza in piezas:
        titulo, detalle, rol = _partir_elemento(pieza)
        if rol:
            predicador = rol
        elementos.append(Elemento(_etiqueta(titulo), titulo, detalle))
    return elementos, director, predicador


def _es_seccion_extra(linea: str) -> bool:
    clave = sin_acentos(linea).casefold()
    return clave.startswith("cumplean") or clave.startswith("nuestros servicios")


def _unir_resto_referencia(resto: list[str]) -> list[str]:
    if len(resto) < 2:
        return resto
    unido: list[str] = []
    indice = 0
    while indice < len(resto):
        linea = resto[indice]
        if (
            unido
            and re.fullmatch(r"\d+[a-z]?", linea.strip())
            and re.search(r"\d\s*$", unido[-1])
        ):
            unido[-1] = f"{unido[-1]}:{linea.strip()}"
        else:
            unido.append(linea)
        indice += 1
    return unido


def _partir_elemento(pieza: list[str]) -> tuple[str, str | None, str | None]:
    bruta = limpiar(pieza[0].lstrip("·• "))
    etiqueta, despues_bruto = _dividir_etiqueta(bruta)
    cabeza = _normalizar_encabezado(etiqueta)
    resto = _unir_resto_referencia(pieza[1:])
    predicador = None
    if resto and _es_persona(resto[0]) and sin_acentos(cabeza).casefold().startswith("mensaje"):
        predicador = resto[0]
        resto = [predicador]
    limpio = []
    for linea in resto:
        if re.match(r"Maestr[oa]\s*:", linea, re.IGNORECASE):
            predicador = _rol_docente(linea)
        else:
            limpio.append(linea)
    resto = limpio
    detalle_partes = [p for p in [despues_bruto, *resto] if p and p.strip()]
    detalle = " ".join(detalle_partes).strip() or None
    cabeza, detalle = _ajustar_cabeza_y_detalle(cabeza, detalle)
    if cabeza.casefold().startswith("mensaje") and detalle:
        citado = re.search(r"“([^”]+)”", detalle)
        if citado:
            cabeza = f"Mensaje “{citado.group(1)}”"
            detalle = re.sub(r"^“[^”]+”\s*", "", detalle).strip() or None
    if cabeza.casefold().startswith("estudio") and detalle:
        serie = re.search(r"“([^”]+)”", f"{cabeza} {detalle}")
        clase = re.search(r"Clase\s+\d+\s*:\s*(.+)", detalle, re.IGNORECASE)
        if clase:
            nombre = re.sub(r"\s+", " ", clase.group(1)).strip(" .")
            cabeza = "Estudio"
            detalle = f"Clase {re.search(r'\d+', clase.group(0)).group(0)} “{nombre}”"
            if predicador:
                detalle = f"{detalle} · {predicador}"
            if serie and "guerra" in sin_acentos(serie.group(1)).casefold():
                detalle = f"{detalle} · serie: Guerra de palabras"
    if detalle and re.match(r"(?:himno|doxolog)", sin_acentos(cabeza), re.IGNORECASE) and detalle.startswith("“"):
        cabeza = f"{cabeza} {detalle}"
        detalle = None
    if detalle:
        detalle = re.sub(r"\s+", " ", detalle).strip(" .")
        detalle = normalizar_detalle_referencia(detalle)
    return cabeza, detalle or None, predicador


def _dividir_etiqueta(cabeza: str) -> tuple[str, str | None]:
    if re.match(r"(?:himno|doxolog)", sin_acentos(cabeza), re.IGNORECASE):
        return cabeza, None
    coincidencia = re.match(r"^(.+?)(?<!\d):\s*(.+)$", cabeza, re.DOTALL)
    if not coincidencia:
        return cabeza, None
    return coincidencia.group(1).strip(), coincidencia.group(2).strip() or None


def _ajustar_cabeza_y_detalle(cabeza: str, detalle: str | None) -> tuple[str, str | None]:
    base = sin_acentos(cabeza).casefold()
    texto = (detalle or "").strip()
    bloque = f"{cabeza} {texto}".strip()

    if "“" in cabeza and ("consagr" in base or base.startswith("texto para")):
        cabeza = re.sub(r"\s*“.*$", "", cabeza).strip()

    texto = re.sub(r"\s*Dirige:.*$", "", texto, flags=re.IGNORECASE).strip()
    texto = re.sub(r"\s*CUMPLEA.*$", "", texto, flags=re.IGNORECASE).strip()

    if "consagr" in base:
        referencia = extraer_referencia_final(bloque) or extraer_referencia(texto)
        return _titulo_texto_liturgico(cabeza), referencia

    if base.startswith("bendicion"):
        _, referencia = separar_cita_y_referencia(texto or bloque)
        if referencia:
            cabeza = "Bendición pastoral" if "pastoral" in base else "Bendición"
            return cabeza, referencia

    if base.startswith("lectura") and texto:
        canon = normalizar_referencia(texto.strip())
        if canon and canon == texto.strip():
            return cabeza, canon

    if texto and " · " not in texto:
        canon = normalizar_referencia(texto.strip())
        if canon and canon == texto.strip():
            return cabeza, canon

    return cabeza, texto or None


def _titulo_texto_liturgico(cabeza: str) -> str:
    if cabeza.casefold().startswith("texto para consagr"):
        return "Texto para consagración"
    if "confesion" in sin_acentos(cabeza).casefold():
        return "Texto para confesión de pecados"
    return cabeza


def _normalizar_encabezado(texto: str) -> str:
    texto = limpiar(texto.lstrip("·• "))
    texto = re.sub(r"\bHimno(?:\s+No\.?)?\s+(\d+)\s*:?\s*", r"Himno No. \1 ", texto, count=1, flags=re.IGNORECASE)
    texto = re.sub(r"\bDoxología No\.\s*", "Doxología No. ", texto, flags=re.IGNORECASE)
    texto = re.sub(r":\s*(?=“)", " ", texto)
    texto = re.sub(r"\s+:", ":", texto)
    texto = re.sub(r"(\d)\s+:", r"\1:", texto)
    texto = re.sub(r"“\s*", "“", texto)
    texto = texto.replace("Coro SION", "Coro Sión").replace("Coro Sion", "Coro Sión")
    texto = texto.replace("Lectura Devocional", "Lectura devocional")
    texto = texto.replace("Lectura Bíblica", "Lectura bíblica")
    texto = texto.replace("Bendición Pastoral", "Bendición pastoral")
    return texto


def _es_persona(linea: str) -> bool:
    return bool(re.match(r"^(Pbro\.|Presb\.|A\.G\.|Hna\.|Hno\.|Diácon|Diacon|Maestr)", linea))


def _rol_docente(linea: str) -> str:
    nombre = re.sub(r"^Maestr[oa]\s*:\s*", "", linea, flags=re.IGNORECASE).strip()
    if re.match(r"^Maestra\b", linea, re.IGNORECASE):
        return f"Hna. {nombre}"
    return f"Hno. {nombre}"


def _etiqueta(titulo: str) -> str:
    base = sin_acentos(titulo).casefold()
    if base.startswith("preludio"):
        return "Preparación"
    if "doxolog" in base or base.startswith("bendicion"):
        return "Envío"
    if "ofrenda" in base or "consagr" in base:
        return "Ofrendas"
    if base.startswith("mensaje") or "lectura" in base:
        return "Palabra"
    if base.startswith("estudio") or base.startswith("texto de estudio"):
        return "Estudio"
    if base.startswith("oracion"):
        return "Oración"
    if "saludo" in base or base.startswith("avisos") or "santa cena" in base:
        return "Comunidad"
    if "momento" in base and "oracion" in base:
        return "Oración"
    if base.startswith("himno") or "llamamiento" in base or "alabanza" in base or base.startswith("participacion"):
        return "Adoración"
    return "Adoración"


def _predicacion(elementos: list[Elemento], predicador: str | None) -> tuple[str | None, str | None, str | None]:
    sermon = None
    pasaje = None
    for elemento in elementos:
        base = sin_acentos(elemento.title).casefold()
        if base.startswith("mensaje"):
            citado = re.search(r"“([^”]+)”", elemento.title)
            sermon = citado.group(1) if citado else elemento.title
        elif base.startswith("lectura biblica") and elemento.detail:
            pasaje = normalizar_referencia(elemento.detail) or elemento.detail
        elif base == "texto de estudio" and elemento.detail and not pasaje:
            pasaje = elemento.detail
        elif base == "estudio" and elemento.detail and not sermon:
            clase = re.search(r"(Clase\s+\d+)\s+“([^”]+)”", elemento.detail)
            if clase:
                sermon = f"{clase.group(1)} “{clase.group(2)}”"
    return sermon, pasaje, predicador


def _tema(lineas: list[str], sermon: str | None) -> str | None:
    if not lineas:
        if sermon and "guerra de palabras" in sin_acentos(sermon).casefold():
            return "Guerra de palabras"
        return None
    referencia = next((linea for linea in lineas if parece_referencia(linea)), None)
    versiculo = [linea for linea in lineas if linea != referencia]
    if versiculo and referencia:
        cita = " ".join(versiculo).strip("“”")
        return f"“{cita}” — {referencia}"
    if sermon and re.search(r"guerra de palabras", sin_acentos(" ".join(lineas)), re.IGNORECASE):
        return "Guerra de palabras"
    return " ".join(lineas)


def _flores(columna: list[str]) -> Flores | None:
    texto = unir_renglones(columna)
    try:
        inicio = next(i for i, linea in enumerate(texto) if "ofrendadas por" in linea.casefold())
    except StopIteration:
        return None
    resto = []
    for linea in texto[inicio + 1 :]:
        if re.search(r"Cuauhtémoc|Tel\.|Registro constitutivo", linea):
            break
        resto.append(linea)
    if not resto:
        return None
    familia = resto[0]
    cuerpo = resto[1:]
    referencia = None
    if cuerpo and (parece_referencia(cuerpo[-1]) or extraer_referencia(cuerpo[-1])):
        bruta = cuerpo.pop()
        referencia = normalizar_referencia(bruta) or extraer_referencia(bruta) or bruta
    notas: list[str] = []
    versos: list[str] = []
    for linea in cuerpo:
        if linea[:1] in "\"“«" or versos:
            versos.append(linea.strip("“”\"«»"))
        else:
            notas.append(linea)
    nota = " ".join(notas).strip() or None
    versiculo = " ".join(versos).strip("“”\"«»") or None
    return Flores(familia, nota, versiculo, referencia)


def _avisos(columna: list[str], fecha: date) -> tuple[list[Aviso], list[tuple[int, str]]]:
    seccion = "avisos"
    mes_aviso = fecha.month
    avisos: list[Aviso] = []
    cumpleanos: list[tuple[int, str]] = []
    viñetas: list[tuple[str, int]] = []
    for linea in columna:
        clave = sin_acentos(linea).upper()
        if "LAS FLORES" in clave or clave.startswith("FUERON OFRENDADAS"):
            break
        if clave.startswith("AVISOS"):
            seccion = "avisos"
            continue
        if clave in MESES or clave.rstrip(".") in {nombre.upper() for nombre in MESES}:
            seccion = "calendario"
            mes_aviso = MESES[sin_acentos(linea).casefold().rstrip(".")]
            continue
        if clave.startswith("CUMPLEANOS"):
            seccion = "cumpleanos"
            continue
        if seccion == "cumpleanos":
            persona = re.match(r"^[•·-]?\s*Día\s+(\d{1,2})\s*:\s*(.+)$", linea, re.IGNORECASE)
            if persona:
                cumpleanos.append((int(persona.group(1)), persona.group(2).strip()))
            continue
        if seccion not in {"avisos", "calendario"}:
            continue
        if linea.startswith(("·", "•")):
            viñetas.append((linea.lstrip("·• ").strip(), mes_aviso))
        elif viñetas:
            texto, mes = viñetas[-1]
            viñetas[-1] = (f"{texto} {linea}", mes)
    for texto, mes in viñetas:
        avisos.append(_aviso(texto, fecha, mes))
    return avisos, cumpleanos


def _aviso(texto: str, fecha: date, mes: int) -> Aviso:
    texto = texto.replace("al terminal ", "al terminar ")
    texto = texto.replace("Coro SION", "Coro Sión").replace("Coro Sion", "Coro Sión")
    cuando = f"{fecha.day} de {MES_POR_NUMERO[fecha.month]}"
    celebracion = re.match(r"Este domingo se celebrará (?:la |el )?(.+?),\s*(.+)$", texto, re.IGNORECASE)
    if celebracion:
        return Aviso(celebracion.group(1).strip(), cuando, _oracion(celebracion.group(2)))
    ausencia = re.match(r"Este domingo no (?:tendremos|habrá) (.+)$", texto, re.IGNORECASE)
    if ausencia:
        cuerpo = ausencia.group(1).rstrip(".")
        titulo = "Sin culto vespertino" if "vespertino" in cuerpo.casefold() else f"No habrá {cuerpo[0].lower()}{cuerpo[1:]}"
        if "vespertino" in cuerpo.casefold():
            return Aviso("Sin culto vespertino", cuando, "No se celebrará el Culto Vespertino de Adoración de las 18:00.")
        return Aviso(titulo, cuando, f"No se celebrará {cuerpo}.")
    con_mes = re.match(
        rf"(?:{'|'.join(DIAS)})\s+(\d{{1,2}})\s+de\s+({'|'.join(MESES)})"
        rf"(?:\s+a las\s+(\d{{1,2}}:\d{{2}})\s*horas?)?"
        rf"\s*(?:[–\-—]\s*)?(.+)$",
        texto,
        re.IGNORECASE,
    )
    if con_mes:
        dia = int(con_mes.group(1))
        mes_nombre = sin_acentos(con_mes.group(2)).casefold()
        hora = con_mes.group(3)
        evento = con_mes.group(4).strip(" –-—")
        titulo, detalle = _titulo_evento(evento, hora)
        return Aviso(titulo, f"{dia} de {MES_POR_NUMERO[MESES[mes_nombre]]}", detalle)
    calendario = re.match(
        rf"({'|'.join(DIAS)})\s+(\d{{1,2}})\s*(?:a las\s+(\d{{1,2}}:\d{{2}})\s*horas?)?\s*[–\-—]\s*(.+)$",
        texto,
        re.IGNORECASE,
    )
    if calendario:
        dia = int(calendario.group(2))
        hora = calendario.group(3)
        evento = calendario.group(4).strip()
        titulo, detalle = _titulo_evento(evento, hora)
        return Aviso(titulo, f"{dia} de {MES_POR_NUMERO[mes]}", detalle)
    suelto = re.match(
        rf"({'|'.join(DIAS)})\s+(\d{{1,2}})\s+a las\s+(\d{{1,2}}:\d{{2}})\s*horas?\s+(.+)$",
        texto,
        re.IGNORECASE,
    )
    if suelto:
        titulo, detalle = _titulo_evento(suelto.group(4), suelto.group(3))
        return Aviso(titulo, f"{int(suelto.group(2))} de {MES_POR_NUMERO[mes]}", detalle)
    return Aviso(texto.rstrip("."), cuando, None)


def _titulo_evento(evento: str, hora: str | None) -> tuple[str, str | None]:
    base = sin_acentos(evento).casefold()
    if "santa cena" in base and "pozole" in base:
        return "Santa Cena y venta de pozole", "Celebración de Santa Cena y venta de pozole por la Sociedad Femenil “Eunice”."
    if "accion de gracias" in base:
        return "Culto de Acción de Gracias", "A las 17:00, dirigido por la Sociedad Femenil “Eunice”."
    if "cantata" in base:
        return "Cantata navideña del Coro Sión", "Participación del Coro Sión."
    if "tarde navide" in base:
        return "Tarde navideña", None
    if "infantil" in base:
        return "Participación del Departamento Infantil", None
    if "navidad" in base:
        detalle = "Participación del Coro Sión." if "coro" in base else None
        return "Culto especial de Navidad", detalle
    if "fin de ano" in base:
        return "Culto especial de Fin de Año", f"A las {hora}." if hora else None
    titulo = evento.rstrip(".")
    detalle = f"A las {hora}." if hora else None
    return titulo, detalle


def _oracion(texto: str) -> str:
    texto = texto.strip()
    if texto and texto[0].islower():
        texto = texto[0].upper() + texto[1:]
    if not texto.endswith("."):
        texto += "."
    return texto
