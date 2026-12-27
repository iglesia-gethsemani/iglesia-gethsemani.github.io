import tempfile
import unittest
from datetime import date
from pathlib import Path

import pymupdf

from semana.parse_cumpleanos import leer_cumpleanos
from semana.parse_triptico import leer_boletin

def _triptico() -> Path | None:
    candidatos = [
        Path("/home/ubuntu/.cursor/projects/agent-repos-iglesia-gethsemani-github-io/uploads/2026-11-29_0c80.pdf"),
        Path.home() / "Desktop" / "2026-11-29.pdf",
    ]
    return next((ruta for ruta in candidatos if ruta.exists()), None)


TRIPTICO = _triptico()

TRIPTICO_DIC = Path(__file__).resolve().parents[1] / "public/docs/boletin/boletin-2026-12-06.pdf"


class TripticoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if TRIPTICO is None:
            raise unittest.SkipTest("No está el PDF del 29 de noviembre")
        cls.boletin = leer_boletin(str(TRIPTICO))

    def test_fecha_y_ordenes(self):
        self.assertEqual(self.boletin.fecha, date(2026, 11, 29))
        horas = [orden.time for orden in self.boletin.ordenes]
        self.assertEqual(horas, ["10:30", "12:00"])

    def test_culto_de_las_doce(self):
        culto = next(orden for orden in self.boletin.ordenes if orden.time == "12:00")
        self.assertEqual(culto.title, "Solemne culto de adoración")
        self.assertIn("Salmo 47:1", culto.theme or "")
        self.assertEqual(culto.sermon_title, "Una iglesia bajo el examen de Dios")
        self.assertEqual(culto.sermon_passage, "Malaquías 3:1-5")
        self.assertEqual(culto.preacher, "Pbro. Antonio Rodríguez Álvarez")
        self.assertEqual(culto.director, "A.G. Israel Galicia Reyes")
        titulos = [elemento.title for elemento in culto.elements]
        self.assertIn("Himno No. 704 “Te exaltaré mi Dios, mi Rey”", titulos)
        self.assertIn("Preludio", titulos)
        self.assertTrue(any(elemento.title.startswith("Doxología No. 432") for elemento in culto.elements))

    def test_escuela(self):
        escuela = next(orden for orden in self.boletin.ordenes if orden.time == "10:30")
        self.assertIn("Antioquía", escuela.title)
        self.assertEqual(escuela.sermon_passage, "Hebreos 3:7-10")
        self.assertIn("Ciudadanos que necesitan ayuda", escuela.sermon_title or "")
        self.assertEqual(escuela.preacher, "Hna. Gladis Hernández Solís")
        self.assertEqual(escuela.director, "A.G. Rubén Marcelo Gregorio")
        self.assertEqual(escuela.theme, "Guerra de palabras")

    def test_avisos_sin_esta_semana_ni_peticiones(self):
        titulos = [aviso.title for aviso in self.boletin.avisos]
        self.assertIn("Reunión Congregacional 2026", titulos)
        self.assertIn("Sin culto vespertino", titulos)
        self.assertIn("Santa Cena y venta de pozole", titulos)
        self.assertIn("Tarde navideña", titulos)
        self.assertIn("Participación del Departamento Infantil", titulos)
        self.assertTrue(all(aviso.when != "Esta semana" for aviso in self.boletin.avisos))
        self.assertTrue(all("peticion" not in aviso.title.casefold() for aviso in self.boletin.avisos))
        reunion = next(aviso for aviso in self.boletin.avisos if "Congregacional" in aviso.title)
        self.assertEqual(reunion.when, "29 de noviembre")
        self.assertIn("terminar", reunion.detail or "")

    def test_flores_y_cumpleanos_de_la_semana(self):
        self.assertIsNotNone(self.boletin.flores)
        self.assertEqual(self.boletin.flores.family, "Paloma Flores y Karla Santiago")
        self.assertIn("Sak Hidai", self.boletin.flores.note or "")
        self.assertEqual(self.boletin.flores.reference, "1 Samuel 1:27")
        nombres = [nombre for _, nombre in self.boletin.cumpleanos_semana]
        self.assertIn("Juana González Chávez", nombres)
        self.assertIn("Luis Pérez Rojas", nombres)


class PublicacionTest(unittest.TestCase):
    def test_escribe_sitio_y_obs_sin_tocar_cumpleanos_ni_imagen(self):
        if TRIPTICO is None:
            self.skipTest("No está el PDF del 29 de noviembre")
        from semana.publicar import publicar

        with tempfile.TemporaryDirectory() as carpeta:
            raiz = Path(carpeta)
            avisos = raiz / "src/content/announcements"
            avisos.mkdir(parents=True)
            (avisos / "2026-11-01.md").write_text(
                "---\ndate: 2026-11-01T12:00:00-06:00\npublished: true\nitems: []\nbirthdays:\n"
                "  month: noviembre\n  people:\n    - day: 3\n      name: Itzel Guadalupe Aguilera Infante\n"
                "  verse: Versículo de prueba.\n  reference: Romanos 15:13\n---\n",
                encoding="utf-8",
            )
            holy = raiz / "repo-holyrics"
            resultado = publicar(raiz, TRIPTICO, holyrics=holy, salida=raiz / "salida")
            aviso = (raiz / "src/content/announcements/2026-11-29.md").read_text(encoding="utf-8")
            culto = (raiz / "src/content/service-orders/2026-11-29-culto-12.md").read_text(encoding="utf-8")
            self.assertIn("month: noviembre", aviso)
            self.assertIn("Itzel Guadalupe Aguilera Infante", aviso)
            self.assertNotIn("prayerRequests", aviso)
            self.assertNotIn("Esta semana", aviso)
            self.assertNotIn("sermonImage", culto)
            self.assertIn("Una iglesia bajo el examen de Dios", culto)
            self.assertIn("A.G. Israel Galicia Reyes", culto)
            self.assertIn("Culto de Acción de Gracias", aviso)
            banner = raiz / "salida/2026-11-29/banners/10-30.png"
            self.assertTrue(banner.exists())
            with __import__("PIL").Image.open(banner) as imagen:
                self.assertEqual(imagen.size, (1920, 1080))
            self.assertIn("---", (raiz / "salida/2026-11-29/orden-12-00.txt").read_text(encoding="utf-8"))
            self.assertTrue((holy / "semanas/2026-11-29/orden-12-00.txt").exists())
            self.assertEqual(resultado["cumpleanos"], "sin cambios")
            import json
            letras = json.loads((raiz / "scripts/lyrics/banner.json").read_text(encoding="utf-8"))
            self.assertEqual(letras["slug"], "2026-11-29-culto-12")
            self.assertEqual(letras["preacher"], "Pbro. Antonio Rodríguez Álvarez")
            self.assertEqual(letras["sermonTitle"], "Una iglesia bajo el examen de Dios")
            self.assertEqual(list(letras["services"]), ["2026-11-29-culto-12"])

    def test_cumpleanos_e_imagen_si_se_proporcionan(self):
        if TRIPTICO is None:
            self.skipTest("No está el PDF del 29 de noviembre")
        from semana.publicar import publicar

        with tempfile.TemporaryDirectory() as carpeta:
            raiz = Path(carpeta)
            (raiz / "src/content/announcements").mkdir(parents=True)
            (raiz / "src/content/announcements/2026-11-01.md").write_text(
                "---\nbirthdays:\n  month: noviembre\n  people:\n    - day: 3\n      name: Itzel Guadalupe Aguilera Infante\n"
                "  verse: Versículo de prueba.\n  reference: Romanos 15:13\n---\n",
                encoding="utf-8",
            )
            correo = raiz / "correo.pdf"
            documento = pymupdf.open()
            pagina = documento.new_page()
            pagina.insert_text((72, 72), "Cumpleaños de diciembre\n12: Belem Sarai Rodea Miranda\n")
            documento.save(correo)
            documento.close()
            imagen = raiz / "predicacion.png"
            __import__("PIL").Image.new("RGB", (800, 450), (30, 40, 36)).save(imagen)
            publicar(raiz, TRIPTICO, imagen=imagen, cumpleanos_pdf=correo, salida=raiz / "salida")
            aviso = (raiz / "src/content/announcements/2026-11-29.md").read_text(encoding="utf-8")
            culto = (raiz / "src/content/service-orders/2026-11-29-culto-12.md").read_text(encoding="utf-8")
            self.assertIn("month: diciembre", aviso)
            self.assertIn("Belem Sarai Rodea Miranda", aviso)
            self.assertNotIn("Itzel Guadalupe", aviso)
            self.assertIn("Versículo de prueba.", aviso)
            self.assertIn("sermonImage:", culto)
            with __import__("PIL").Image.open(raiz / "salida/2026-11-29/banners/12-00.png") as banner:
                self.assertEqual(banner.size, (1920, 1080))


class LetrasVespertinoTest(unittest.TestCase):
    def test_incluye_el_culto_de_las_18_si_esta(self):
        import json
        from datetime import date

        from semana.modelos import Boletin, Orden
        from semana.publicar import actualizar_letras

        boletin = Boletin(
            fecha=date(2026, 12, 6),
            ordenes=[
                Orden(time="10:30", title='Escuela Dominical Superior “Antioquía”', preacher="Hna. Gladis Hernández Solís"),
                Orden(
                    time="12:00",
                    title="Solemne culto de adoración",
                    sermon_title="Tema del mediodía",
                    preacher="Pbro. Antonio Rodríguez Álvarez",
                    director="A.G. Israel Galicia Reyes",
                ),
                Orden(
                    time="18:00",
                    title="Culto vespertino de adoración y estudio bíblico",
                    sermon_title="Tema de la tarde",
                    sermon_passage="Salmo 1",
                    preacher="A.G. Rubén Marcelo Gregorio",
                    director="Diáconos",
                ),
            ],
            avisos=[],
        )
        with tempfile.TemporaryDirectory() as carpeta:
            letras = actualizar_letras(Path(carpeta), boletin)
            banner = json.loads((Path(carpeta) / "scripts/lyrics/banner.json").read_text(encoding="utf-8"))
        self.assertEqual(letras["slug"], "2026-12-06-culto-12")
        self.assertEqual(
            letras["slugs"],
            ["2026-12-06-culto-12", "2026-12-06-culto-vespertino"],
        )
        self.assertEqual(banner["services"]["2026-12-06-culto-vespertino"]["sermonTitle"], "Tema de la tarde")
        self.assertNotIn("escuela", json.dumps(banner["services"]))


class TripticoDiciembreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not TRIPTICO_DIC.exists():
            raise unittest.SkipTest("No está el PDF del 6 de diciembre")
        cls.boletin = leer_boletin(str(TRIPTICO_DIC))

    def test_referencias_y_consagracion(self):
        culto = next(orden for orden in self.boletin.ordenes if orden.time == "12:00")
        self.assertEqual(culto.sermon_passage, "Malaquías 3:6-12")
        lectura = next(e for e in culto.elements if e.title == "Lectura bíblica")
        self.assertEqual(lectura.detail, "Malaquías 3:6-12")
        consagracion = next(e for e in culto.elements if "consagración" in e.title.casefold())
        self.assertEqual(consagracion.title, "Texto para consagración")
        self.assertEqual(consagracion.detail, "2 Corintios 9:7")
        confesion = next(e for e in culto.elements if "confesion" in sin_acentos(e.title).casefold())
        self.assertEqual(confesion.detail, "Isaías 53:4-6")
        titulos = [e.title for e in culto.elements]
        self.assertIn("Santa Cena", titulos)
        self.assertIn("Ofrenda de misericordia", titulos)
        mensaje = next(e for e in culto.elements if e.title.startswith("Mensaje"))
        self.assertEqual(mensaje.detail, "Pbro. Antonio Rodríguez Álvarez")

    def test_escuela_separa_puntos_y_bendicion(self):
        escuela = next(orden for orden in self.boletin.ordenes if orden.time == "10:30")
        lectura = next(e for e in escuela.elements if e.title == "Lectura devocional")
        self.assertEqual(lectura.detail, "Ezequiel 33:7-9")
        self.assertTrue(any(e.title.startswith("Tiempo de alabanzas") for e in escuela.elements))
        bendicion = next(e for e in escuela.elements if e.title == "Bendición")
        self.assertEqual(bendicion.detail, "2 Pedro 3:18")
        self.assertNotIn("creced", bendicion.detail or "")
        self.assertEqual(escuela.director, "Ruben Marcelo Gregorio")
        self.assertEqual(escuela.sermon_title, 'Clase 16 “Confrontación Bíblica”')

    def test_vespertino_y_flores(self):
        tarde = next(orden for orden in self.boletin.ordenes if orden.time == "18:00")
        self.assertEqual(tarde.title, "Culto vespertino de adoración y estudio bíblico")
        self.assertFalse(any(e.title.upper() == "ESTUDIO BÍBLICO" for e in tarde.elements))
        saludos = next(e for e in tarde.elements if e.title.startswith("Saludos"))
        self.assertIsNone(saludos.detail)
        self.assertTrue(any(e.title == "Momentos de oración" for e in tarde.elements))
        self.assertTrue(any(e.title.startswith("Tiempo de alabanzas") for e in tarde.elements))
        mensaje = next(e for e in tarde.elements if e.title.startswith("Mensaje"))
        self.assertEqual(mensaje.detail, "Pbro. Antonio Rodríguez Álvarez")
        doxologia = next(e for e in tarde.elements if e.title.startswith("Doxología"))
        self.assertIsNone(doxologia.detail)
        self.assertEqual(tarde.director, "A.G. Efrén Haro Hernández")
        self.assertTrue(all("cumplea" not in (e.detail or "").casefold() and "cumplea" not in e.title.casefold() for e in tarde.elements))
        self.assertIsNotNone(self.boletin.flores)
        self.assertEqual(self.boletin.flores.family, "Edith, Israel y Emilio Galicia")
        self.assertIn("gracia", (self.boletin.flores.note or "").casefold())
        self.assertIn("Jehová", self.boletin.flores.verse or "")
        self.assertEqual(self.boletin.flores.reference, "Josué 24:15c")


def sin_acentos(texto: str) -> str:
    import unicodedata

    normal = unicodedata.normalize("NFD", texto)
    return "".join(c for c in normal if unicodedata.category(c) != "Mn")


class ReflexionTest(unittest.TestCase):
    def test_lee_la_reflexion_del_boletin(self):
        from semana.parse_reflexion import leer_reflexion

        ruta = Path(__file__).resolve().parents[1] / "public/docs/boletin/boletin-2026-12-20.pdf"
        if not ruta.exists():
            self.skipTest("No está el PDF del 20 de diciembre")
        reflexion = leer_reflexion(str(ruta))
        self.assertIsNotNone(reflexion)
        self.assertEqual(reflexion.title, "No temas: ha nacido el Salvador")
        self.assertIn("Lucas 2:11", reflexion.passage or "")
        self.assertGreaterEqual(len(reflexion.paragraphs), 4)
        self.assertIn("pastores", reflexion.paragraphs[0])
        self.assertIn("temor", reflexion.practice or "")
        self.assertIn("Amén", reflexion.prayer or "")

    def test_publica_la_reflexion_en_el_sitio(self):
        from datetime import date

        from semana.modelos import Boletin, Orden, Reflexion
        from semana.render_sitio import _escribir_reflexion

        boletin = Boletin(
            fecha=date(2026, 12, 20),
            ordenes=[Orden(time="12:00", title="Solemne culto de adoración")],
            avisos=[],
            reflexion=Reflexion(
                title="No temas: ha nacido el Salvador",
                passage="“Hoy les ha nacido” — Lucas 2:11",
                paragraphs=["El anuncio llega a pastores en medio de la noche."],
                practice="¿Qué temor necesitas presentar al Salvador?",
                prayer="Salvador, afirma mi corazón. Amén.",
            ),
        )
        with tempfile.TemporaryDirectory() as carpeta:
            raiz = Path(carpeta)
            _escribir_reflexion(raiz, boletin)
            texto = (raiz / "src/content/reflections/no-temas-ha-nacido-el-salvador.md").read_text(encoding="utf-8")
        self.assertIn("title: 'No temas: ha nacido el Salvador'", texto)
        self.assertIn("date: 2026-12-20T12:00:00-06:00", texto)
        self.assertIn("**Para pensar y practicar:**", texto)
        self.assertIn("**Oración:**", texto)


class FechaDelBoletinTest(unittest.TestCase):
    def test_toma_la_fecha_de_la_portada_y_no_la_de_un_aviso(self):
        ruta = Path.home() / "Desktop" / "2026-12-27.pdf"
        if not ruta.exists():
            self.skipTest("No está el PDF del 27 de diciembre")
        boletin = leer_boletin(str(ruta))
        self.assertEqual(boletin.fecha, date(2026, 12, 27))
        cuando = [aviso.when for aviso in boletin.avisos]
        self.assertIn("31 de diciembre", cuando)
        self.assertIn("1 de enero", cuando)
        self.assertIn("3 de enero", cuando)
        self.assertIsNotNone(boletin.reflexion)
        self.assertIn("Gálatas 4:4-7", boletin.reflexion.passage or "")
        self.assertGreaterEqual(len(boletin.reflexion.paragraphs), 4)
        self.assertIn("Amén", boletin.reflexion.prayer or "")


class ActualizarParaPublicarTest(unittest.TestCase):
    def _repo(self, carpeta: str) -> tuple[Path, Path]:
        base = Path(carpeta)
        raiz = base / "sitio"
        remoto = base / "remoto.git"
        raiz.mkdir()
        subprocess = __import__("subprocess")
        entorno = {
            **__import__("os").environ,
            "GIT_AUTHOR_NAME": "Prueba",
            "GIT_AUTHOR_EMAIL": "prueba@example.com",
            "GIT_COMMITTER_NAME": "Prueba",
            "GIT_COMMITTER_EMAIL": "prueba@example.com",
        }
        subprocess.run(["git", "init", "-b", "main"], cwd=raiz, check=True, capture_output=True)
        (raiz / "lector.txt").write_text("viejo\n", encoding="utf-8")
        subprocess.run(["git", "add", "lector.txt"], cwd=raiz, check=True)
        subprocess.run(["git", "commit", "-m", "inicio"], cwd=raiz, check=True, capture_output=True, env=entorno)
        subprocess.run(["git", "clone", "--bare", str(raiz), str(remoto)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remoto)], cwd=raiz, check=True)
        subprocess.run(["git", "fetch", "origin", "main"], cwd=raiz, check=True, capture_output=True)
        return raiz, remoto

    def _publicar_lector_nuevo(self, remoto: Path, carpeta: str) -> None:
        subprocess = __import__("subprocess")
        clon = Path(carpeta) / "otro"
        entorno = {
            **__import__("os").environ,
            "GIT_AUTHOR_NAME": "Prueba",
            "GIT_AUTHOR_EMAIL": "prueba@example.com",
            "GIT_COMMITTER_NAME": "Prueba",
            "GIT_COMMITTER_EMAIL": "prueba@example.com",
        }
        subprocess.run(["git", "clone", str(remoto), str(clon)], check=True, capture_output=True)
        (clon / "lector.txt").write_text("nuevo\n", encoding="utf-8")
        subprocess.run(["git", "add", "lector.txt"], cwd=clon, check=True)
        subprocess.run(["git", "commit", "-m", "lector nuevo"], cwd=clon, check=True, capture_output=True, env=entorno)
        subprocess.run(["git", "push", "origin", "main"], cwd=clon, check=True, capture_output=True)

    def test_adelanta_main_si_github_tiene_el_lector_nuevo(self):
        from semana.github import actualizar_para_publicar

        with tempfile.TemporaryDirectory() as carpeta:
            raiz, remoto = self._repo(carpeta)
            self._publicar_lector_nuevo(remoto, carpeta)
            self.assertTrue(actualizar_para_publicar(raiz))
            self.assertEqual((raiz / "lector.txt").read_text(encoding="utf-8"), "nuevo\n")

    def test_no_pisa_cambios_locales_si_hay_que_actualizar(self):
        from semana.github import actualizar_para_publicar

        with tempfile.TemporaryDirectory() as carpeta:
            raiz, remoto = self._repo(carpeta)
            self._publicar_lector_nuevo(remoto, carpeta)
            (raiz / "lector.txt").write_text("cambio local\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                actualizar_para_publicar(raiz)
            self.assertEqual((raiz / "lector.txt").read_text(encoding="utf-8"), "cambio local\n")


class CumpleanosTest(unittest.TestCase):
    def test_pdf_del_correo(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "correo.pdf"
            documento = pymupdf.open()
            pagina = documento.new_page()
            pagina.insert_text((72, 72), "Cumpleaños de diciembre\n3: Ana López Pérez\n24 - Juan Carlos Méndez\n")
            documento.save(ruta)
            documento.close()
            lista = leer_cumpleanos(str(ruta))
        self.assertEqual(lista.month, "diciembre")
        self.assertEqual(lista.people[0], (3, "Ana López Pérez"))
        self.assertEqual(lista.people[1][0], 24)

    def test_txt_del_mes(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "diciembre.txt"
            ruta.write_text(
                "Cumpleaños de diciembre\n3: Ana López Pérez\n12 Ana María Soto Díaz\n",
                encoding="utf-8",
            )
            lista = leer_cumpleanos(str(ruta))
        self.assertEqual(lista.month, "diciembre")
        self.assertEqual(lista.people[0], (3, "Ana López Pérez"))
        self.assertEqual(lista.people[1], (12, "Ana María Soto Díaz"))


if __name__ == "__main__":
    unittest.main()
