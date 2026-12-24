from __future__ import annotations

import subprocess
from pathlib import Path

from .modelos import Boletin

RUTAS = [
    "src/content/announcements",
    "src/content/reflections",
    "src/content/service-orders",
    "src/data/bulletin.json",
    "public/docs/boletin",
    "public/images/bulletin",
    "public/images/og/orden-del-culto.jpg",
    "public/images/sermons",
    "public/images/optimized",
    "scripts/lyrics/banner.json",
    "scripts/lyrics/last-service.json",
    "scripts/lyrics/server.mjs",
]

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


def publicar_en_github(raiz: Path, boletin: Boletin) -> str:
    subprocess.run(["git", "add", "--", *RUTAS], cwd=raiz, check=True)
    cambios = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=raiz)
    if cambios.returncode == 0:
        return "No había cambios nuevos para publicar."
    mensaje = f"Publica el culto del {boletin.fecha.day} de {MESES[boletin.fecha.month - 1]}."
    hecho = subprocess.run(["git", "commit", "-m", mensaje], cwd=raiz, capture_output=True, text=True)
    if hecho.returncode != 0:
        return (hecho.stdout + hecho.stderr).strip()
    subida = subprocess.run(["git", "push", "origin", "HEAD:main"], cwd=raiz, capture_output=True, text=True)
    salida = (hecho.stdout + "\n" + subida.stdout + subida.stderr).strip()
    if subida.returncode != 0:
        return salida
    return salida + "\nLa página quedó en main y GitHub Pages la publicará."
