from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from .entorno import preparar_entorno, raiz_del_sitio
from .github import publicar_en_github
from .publicar import publicar, resumen

FONDO = "#f4f1eb"
TINTA = "#252b28"
ORO = "#8a6840"
SUAVE = "#6d675f"
CAMPO = "#ffffff"
LINEA = "#ddd6cc"


def abrir() -> None:
    preparar_entorno()
    raiz = raiz_del_sitio()
    ventana = tk.Tk()
    ventana.title("Publicar semana")
    ventana.configure(bg=FONDO)
    ventana.geometry("720x680")
    ventana.minsize(640, 640)
    ventana.resizable(True, True)

    estilo = ttk.Style(ventana)
    try:
        estilo.theme_use("aqua")
    except tk.TclError:
        pass
    estilo.configure("Publicar.TButton", font=("Helvetica Neue", 17, "bold"), padding=(18, 12))
    estilo.configure("Elegir.TButton", font=("Helvetica Neue", 13), padding=(12, 6))

    triptico = tk.StringVar(value="")
    cumpleanos = tk.StringVar(value="")
    imagen = tk.StringVar(value="")

    pie = tk.Frame(ventana, bg=FONDO, padx=32, pady=20)
    pie.pack(side="bottom", fill="x")

    cuerpo = tk.Frame(ventana, bg=FONDO, padx=32, pady=8)
    cuerpo.pack(side="top", fill="both", expand=True)

    tk.Label(cuerpo, text="Iglesia Gethsemaní", bg=FONDO, fg=ORO, font=("Helvetica Neue", 13, "bold")).pack(anchor="w")
    tk.Label(cuerpo, text="Publicar la semana", bg=FONDO, fg=TINTA, font=("Georgia", 34)).pack(anchor="w", pady=(2, 6))
    tk.Label(
        cuerpo,
        text="Sube el tríptico. Los cumpleaños y la imagen son opcionales: si no los eliges, se quedan como están.",
        bg=FONDO,
        fg=SUAVE,
        font=("Helvetica Neue", 14),
        wraplength=640,
        justify="left",
    ).pack(anchor="w", pady=(0, 18))

    def fila(titulo: str, ayuda: str, variable: tk.StringVar, tipos) -> None:
        bloque = tk.Frame(cuerpo, bg=CAMPO, highlightbackground=LINEA, highlightthickness=1, padx=16, pady=12)
        bloque.pack(fill="x", pady=(0, 10))
        textos = tk.Frame(bloque, bg=CAMPO)
        textos.pack(side="left", fill="x", expand=True)
        tk.Label(textos, text=titulo, bg=CAMPO, fg=TINTA, font=("Helvetica Neue", 15, "bold")).pack(anchor="w")
        tk.Label(textos, text=ayuda, bg=CAMPO, fg=SUAVE, font=("Helvetica Neue", 12)).pack(anchor="w")
        nombre = tk.Label(textos, text="Sin archivo", bg=CAMPO, fg=ORO, font=("Helvetica Neue", 12))
        nombre.pack(anchor="w", pady=(4, 0))

        def mostrar(*_args) -> None:
            ruta = variable.get()
            nombre.configure(text=Path(ruta).name if ruta else "Sin archivo")

        variable.trace_add("write", mostrar)

        def elegir() -> None:
            ruta = filedialog.askopenfilename(parent=ventana, title=titulo, filetypes=tipos)
            if ruta:
                variable.set(ruta)

        ttk.Button(bloque, text="Elegir…", style="Elegir.TButton", command=elegir).pack(side="right", padx=(16, 0))

    fila("Tríptico", "PDF del boletín. Es obligatorio.", triptico, [("PDF", "*.pdf")])
    fila("Cumpleaños del mes", "PDF o texto. Solo cuando cambia el mes.", cumpleanos, [("PDF o texto", "*.pdf *.txt")])
    fila("Imagen de la predicación", "Solo si hay una imagen nueva.", imagen, [("Imagen", "*.jpg *.jpeg *.png *.webp")])

    salida = tk.Text(
        cuerpo,
        height=6,
        bg=CAMPO,
        fg=TINTA,
        relief="flat",
        highlightbackground=LINEA,
        highlightthickness=1,
        font=("Helvetica Neue", 13),
        padx=12,
        pady=10,
        wrap="word",
    )
    salida.pack(fill="x", pady=(8, 0))
    salida.insert("1.0", "Cuando elijas el tríptico, pulsa el botón Publicar de abajo.")
    salida.configure(state="disabled")

    boton = ttk.Button(pie, text="Publicar", style="Publicar.TButton")
    boton.pack(fill="x")
    tk.Label(
        pie,
        text="Publica el sitio en GitHub y actualiza las letras de OBS, incluidas las 18:00 si vienen en el boletín.",
        bg=FONDO,
        fg=SUAVE,
        font=("Helvetica Neue", 12),
        wraplength=640,
        justify="left",
    ).pack(anchor="w", pady=(8, 0))

    def escribir(texto: str) -> None:
        salida.configure(state="normal")
        salida.delete("1.0", "end")
        salida.insert("1.0", texto)
        salida.configure(state="disabled")

    def ruta_opcional(valor: str, extensiones: tuple[str, ...]) -> Path | None:
        if valor.lower().endswith(extensiones):
            return Path(valor)
        return None

    def publicar_semana() -> None:
        if not triptico.get().lower().endswith(".pdf"):
            escribir("Falta el PDF del tríptico. Pulsa Elegir en la primera fila.")
            return
        boton.configure(state="disabled", text="Publicando…")
        escribir("Publicando el culto, subiendo la página y actualizando OBS…")

        def trabajo() -> None:
            try:
                resultado = publicar(
                    raiz,
                    Path(triptico.get()),
                    ruta_opcional(imagen.get(), (".jpg", ".jpeg", ".png", ".webp")),
                    ruta_opcional(cumpleanos.get(), (".pdf", ".txt")),
                    recargar_obs=True,
                )
                texto = resumen(resultado) + "\n\n" + publicar_en_github(raiz, resultado["boletin"])
            except Exception as error:
                texto = f"No se pudo publicar.\n\n{error}"
            ventana.after(0, lambda: terminar(texto))

        def terminar(texto: str) -> None:
            escribir(texto)
            boton.configure(state="normal", text="Publicar")

        threading.Thread(target=trabajo, daemon=True).start()

    boton.configure(command=publicar_semana)
    ventana.mainloop()
