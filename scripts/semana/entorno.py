from __future__ import annotations

import os
import sys
from pathlib import Path

SITIO = Path(
    "/Users/josue/Documents/iglesia-gethsemani.github.io"
)


def preparar_entorno() -> None:
    """Una app abierta desde el Finder no ve Homebrew. Git y Node sí están ahí."""
    extras = ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    actual = [parte for parte in os.environ.get("PATH", "").split(":") if parte]
    os.environ["PATH"] = ":".join(dict.fromkeys(extras + actual))


def raiz_del_sitio() -> Path:
    if (SITIO / "package.json").exists():
        return SITIO
    origen = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve()))
    for padre in [origen, *origen.parents]:
        if (padre / "package.json").exists() and (padre / "src").is_dir():
            return padre
    raise FileNotFoundError("No encuentro la carpeta del sitio de Gethsemaní.")
