#!/usr/bin/env python3
"""Publica el tríptico en la página y en las letras de OBS.

Sin argumentos abre una página local. El botón hace commit, push a main
y recarga el servidor de letras.

    python3 scripts/publicar-semana.py
    python3 scripts/publicar-semana.py --triptico boletin.pdf --imagen predicacion.jpg
    python3 scripts/publicar-semana.py --triptico boletin.pdf --cumpleanos correo.pdf --holyrics ~/holyrics
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import webbrowser
from email import message_from_bytes
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

from semana.publicar import publicar, resumen  # noqa: E402

CONFIG = RAIZ / "scripts" / "semana" / "config.local.json"
PUERTO = 8765


def main() -> None:
    argumentos = _argumentos()
    if argumentos.triptico:
        resultado = publicar(
            RAIZ,
            Path(argumentos.triptico),
            Path(argumentos.imagen) if argumentos.imagen else None,
            Path(argumentos.cumpleanos) if argumentos.cumpleanos else None,
            Path(argumentos.holyrics) if argumentos.holyrics else None,
            recargar_obs=True,
        )
        print(resumen(resultado))
        if not argumentos.sin_publicar:
            print(_publicar_en_github(resultado))
        return
    _servir()


def _argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Publica el boletín semanal en el sitio y en Holyrics/OBS.")
    parser.add_argument("--triptico", help="PDF del tríptico. Si se omite, abre la página para hacerlo con un clic.")
    parser.add_argument("--cumpleanos", help="PDF del correo con los cumpleaños del mes. Si se omite, no se tocan.")
    parser.add_argument("--imagen", help="Imagen de la predicación. Si se omite, el culto queda sin imagen.")
    parser.add_argument("--holyrics", help="Carpeta extra donde copiar banners. OBS se actualiza solo.")
    parser.add_argument("--sin-publicar", action="store_true", help="No hace commit ni push. Solo deja los archivos.")
    return parser.parse_args()


def _servir() -> None:
    servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Solicitud)
    url = f"http://127.0.0.1:{PUERTO}/"
    print(f"Listo. Abre {url} y pulsa Publicar.")
    webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")


class Solicitud(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/":
            self.send_error(404)
            return
        cuerpo = _pagina().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_POST(self) -> None:
        if self.path != "/publicar":
            self.send_error(404)
            return
        largo = int(self.headers.get("Content-Length", "0"))
        cuerpo = self.rfile.read(largo)
        campos = _formulario(cuerpo, self.headers.get("Content-Type", ""))
        try:
            resultado, texto = _ejecutar(campos)
            texto += "\n" + _publicar_en_github(resultado)
            estado = 200
        except Exception as error:
            texto = str(error)
            estado = 400
        respuesta = texto.encode()
        self.send_response(estado)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(respuesta)))
        self.end_headers()
        self.wfile.write(respuesta)

    def log_message(self, formato: str, *args) -> None:
        return


def _ejecutar(campos: dict) -> tuple[dict, str]:
    triptico = campos.get("triptico")
    if not triptico:
        raise ValueError("Falta el PDF del tríptico.")
    temporal = RAIZ / "tmp" / "semana"
    temporal.mkdir(parents=True, exist_ok=True)
    ruta_triptico = temporal / "triptico.pdf"
    ruta_triptico.write_bytes(triptico)
    imagen = None
    if campos.get("imagen"):
        imagen = temporal / "predicacion"
        imagen.write_bytes(campos["imagen"])
    cumpleanos = None
    if campos.get("cumpleanos"):
        cumpleanos = temporal / "cumpleanos.pdf"
        cumpleanos.write_bytes(campos["cumpleanos"])
    holyrics = campos.get("holyrics_texto") or None
    if holyrics:
        CONFIG.write_text(json.dumps({"holyrics": holyrics}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    resultado = publicar(
        RAIZ,
        ruta_triptico,
        imagen,
        cumpleanos,
        Path(holyrics) if holyrics else None,
        recargar_obs=True,
    )
    return resultado, resumen(resultado)


def _formulario(cuerpo: bytes, content_type: str) -> dict:
    mensaje = message_from_bytes(f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode() + cuerpo, policy=default)
    campos: dict = {}
    for parte in mensaje.iter_parts():
        nombre = parte.get_param("name", header="content-disposition")
        if not nombre:
            continue
        datos = parte.get_payload(decode=True) or b""
        archivo = parte.get_filename()
        if archivo:
            if datos:
                campos[nombre] = datos
        else:
            campos[nombre + "_texto" if nombre == "holyrics" else nombre] = datos.decode().strip()
    return campos


def _publicar_en_github(resultado: dict) -> str:
    boletin = resultado["boletin"]
    rutas = [
        "src/content/announcements",
        "src/content/service-orders",
        "src/data/bulletin.json",
        "public/docs/boletin",
        "public/images/bulletin",
        "public/images/og/orden-del-culto.jpg",
        "public/images/sermons",
        "public/images/optimized",
        "scripts/lyrics/banner.json",
        "scripts/lyrics/last-service.json",
    ]
    subprocess.run(["git", "add", "--", *rutas], cwd=RAIZ, check=True)
    cambios = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=RAIZ)
    if cambios.returncode == 0:
        return "No había cambios nuevos para publicar."
    mensaje = f"Publica el culto del {boletin.fecha.day} de {_mes(boletin.fecha.month)}."
    hecho = subprocess.run(["git", "commit", "-m", mensaje], cwd=RAIZ, capture_output=True, text=True)
    if hecho.returncode != 0:
        return (hecho.stdout + hecho.stderr).strip()
    subida = subprocess.run(["git", "push", "origin", "HEAD:main"], cwd=RAIZ, capture_output=True, text=True)
    if subida.returncode != 0:
        return (hecho.stdout + "\n" + subida.stdout + subida.stderr).strip()
    return (hecho.stdout + "\n" + subida.stdout + subida.stderr).strip() + "\nLa página quedó en main y GitHub Pages la publicará."


def _mes(numero: int) -> str:
    return (
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    )[numero - 1]


def _pagina() -> str:
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Publicar semana</title>
  <style>
    body {{ margin: 0; background: #252b28; color: #f5f0e8; font: 18px/1.5 Georgia, serif; }}
    main {{ max-width: 680px; margin: 0 auto; padding: 56px 24px 80px; }}
    h1 {{ font-weight: 500; font-size: 46px; line-height: 1.05; margin: 0 0 12px; }}
    p.lead {{ color: #b28a55; margin-top: 0; }}
    label {{ display: block; margin: 22px 0 6px; font: 700 13px/1.4 Inter, sans-serif; letter-spacing: .08em; text-transform: uppercase; color: #b28a55; }}
    input[type=file], input[type=text] {{ width: 100%; box-sizing: border-box; background: #1b201e; color: #f5f0e8; border: 1px solid #3c443f; padding: 12px; font: 16px/1.4 sans-serif; }}
    .check {{ display: flex; gap: 10px; align-items: center; margin-top: 22px; text-transform: none; letter-spacing: 0; font: 16px/1.4 Georgia, serif; color: #f5f0e8; }}
    button {{ margin-top: 28px; background: #943d2e; color: white; border: 0; padding: 14px 22px; font: 700 16px/1 sans-serif; cursor: pointer; }}
    button:disabled {{ opacity: .6; }}
    pre {{ white-space: pre-wrap; background: #1b201e; padding: 18px; border-left: 4px solid #b28a55; }}
  </style>
</head>
<body>
  <main>
    <p class="lead">Iglesia Gethsemaní</p>
    <h1>Publicar la semana</h1>
    <p>Publicar escribe el culto en la página, lo sube a <strong>main</strong> para que GitHub Pages lo publique, y recarga las letras y los rótulos de OBS.</p>
    <form id="forma">
      <label for="triptico">PDF del tríptico</label>
      <input id="triptico" name="triptico" type="file" accept="application/pdf" required />
      <label for="cumpleanos">PDF del correo de cumpleaños del mes</label>
      <input id="cumpleanos" name="cumpleanos" type="file" accept="application/pdf" />
      <label for="imagen">Imagen de la predicación</label>
      <input id="imagen" name="imagen" type="file" accept="image/jpeg,image/png,image/webp" />
      <button type="submit">Publicar en la página y en OBS</button>
    </form>
    <pre id="salida">Aquí verás el resultado.</pre>
  </main>
  <script>
    const forma = document.querySelector('#forma');
    const salida = document.querySelector('#salida');
    const boton = forma.querySelector('button');
    forma.addEventListener('submit', async (evento) => {{
      evento.preventDefault();
      boton.disabled = true;
      salida.textContent = 'Publicando…';
      try {{
        const respuesta = await fetch('/publicar', {{ method: 'POST', body: new FormData(forma) }});
        salida.textContent = await respuesta.text();
      }} catch (error) {{
        salida.textContent = String(error);
      }} finally {{
        boton.disabled = false;
      }}
    }});
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
