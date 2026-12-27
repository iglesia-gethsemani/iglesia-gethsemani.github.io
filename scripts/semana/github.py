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


def _git(raiz: Path, argumentos: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *argumentos],
        cwd=raiz,
        capture_output=True,
        text=True,
    )


def _es_ancestro(raiz: Path, posible: str, de: str) -> bool:
    return _git(raiz, ["merge-base", "--is-ancestor", posible, de]).returncode == 0


def actualizar_para_publicar(raiz: Path) -> bool:
    """Trae main de GitHub para publicar con el lector actual.

    Devuelve True si el código local cambió y hay que reiniciar el proceso.
    """
    traida = _git(raiz, ["fetch", "origin", "main"])
    if traida.returncode != 0:
        detalle = (traida.stdout + traida.stderr).strip() or "git fetch origin main"
        raise RuntimeError(f"No pude actualizar el sitio desde GitHub.\n{detalle}")

    cabeza = _git(raiz, ["rev-parse", "HEAD"]).stdout.strip()
    remoto = _git(raiz, ["rev-parse", "origin/main"]).stdout.strip()
    if not cabeza or not remoto:
        raise RuntimeError("No pude leer la versión local o la de GitHub.")
    if cabeza == remoto:
        return False

    sucio = _git(raiz, ["status", "--porcelain"]).stdout.strip()
    if _es_ancestro(raiz, cabeza, remoto):
        if sucio:
            raise RuntimeError(
                "Hay cambios sin guardar en la carpeta del sitio. "
                "Guárdalos o descártalos antes de publicar."
            )
        avance = _git(raiz, ["merge", "--ff-only", "origin/main"])
        if avance.returncode != 0:
            detalle = (avance.stdout + avance.stderr).strip()
            raise RuntimeError(f"No pude poner el sitio al día con GitHub.\n{detalle}")
        return True

    if _es_ancestro(raiz, remoto, cabeza):
        return False

    raise RuntimeError(
        "La copia local del sitio no coincide con GitHub. "
        "Hay que actualizarla antes de publicar."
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
