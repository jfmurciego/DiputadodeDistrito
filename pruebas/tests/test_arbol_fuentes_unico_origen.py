"""M-A1-09: las fuentes nacionales del INE tienen un único origen en el árbol y sus huellas también.

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0 · FECHA: 2026-12-18 · ESTADO: candidato
CAMBIOS: 1.0.0 (auditoría 18-12-2026, M-A1-09): fichero nuevo; la comparación con `fuentes_r2.json` va en el módulo de estado vivo.
ANTERIOR: ninguna (fichero nuevo)
QUÉ PRUEBA: (1) las partes del seccionado y del padrón 2025 (`*.zip.partNN`), su `MANIFEST_PARTES.sha256` y `reconstruir_fuentes.sh` viven solo en
  `motor/inputs/partes/` (había una copia idéntica de 130 MiB en `motor/territorios/aut02/inputs/partes/`); (2) `motor/inputs/MANIFEST.sha256` es el
  origen de la huella de cada ZIP completo y de las fuentes electorales versionadas (incluido `cyl_2026_secciones_partidos.csv`), y lo que lo repite
  concuerda: el paso de P40, el manifiesto congelado de Aragón y el contrato de Castilla y León (`motor/orchestracion/fuentes_r2.json` es estado vivo
  de los robots y se contrasta en `test_arbol_fuentes_unico_origen_vivo`); (3)
  `reconstruir_fuentes.sh` no copia ninguna huella: lee la del manifiesto y falla si falta o no casa (ejecutado en un árbol sintético con partes
  diminutas); `MANIFEST_PARTES.sha256` y los `cat` del guion y de P40 nombran las mismas partes y su unión da la huella del ZIP; (4) cada regla de
  `.gitattributes` cubre algún fichero versionado y todo puntero LFS tiene su regla (equivale a `git lfs ls-files` sin salida).
  El traductor de patrones de `.gitattributes` se contrasta con `git check-attr` (git es el oráculo, no el propio traductor).
  Valores esperados: literales del INE (los de los manifiestos, repetidos aquí a mano) o de ficheros que esta prueba no genera (contrato de CyL).
  No cambia ningún criterio del motor; solo lee. Sin red.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTES = ROOT / "motor/inputs/partes"
MANIFIESTO = ROOT / "motor/inputs/MANIFEST.sha256"
P40 = ROOT / ".github/workflows/p40-publicacion.yml"
CONTRATO_CYL = ROOT / "motor/territorios/aut07/config/elecciones/castilla_y_leon_cortes_2026.json"
# Literales del INE (descargas del 14-11-2026 y del 16-02-2026); los fijan MANIFEST.sha256, reconstruir_fuentes.sh de antes y P40.
SHA_SECCIONADO = "55c9da7e34d3bb3cb725400c35b58e72f4db2ea8321ef91237a89e708d2dbcc4"
SHA_PADRON = "91d3ff9a90bac1c06e26df97179daa325b65fa77c9209879d6a40333b17057f3"
ZIP_PARTES = {"seccionado_2025.zip": 3, "65034.csv.zip": 4}
SIN_PARTES = not (PARTES / "MANIFEST_PARTES.sha256").is_file()
SIN_INDICE = not (ROOT / ".git").exists() or shutil.which("git") is None
HEX64 = re.compile(r"[0-9a-f]{64}")
ES_PARTE = re.compile(r".*\.zip\.part\d\d$")
ORIGEN = "motor/inputs/partes/"


def leer_manifiesto(ruta: Path) -> dict[str, str]:
    """`ruta` → sha256 de un MANIFEST.sha256 («<sha256>  <ruta>»)."""
    filas = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        trozos = linea.split(None, 1)
        if len(trozos) == 2 and HEX64.fullmatch(trozos[0]):
            filas[trozos[1].strip().lstrip("*")] = trozos[0]
    return filas


def ficheros_de_las_partes_fuera_de_su_origen(raiz: Path) -> list[str]:
    """Partes `*.zip.partNN`, `MANIFEST_PARTES.sha256` o `reconstruir_fuentes.sh` fuera de `motor/inputs/partes/` (rutas relativas)."""
    fuera = []
    for base, dirs, nombres in os.walk(raiz):
        dirs[:] = [d for d in dirs if d != ".git"]
        for nombre in nombres:
            if ES_PARTE.match(nombre) or nombre in ("MANIFEST_PARTES.sha256", "reconstruir_fuentes.sh"):
                rel = Path(base, nombre).relative_to(raiz).as_posix()
                if not rel.startswith(ORIGEN):
                    fuera.append(rel)
    return sorted(fuera)


class PartesSoloEnSuOrigen(unittest.TestCase):
    def test_el_arbol_no_repite_las_partes(self):
        self.assertEqual([], ficheros_de_las_partes_fuera_de_su_origen(ROOT))
        self.assertFalse((ROOT / "motor/territorios/aut02/inputs/partes").exists(), "la copia de 130 MiB no vuelve")

    def test_control_la_copia_de_un_territorio_se_detecta(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            for rel in ("motor/inputs/partes/x.zip.part00", "motor/inputs/partes/MANIFEST_PARTES.sha256", "motor/inputs/partes/reconstruir_fuentes.sh"):
                (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
                (raiz / rel).write_bytes(b"x")
            self.assertEqual([], ficheros_de_las_partes_fuera_de_su_origen(raiz), "control negativo: el origen no se marca")
            for rel in ("motor/territorios/aut02/inputs/partes/x.zip.part00", "motor/territorios/aut02/inputs/partes/MANIFEST_PARTES.sha256",
                        "datos/otra/reconstruir_fuentes.sh"):
                (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
                (raiz / rel).write_bytes(b"x")
            self.assertEqual(3, len(ficheros_de_las_partes_fuera_de_su_origen(raiz)), "control positivo: tres copias fuera del origen")


class HuellasEnElManifiesto(unittest.TestCase):
    """Lo que se puede comprobar en la imagen de CI (trae `motor/inputs/MANIFEST.sha256` y el CSV de CyL, no las partes)."""

    def test_el_manifiesto_declara_los_zip_nacionales_y_las_fuentes_electorales(self):
        m = leer_manifiesto(MANIFIESTO)
        self.assertEqual(SHA_SECCIONADO, m["inputs/seccionado_2025.zip"])
        self.assertEqual(SHA_PADRON, m["inputs/65034.csv.zip"])
        self.assertEqual("bd091a2a878afd3aa0e9bf2af52f2484e24d967020c56cee5b1e320c339aa94c", m["inputs/rtve_aragon_2026_secciones.json"])
        self.assertEqual("ac750499cc180c1241465a42b089044cd3095850b078113bc900b1a33538899a", m["inputs/COMARCAS.csv"])
        self.assertIn("inputs/cyl_2026_secciones_partidos.csv", m)

    def test_el_csv_de_castilla_y_leon_esta_en_el_manifiesto_con_la_huella_del_contrato_y_la_del_fichero(self):
        fuente = json.loads(CONTRATO_CYL.read_text(encoding="utf-8"))["sources"][0]
        self.assertEqual("inputs/cyl_2026_secciones_partidos.csv", fuente["path"])
        self.assertEqual(fuente["sha256"], leer_manifiesto(MANIFIESTO)[fuente["path"]])
        fichero = ROOT / "motor" / fuente["path"]
        if fichero.is_file():
            self.assertEqual(fuente["sha256"], hashlib.sha256(fichero.read_bytes()).hexdigest())

    def test_p40_no_contradice_al_manifiesto(self):
        paso = [l for l in P40.read_text(encoding="utf-8").splitlines() if "seccionado_2025.zip.part00" in l]
        self.assertEqual(1, len(paso), "el paso de P40 que une las partes del seccionado")
        literales = HEX64.findall(paso[0])
        if literales:  # forma actual: la huella escrita en el workflow; si un día se lee del manifiesto, no hay literal y basta que lo cite
            self.assertEqual([SHA_SECCIONADO], literales)
            self.assertEqual(leer_manifiesto(MANIFIESTO)["inputs/seccionado_2025.zip"], literales[0])
        else:
            self.assertIn("MANIFEST.sha256", paso[0])
        union = re.search(r"cat ((?:motor/inputs/partes/seccionado_2025\.zip\.part\d\d )+)> /tmp/seccionado_2025\.zip", paso[0])
        self.assertIsNotNone(union, "P40 une las partes del seccionado en /tmp/seccionado_2025.zip")
        self.assertEqual([f"motor/inputs/partes/seccionado_2025.zip.part0{i}" for i in range(3)], union.group(1).split())

    def test_el_manifiesto_congelado_de_aragon_es_un_subconjunto_del_unico(self):
        congelado = leer_manifiesto(ROOT / "motor/territorios/aut02/inputs/MANIFEST.sha256")  # evidencia del Run #9: no se edita
        unico = leer_manifiesto(MANIFIESTO)
        self.assertEqual(3, len(congelado))
        self.assertEqual({}, {r: s for r, s in congelado.items() if unico.get(r) != s})

    def test_control_un_manifiesto_distinto_se_detecta(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d, "a"), Path(d, "b")
            a.write_text(f"{'1' * 64}  inputs/x.zip\n", encoding="utf-8")
            b.write_text(f"{'2' * 64}  inputs/x.zip\n# comentario\n\n", encoding="utf-8")
            self.assertEqual({"inputs/x.zip": "1" * 64}, leer_manifiesto(a))
            self.assertNotEqual(leer_manifiesto(a), leer_manifiesto(b))


@unittest.skipIf(SIN_PARTES, "sin motor/inputs/partes: la imagen de CI lo excluye; corre en local y en el job con checkout")
class HuellasConLasPartes(unittest.TestCase):
    def setUp(self):
        self.partes_manifiesto = leer_manifiesto(PARTES / "MANIFEST_PARTES.sha256")
        self.script = (PARTES / "reconstruir_fuentes.sh").read_text(encoding="utf-8")

    def nombres(self, zip_: str) -> list[str]:
        return sorted(n for n in self.partes_manifiesto if n.startswith(zip_ + ".part"))

    def test_las_partes_del_disco_son_las_del_manifiesto_y_su_union_da_la_huella_del_zip(self):
        en_disco = sorted(p.name for p in PARTES.iterdir() if ES_PARTE.match(p.name))
        self.assertEqual(sorted(self.partes_manifiesto), en_disco)
        unico = leer_manifiesto(MANIFIESTO)
        for zip_, n in ZIP_PARTES.items():
            self.assertEqual([f"{zip_}.part{i:02d}" for i in range(n)], self.nombres(zip_), "partes contiguas desde 00")
            union = hashlib.sha256()
            for nombre in self.nombres(zip_):
                datos = (PARTES / nombre).read_bytes()
                self.assertEqual(self.partes_manifiesto[nombre], hashlib.sha256(datos).hexdigest(), nombre)
                union.update(datos)
            self.assertEqual(unico[f"inputs/{zip_}"], union.hexdigest(), zip_)

    def test_el_guion_une_las_mismas_partes_y_no_copia_huellas(self):
        for zip_ in ZIP_PARTES:
            union = [l for l in self.script.splitlines() if l.startswith("cat ") and l.endswith(f"> ../{zip_}")]
            self.assertEqual(1, len(union), zip_)
            self.assertEqual(self.nombres(zip_), union[0][4:].split(" > ")[0].split())
        self.assertEqual([], HEX64.findall(self.script), "la huella de cada ZIP sale de MANIFEST.sha256, no de una copia")
        self.assertIn("inputs/MANIFEST.sha256", self.script)

    def ejecutar_guion(self, huellas: dict[str, str] | None, alterar: str | None = None, solo: str | None = None):
        """Árbol sintético `motor/inputs/` con partes diminutas y el guion real; devuelve (código, salida, ZIP unidos).

        `solo`: el manifiesto declara únicamente ese ZIP, con su huella CORRECTA (así un fallo no puede deberse a una huella mala).
        """
        with tempfile.TemporaryDirectory() as d:
            inputs = Path(d, "motor/inputs")
            (inputs / "partes").mkdir(parents=True)
            shutil.copy2(PARTES / "reconstruir_fuentes.sh", inputs / "partes/reconstruir_fuentes.sh")
            uniones, filas = {}, []
            for zip_, n in ZIP_PARTES.items():
                trozos = [f"{zip_}-trozo-{i}".encode() for i in range(n)]
                for i, t in enumerate(trozos):
                    (inputs / f"partes/{zip_}.part{i:02d}").write_bytes(t)
                    filas.append(f"{hashlib.sha256(t).hexdigest()}  {zip_}.part{i:02d}")
                uniones[zip_] = b"".join(trozos)
            (inputs / "partes/MANIFEST_PARTES.sha256").write_text("\n".join(filas) + "\n", encoding="utf-8")
            if huellas is None:
                huellas = {z: hashlib.sha256(u).hexdigest() for z, u in uniones.items()}
            if solo:
                huellas = {solo: huellas[solo]}
            (inputs / "MANIFEST.sha256").write_text("".join(f"{h}  inputs/{z}\n" for z, h in huellas.items()), encoding="utf-8")
            if alterar:
                (inputs / "partes" / alterar).write_bytes(b"alterada")
            r = subprocess.run(["bash", str(inputs / "partes/reconstruir_fuentes.sh")], capture_output=True, text=True, timeout=60)
            hechos = {z: (inputs / z).read_bytes() if (inputs / z).is_file() else None for z in ZIP_PARTES}
            return r.returncode, r.stdout + r.stderr, hechos, uniones

    def test_el_guion_reconstruye_y_verifica_contra_el_manifiesto(self):
        codigo, salida, hechos, uniones = self.ejecutar_guion(None)
        self.assertEqual(0, codigo, salida)
        self.assertEqual(uniones, hechos)
        self.assertIn("Fuentes reconstruidas y verificadas.", salida)

    def test_el_guion_falla_si_la_huella_del_manifiesto_no_casa(self):
        mala = {"seccionado_2025.zip": "0" * 64, "65034.csv.zip": SHA_PADRON}
        codigo, salida, *_ = self.ejecutar_guion(mala)
        self.assertNotEqual(0, codigo)
        self.assertIn("inputs/seccionado_2025.zip: FAILED", salida)

    def test_el_guion_falla_si_el_manifiesto_no_declara_un_zip(self):
        """El manifiesto trae un solo ZIP y con su huella correcta: el fallo ha de venir del recuento de líneas, no de una huella mala."""
        for zip_ in ZIP_PARTES:
            with self.subTest(declarado=zip_):
                codigo, salida, *_ = self.ejecutar_guion(None, solo=zip_)
                self.assertNotEqual(0, codigo, salida)
                self.assertIn("debe declarar", salida)
                self.assertNotIn("Fuentes reconstruidas y verificadas.", salida)

    def test_el_guion_falla_si_una_parte_esta_alterada(self):
        codigo, salida, *_ = self.ejecutar_guion(None, alterar="65034.csv.zip.part01")
        self.assertNotEqual(0, codigo)
        self.assertIn("65034.csv.zip.part01: FAILED", salida)


def patron_a_regex(patron: str, base: str = "") -> re.Pattern:
    """Patrón de `.gitattributes` (semántica de gitignore, sin negaciones) → regex sobre rutas relativas a la raíz; `base` = carpeta del fichero."""
    anclado = "/" in patron.rstrip("/")
    p, i, out = patron.lstrip("/"), 0, []
    while i < len(p):
        c = p[i]
        if p.startswith("**/", i) and (i == 0 or p[i - 1] == "/"):
            out.append("(?:.*/)?")
            i += 3
        elif p.startswith("/**", i) and i + 3 == len(p):
            out.append("/.*")
            i += 3
        elif c == "*":
            out.append("[^/]*")
            i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(c))
            i += 1
    cuerpo = "".join(out)
    prefijo = re.escape(base + "/") if base else ""
    return re.compile("^" + prefijo + ("" if anclado else "(?:.*/)?") + cuerpo + "$")


def reglas_de(texto: str, base: str = "") -> list[tuple[str, list[str], re.Pattern]]:
    """(patrón, atributos, regex) de cada regla de un `.gitattributes`."""
    reglas = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and not linea.startswith("[attr]"):
            patron, *atributos = linea.split()
            reglas.append((patron, atributos, patron_a_regex(patron, base)))
    return reglas


def reglas_del_arbol(raiz: Path, versionados: list[str]) -> list[tuple[str, list[str], re.Pattern]]:
    reglas = []
    for rel in versionados:
        if rel == ".gitattributes" or rel.endswith("/.gitattributes"):
            reglas += [(f"{rel}: {p}", a, r) for p, a, r in reglas_de((raiz / rel).read_text(encoding="utf-8"), rel.rpartition("/")[0])]
    return reglas


def reglas_sin_ficheros(reglas, versionados: list[str]) -> list[str]:
    return [p for p, _, regex in reglas if not any(regex.match(f) for f in versionados)]


PUNTERO_LFS = b"version https://git-lfs.github.com/spec/v1"


def punteros_lfs_en_el_indice(raiz: Path) -> list[str]:
    """Ficheros versionados cuyo blob es un puntero LFS (los que listaría `git lfs ls-files`), leyendo solo blobs de menos de 1 KiB."""
    lista = subprocess.run(["git", "ls-files", "-s", "-z"], cwd=raiz, capture_output=True, check=True).stdout.split(b"\0")
    blobs = {}
    for fila in filter(None, lista):
        meta, _, ruta = fila.partition(b"\t")
        modo, oid = meta.split()[:2]
        if modo != b"160000":  # un submódulo es un commit, no un blob
            blobs.setdefault(oid.decode(), []).append(ruta.decode("utf-8", "surrogateescape"))
    ids = "".join(f"{i}\n" for i in blobs).encode()
    tamanos = subprocess.run(["git", "cat-file", "--batch-check=%(objectname) %(objectsize)"], cwd=raiz, input=ids, capture_output=True,
                             check=True).stdout.decode().split("\n")
    pequenos = [f.split()[0] for f in tamanos if f and f.split()[1].isdigit() and int(f.split()[1]) < 1024]
    contenido = subprocess.run(["git", "cat-file", "--batch"], cwd=raiz, input="".join(f"{i}\n" for i in pequenos).encode(),
                               capture_output=True, check=True).stdout
    punteros, pos = [], 0
    for _ in pequenos:  # «<id> blob <n>\n<n bytes>\n»
        cab, _, resto = contenido[pos:].partition(b"\n")
        oid, _, n = cab.split()
        cuerpo = resto[: int(n)]
        pos += len(cab) + 1 + int(n) + 1
        if cuerpo.startswith(PUNTERO_LFS):
            punteros += blobs[oid.decode()]
    return sorted(punteros)


@unittest.skipIf(shutil.which("git") is None, "sin git")
class TraductorDePatronesContraGit(unittest.TestCase):
    """El oráculo es `git check-attr`: el traductor de patrones coincide con git en una batería de rutas y patrones."""

    PATRONES = ["a/b/*", "a/**/*.csv", "*.zip", "/raiz.txt", "a/*.py", "**/x.bin", "d/e?.txt", "n/**"]
    RUTAS = ["a/b/f.py", "a/b/c/f.py", "a/f.csv", "a/b/c/f.csv", "f.csv", "k/z.zip", "z.zip", "raiz.txt", "o/raiz.txt", "a/b/g.csv", "x.bin",
             "q/r/x.bin", "d/ea.txt", "d/eab.txt", "d/e/a.txt", "n/p", "n/p/q.txt", "n", "a/y.py"]

    def test_mismos_ficheros_que_git(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            subprocess.run(["git", "init", "-q"], cwd=raiz, check=True)
            (raiz / ".gitattributes").write_text("".join(f"{p} marca{i}\n" for i, p in enumerate(self.PATRONES)), encoding="utf-8")
            salida = subprocess.run(["git", "check-attr", "-a", "--"] + self.RUTAS, cwd=raiz, capture_output=True, text=True,
                                    check=True).stdout
            con_git = {(l.split(": ")[0], l.split(": ")[1]) for l in salida.splitlines() if not l.endswith("unspecified")}
            propios = {(ruta, f"marca{i}") for i, (_, _, rx) in enumerate(reglas_de((raiz / ".gitattributes").read_text(encoding="utf-8")))
                       for ruta in self.RUTAS if rx.match(ruta)}
            self.assertEqual(con_git, propios)
            self.assertEqual({f"marca{i}" for i in range(len(self.PATRONES))}, {m for _, m in propios}, "cada patrón de la batería casa con alguna ruta")
            self.assertLess(len(propios), len(self.PATRONES) * len(self.RUTAS) // 3, "y no con todas")


class ReglasDeGitattributes(unittest.TestCase):
    def test_control_una_regla_muerta_se_detecta_y_una_viva_no(self):
        reglas = reglas_de("viva/* whitespace=-blank-at-eof\nmuerta/*.zip filter=lfs diff=lfs merge=lfs -text\n")
        self.assertEqual(["muerta/*.zip"], reglas_sin_ficheros(reglas, ["viva/a.py", "otra/b.zip"]))
        self.assertEqual([], reglas_sin_ficheros(reglas, ["viva/a.py", "muerta/b.zip"]))

    def test_las_dos_reglas_lfs_retiradas_estaban_muertas(self):
        """Valor del hallazgo: `motor/inputs/seccionado_2025.zip` y `65034.csv.zip` no se versionan (viven en partes)."""
        viejas = reglas_de("motor/inputs/seccionado_2025.zip filter=lfs diff=lfs merge=lfs -text\nmotor/inputs/65034.csv.zip filter=lfs diff=lfs merge=lfs -text\n")
        versionados = [f"motor/inputs/partes/{n}" for n in ("seccionado_2025.zip.part00", "65034.csv.zip.part00")] + ["motor/inputs/MANIFEST.sha256"]
        self.assertEqual(2, len(reglas_sin_ficheros(viejas, versionados)))

    @unittest.skipIf(SIN_INDICE, "sin índice de git: la imagen de CI no trae .git; corre en local y en el job con checkout")
    def test_cada_regla_del_arbol_cubre_ficheros_y_lfs_es_coherente_con_los_punteros(self):
        versionados = [f for f in subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
                       if f and (ROOT / f).exists()]
        reglas = reglas_del_arbol(ROOT, versionados)
        self.assertGreaterEqual(len(reglas), 3, "el árbol conserva sus reglas de bytes preservados")
        self.assertEqual([], reglas_sin_ficheros(reglas, versionados), "regla de .gitattributes sin ningún fichero versionado")
        con_lfs = sorted(f for f in versionados if any("filter=lfs" in a and rx.match(f) for _, a, rx in reglas))
        self.assertEqual(con_lfs, punteros_lfs_en_el_indice(ROOT), "ficheros con regla LFS ≠ punteros LFS del índice (git lfs ls-files)")


if __name__ == "__main__":
    unittest.main()
