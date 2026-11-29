#!/usr/bin/env python3
"""Arranque de la app Publicar semana."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from semana.ventana import abrir

if __name__ == "__main__":
    abrir()
