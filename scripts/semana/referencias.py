from __future__ import annotations

import re
import unicodedata


def sin_acentos(texto: str) -> str:
    normal = unicodedata.normalize("NFD", texto)
    return "".join(c for c in normal if unicodedata.category(c) != "Mn")


def _limpiar_fragmento(texto: str) -> str:
    texto = texto.replace("«", "“").replace("»", "”")
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto

# Nombre canónico con acentos (clave sin acentos, minúsculas).
_LIBROS: dict[str, str] = {
    "genesis": "Génesis",
    "exodo": "Éxodo",
    "levitico": "Levítico",
    "numeros": "Números",
    "deuteronomio": "Deuteronomio",
    "josue": "Josué",
    "jueces": "Jueces",
    "rut": "Rut",
    "1 samuel": "1 Samuel",
    "2 samuel": "2 Samuel",
    "1 reyes": "1 Reyes",
    "2 reyes": "2 Reyes",
    "1 cronicas": "1 Crónicas",
    "2 cronicas": "2 Crónicas",
    "esdras": "Esdras",
    "nehemias": "Nehemías",
    "ester": "Ester",
    "job": "Job",
    "salmo": "Salmo",
    "salmos": "Salmos",
    "proverbios": "Proverbios",
    "eclesiastes": "Eclesiastés",
    "cantares": "Cantares",
    "isaias": "Isaías",
    "jeremias": "Jeremías",
    "lamentaciones": "Lamentaciones",
    "ezequiel": "Ezequiel",
    "daniel": "Daniel",
    "oseas": "Oseas",
    "joel": "Joel",
    "amos": "Amós",
    "abdias": "Abdías",
    "jonas": "Jonás",
    "miqueas": "Miqueas",
    "nahum": "Nahúm",
    "habacuc": "Habacuc",
    "sofonias": "Sofonías",
    "hageo": "Hageo",
    "zacarias": "Zacarías",
    "malaquias": "Malaquías",
    "mateo": "Mateo",
    "marcos": "Marcos",
    "lucas": "Lucas",
    "juan": "Juan",
    "hechos": "Hechos",
    "romanos": "Romanos",
    "1 corintios": "1 Corintios",
    "2 corintios": "2 Corintios",
    "galatas": "Gálatas",
    "efesios": "Efesios",
    "filipenses": "Filipenses",
    "colosenses": "Colosenses",
    "1 tesalonicenses": "1 Tesalonicenses",
    "2 tesalonicenses": "2 Tesalonicenses",
    "1 timoteo": "1 Timoteo",
    "2 timoteo": "2 Timoteo",
    "tito": "Tito",
    "filemon": "Filemón",
    "hebreos": "Hebreos",
    "santiago": "Santiago",
    "1 pedro": "1 Pedro",
    "2 pedro": "2 Pedro",
    "1 juan": "1 Juan",
    "2 juan": "2 Juan",
    "3 juan": "3 Juan",
    "judas": "Judas",
    "apocalipsis": "Apocalipsis",
}

_REFERENCIA_COMPLETA = re.compile(
    r"^((?:\d\s*)?[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+(?:\s+[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+)?)"
    r"\s+(\d+)"
    r"(?:\s*:\s*(\d+)(?:\s*-\s*(\d+))?)?"
    r"([a-z])?"
    r"\Z",
    re.IGNORECASE,
)

_REFERENCIA_SUELTA = re.compile(
    r"((?:\d\s*)?[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+(?:\s+[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+)?)"
    r"\s+(\d+)"
    r"(?:\s*:\s*(\d+)(?:\s*-\s*(\d+))?)?"
    r"([a-z])?",
    re.IGNORECASE,
)

_DOBLE_DOS_PUNTOS = re.compile(r"(\d+)\s*:\s*(\d+)\s*:\s*(\d+)")


def _clave_libro(nombre: str) -> str:
    return sin_acentos(nombre).casefold().replace(".", "").strip()


def _nombre_canonico(nombre: str) -> str | None:
    clave = _clave_libro(nombre)
    return _LIBROS.get(clave)


def _armar_referencia(libro: str, capitulo: str, versiculo: str | None, fin: str | None, sufijo: str) -> str | None:
    canon = _nombre_canonico(libro)
    if not canon:
        return None
    texto = f"{canon} {capitulo}"
    if versiculo:
        if fin and fin != versiculo:
            texto += f":{versiculo}-{fin}"
        else:
            texto += f":{versiculo}"
    if sufijo:
        texto += sufijo
    return texto


def corregir_rango_doble_dos_puntos(texto: str) -> str:
    def reemplazar(coincidencia: re.Match[str]) -> str:
        cap, ini, fin = coincidencia.group(1), coincidencia.group(2), coincidencia.group(3)
        return f"{cap}:{ini}-{fin}"

    return _DOBLE_DOS_PUNTOS.sub(reemplazar, texto)


def normalizar_referencia(texto: str) -> str | None:
    limpio = corregir_rango_doble_dos_puntos(_limpiar_fragmento(texto.strip().rstrip(".,;")))
    if " · " in limpio or "·" in limpio:
        return None
    coincidencia = _REFERENCIA_COMPLETA.match(limpio)
    if not coincidencia:
        return None
    libro, capitulo, versiculo, fin, sufijo = coincidencia.groups()
    if _clave_libro(libro) not in _LIBROS:
        return None
    return _armar_referencia(libro, capitulo, versiculo, fin, sufijo or "")


def parece_referencia_biblica(texto: str) -> bool:
    return normalizar_referencia(texto) is not None


def extraer_referencia(texto: str) -> str | None:
    """Devuelve la primera referencia bíblica encontrada en el texto."""
    texto = corregir_rango_doble_dos_puntos(texto)
    for coincidencia in _REFERENCIA_SUELTA.finditer(texto):
        fragmento = coincidencia.group(0).strip()
        libro = coincidencia.group(1)
        if _clave_libro(libro) not in _LIBROS:
            continue
        normalizada = normalizar_referencia(fragmento)
        if normalizada:
            return normalizada
    return None


def extraer_referencia_final(texto: str) -> str | None:
    """Referencia pegada al final (p. ej. después de una comilla de cierre)."""
    texto = corregir_rango_doble_dos_puntos(texto)
    pegada = re.search(
        r'(?:[”"»\u201d]|\.)\s*((?:\d\s*)?[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+(?:\s+[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+)?\s+\d+(?:\s*:\s*\d+(?:\s*-\s*\d+)?)?[a-z]?)\s*$',
        texto,
        re.IGNORECASE,
    )
    if pegada:
        return normalizar_referencia(pegada.group(1))
    partes = texto.rsplit(" ", 8)
    for ancho in range(1, min(6, len(partes)) + 1):
        candidato = " ".join(partes[-ancho:])
        if parece_referencia_biblica(candidato):
            return normalizar_referencia(candidato)
    return extraer_referencia(texto)


def separar_cita_y_referencia(texto: str) -> tuple[str | None, str | None]:
    """Parte versículo citado y referencia cuando vienen pegados (Bendición, etc.)."""
    texto = _limpiar_fragmento(texto)
    texto = re.sub(r"(?<=\d|[a-z])(?=[“«\"])", " ", texto, flags=re.IGNORECASE)
    referencia = extraer_referencia(texto)
    if not referencia:
        return texto or None, None
    pos = texto.find(referencia)
    if pos == -1:
        return texto or None, None
    resto = texto[pos + len(referencia) :].strip()
    cita = resto.strip("“”«»\"'").strip() or None
    return cita, referencia


def normalizar_texto_con_referencias(texto: str) -> str:
    if not texto:
        return texto
    texto = corregir_rango_doble_dos_puntos(texto)
    referencia = extraer_referencia(texto)
    if referencia and normalizar_referencia(texto.strip()):
        return referencia
    return texto