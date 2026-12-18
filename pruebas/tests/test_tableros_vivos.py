"""PROYECTO: Diputado de Distrito
PRUEBA: los tableros (`CLAUDE.md`, `documentacion/ESTADO.md`) no mienten en lo que se puede comprobar sin red ni reloj.
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: auditoría M-A9GOB-10 (H-A9GOB-12 y H-A7-19). El «Mapa» de CLAUDE.md nombraba 7 de las 11 reglas de `.claude/rules/` y el ESTADO
  llevaba una semana con dos temas «Estado por recoger» que decían «sábado 12-12».
QUÉ COMPRUEBA:
  (a) el «Mapa» de CLAUDE.md nombra todos los ficheros de `.claude/rules/` (o los enlaza en bloque con `.claude/rules/*.md`) y CLAUDE.md
      respeta las 100 líneas que declara;
  (b) ningún tema «Estado por recoger» del ESTADO tiene más de 3 días y la fecha del ESTADO no queda a más de 7 días del último cambio.
      «Último cambio» = la fecha más reciente de `documentacion/registro/AAAA-MM-DD_*.md` (cada PR deja una): sin git (la imagen de CI no
      lo lleva) y sin leer el reloj; las funciones reciben la fecha de referencia, así que las pruebas sintéticas la inyectan.
      De un tema «por recoger» la fecha es la que él mismo declara («(sábado 12-12, 6:05)») y, si no declara ninguna, la del ESTADO.
(b) NO corre en las PR: depende de un tablero que edita el Coordinador y, si este se retrasa, dejaría `pruebas` en rojo en TODAS las PR
  (la misma deriva de «estado vivo» que M-A7-03 quiere sacar de la suite). La clase `EstadoVivo` solo se ejecuta con `DDD_TABLEROS_VIVOS=1`
  (comprobación semanal o a mano: `DDD_TABLEROS_VIVOS=1 python -m unittest tests.test_tableros_vivos`); sus funciones sí se prueban aquí con
  datos sintéticos. Excepción declarada (tarea M-A9GOB-10, caduca el 2026-12-25): los temas 3 y 14 y la fecha del ESTADO siguen como estaban
  el 18-12; el tablero lo edita el Coordinador, no esta PR. Pasada la caducidad la comprobación semanal vuelve a exigirlos, sin tocar este
  fichero. Lo que no se comprueba aquí (las PR de la cola del plan siguen abiertas) necesita la API de GitHub: va como propuesta de job semanal aparte.
"""
from __future__ import annotations

import os
import re
import unittest
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CLAUDE_MD = RAIZ / "CLAUDE.md"
REGLAS = RAIZ / ".claude" / "rules"
ESTADO = RAIZ / "documentacion" / "ESTADO.md"
REGISTRO = RAIZ / "documentacion" / "registro"

TOPE_LINEAS_CLAUDE_MD = 100  # lo declara el propio CLAUDE.md («Máximo 100 líneas»)
BLOQUE = "`.claude/rules/*.md`"  # enlace en bloque aceptado en lugar de nombrarlas una a una
MAX_DIAS_POR_RECOGER = 3
MAX_DIAS_ESTADO = 7
POR_RECOGER = "Estado por recoger"
CADUCIDAD_EXCEPCION = date(2026, 12, 25)  # M-A9GOB-10: plazo del Coordinador para los temas 3 y 14 y la fecha del ESTADO
TEMAS_EN_EXCEPCION = {"3", "14"}


def seccion(texto: str, titulo: str) -> str:
    """Cuerpo de la sección `## <titulo>` hasta la siguiente `## `."""
    m = re.search(rf"(?ms)^## {re.escape(titulo)}[ \t]*$(.*?)(?=^## |\Z)", texto)
    return m.group(1) if m else ""


def reglas_sin_nombrar(mapa: str, reglas) -> list[str]:
    """Reglas (nombre sin `.md`) que el Mapa no nombra entre comillas inversas; con el enlace en bloque no falta ninguna."""
    if BLOQUE in mapa:
        return []
    return sorted(r for r in reglas if f"`{r}`" not in mapa and f"`{r}.md`" not in mapa)


def fecha_del_estado(texto: str) -> date:
    m = re.search(r"(?m)^Fecha:\s*(\d{4})-(\d{2})-(\d{2})", texto)
    if not m:
        raise AssertionError("ESTADO.md no declara «Fecha: AAAA-MM-DD»")
    return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))


def temas_por_recoger(texto: str) -> list[tuple[str, str, date]]:
    """(n, tema, fecha) de las filas del Resumen cuya línea dice «Estado por recoger». La fecha es la que declara la fila
    («(sábado 12-12, 6:05)», día-mes del año del ESTADO) o, si no declara ninguna, la del ESTADO."""
    fecha = fecha_del_estado(texto)
    salida = []
    for linea in texto.splitlines():
        c = [x.strip() for x in linea.strip().strip("|").split("|")]
        if not linea.startswith("|") or len(c) < 4 or not c[0].isdigit() or POR_RECOGER not in c[3]:
            continue
        m = re.search(r"\((?:\w+ )?(\d{1,2})-(\d{1,2})\b", c[3])
        salida.append((c[0], c[1], date(fecha.year, int(m.group(2)), int(m.group(1))) if m else fecha))
    return salida


def por_recoger_vencidos(texto: str, referencia: date, max_dias: int = MAX_DIAS_POR_RECOGER) -> list[tuple[str, str, int]]:
    return [(n, tema, (referencia - f).days) for n, tema, f in temas_por_recoger(texto) if (referencia - f).days > max_dias]


def dias_de_retraso_del_estado(texto: str, referencia: date) -> int:
    return (referencia - fecha_del_estado(texto)).days


def fecha_de_referencia(carpeta: Path) -> date | None:
    """La fecha más reciente de `AAAA-MM-DD_*.md` en la carpeta del registro (None si no hay ninguna)."""
    fechas = []
    for f in carpeta.glob("*.md"):
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})_", f.name)
        if m:
            fechas.append(date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
    return max(fechas) if fechas else None


class MapaDeClaudeMd(unittest.TestCase):
    def test_el_mapa_nombra_todas_las_reglas(self):
        reglas = [f.stem for f in REGLAS.glob("*.md")]
        self.assertTrue(reglas, "no hay reglas en .claude/rules/")
        mapa = seccion(CLAUDE_MD.read_text(encoding="utf-8"), "Mapa")
        self.assertTrue(mapa, "CLAUDE.md no tiene la sección «## Mapa»")
        self.assertEqual(reglas_sin_nombrar(mapa, reglas), [], "nombra cada regla en el Mapa o enlaza `.claude/rules/*.md` en bloque")

    def test_claude_md_respeta_el_tope_de_lineas(self):
        n = len(CLAUDE_MD.read_text(encoding="utf-8").splitlines())
        self.assertLessEqual(n, TOPE_LINEAS_CLAUDE_MD, f"CLAUDE.md tiene {n} líneas")

    def test_el_control_detecta_una_regla_sin_nombrar_y_acepta_el_bloque(self):
        mapa = "- `.claude/rules/`: `gobernanza`, `registro.md`."
        self.assertEqual(reglas_sin_nombrar(mapa, ["gobernanza", "registro", "motor2"]), ["motor2"])
        self.assertEqual(reglas_sin_nombrar(mapa + " Resto: " + BLOQUE, ["gobernanza", "registro", "motor2"]), [])
        self.assertEqual(reglas_sin_nombrar("sin comillas: motor2", ["motor2"]), ["motor2"])  # nombrar sin código no cuenta

    def test_la_seccion_acaba_en_la_siguiente(self):
        texto = "## Mapa\n- `a`\n## Otra\n- `b`\n"
        self.assertEqual(seccion(texto, "Mapa").strip(), "- `a`")
        self.assertEqual(seccion(texto, "Inexistente"), "")


ESTADO_SINTETICO = """# Estado por temas

Fecha: 2026-12-11 (actualizado por el Coordinador)

| # | Tema | Semáforo | En una línea |
|---|---|---|---|
| 1 | Uno | 🟡 | Hecho a medias. |
| 3 | Validación | 🔴 | Estado por recoger: lo completa el Coordinador (sábado 12-12, 6:05). |
| 5 | Cinco | 🔴 | Estado por recoger: sin fecha propia. |
"""


class ControlesDelEstado(unittest.TestCase):
    def test_fecha_y_temas_por_recoger_sintéticos(self):
        self.assertEqual(fecha_del_estado(ESTADO_SINTETICO), date(2026, 12, 11))
        self.assertEqual(temas_por_recoger(ESTADO_SINTETICO),
                         [("3", "Validación", date(2026, 12, 12)), ("5", "Cinco", date(2026, 12, 11))])

    def test_con_mas_de_3_dias_falla_y_con_3_o_menos_pasa(self):
        # tema 3 declara el 12-12; tema 5 hereda la fecha del ESTADO (11-12)
        self.assertEqual(por_recoger_vencidos(ESTADO_SINTETICO, date(2026, 12, 15)), [("5", "Cinco", 4)])
        self.assertEqual(por_recoger_vencidos(ESTADO_SINTETICO, date(2026, 12, 14)), [])
        self.assertEqual(por_recoger_vencidos(ESTADO_SINTETICO, date(2026, 12, 18)), [("3", "Validación", 6), ("5", "Cinco", 7)])

    def test_el_estado_a_mas_de_7_dias_del_ultimo_cambio_falla(self):
        self.assertEqual(dias_de_retraso_del_estado(ESTADO_SINTETICO, date(2026, 12, 18)), 7)
        self.assertEqual(dias_de_retraso_del_estado(ESTADO_SINTETICO, date(2026, 12, 19)), 8)
        self.assertGreater(8, MAX_DIAS_ESTADO)

    def test_la_fecha_de_referencia_sale_de_los_nombres_del_registro(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(fecha_de_referencia(Path(d)))
            for nombre in ("2026-12-03_a.md", "2026-12-17_b.md", "README.md", "2026-11-30_c.md"):
                (Path(d) / nombre).write_text("x", encoding="utf-8")
            self.assertEqual(fecha_de_referencia(Path(d)), date(2026, 12, 17))

    def test_estado_sin_fecha_declarada_falla(self):
        with self.assertRaises(AssertionError):
            fecha_del_estado("# Estado\n\nsin fecha\n")


@unittest.skipUnless(os.environ.get("DDD_TABLEROS_VIVOS") == "1", "estado vivo: solo en la comprobación semanal (DDD_TABLEROS_VIVOS=1)")
class EstadoVivo(unittest.TestCase):
    def setUp(self):
        self.texto = ESTADO.read_text(encoding="utf-8")
        self.referencia = fecha_de_referencia(REGISTRO)
        self.assertIsNotNone(self.referencia, "documentacion/registro/ sin entradas AAAA-MM-DD_*.md")

    def test_ningun_tema_por_recoger_con_mas_de_3_dias(self):
        malos = [v for v in por_recoger_vencidos(self.texto, self.referencia)
                 if not (v[0] in TEMAS_EN_EXCEPCION and self.referencia <= CADUCIDAD_EXCEPCION)]
        self.assertEqual(malos, [], "completa el tema (n, tema, días) en documentacion/ESTADO.md: lo hace el Coordinador")

    def test_la_fecha_del_estado_esta_a_menos_de_7_dias_del_ultimo_cambio(self):
        dias = dias_de_retraso_del_estado(self.texto, self.referencia)
        if self.referencia <= CADUCIDAD_EXCEPCION:
            return  # plazo declarado en la cabecera (M-A9GOB-10)
        self.assertLessEqual(dias, MAX_DIAS_ESTADO, f"ESTADO.md lleva {dias} días sin actualizarse: lo hace el Coordinador")


if __name__ == "__main__":
    unittest.main()
