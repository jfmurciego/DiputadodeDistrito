"""PROYECTO: Diputado de Distrito
PRUEBA: auditoría M-A8-03, M-A9GOB-15, M-A7-07 y M-A8-04 (parte sin riesgo de huellas): lo que instalan la imagen Docker y los workflows con hashes lleva `--hash`.
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: 7 de los 8 `operacion/requirements*.lock` no llevaban hashes y el de base solo fijaba 7 paquetes directos: los transitivos (python-dateutil, packaging,
  certifi…) flotaban en cada construcción de la imagen (T-685 ya costó una huella por un numpy indirecto) y nada comprobaba que PyPI sirviera lo mismo que ayer.
QUÉ HACE: (1) cada `pip install` del operacion/Dockerfile instala un lock con `--no-deps --require-hashes` (o es el arranque de pip) y ese lock está copiado antes;
  (2) cada lock con hashes tiene todos sus paquetes con `==` y al menos un `--hash=sha256:<64 hex>`, sin opciones ni URL que se salten la verificación;
  (3) los locks con hashes llevan los mismos pines que sus pares sin hashes (`requirements.lock`, `requirements-gerrychain-m05.lock`) y el entorno de huellas de LINEA_BASE.json; (mudanza:vieja)
  (4) los locks sin hashes que leen los workflows por línea (`grep '^PyYAML=='`, `pins()` de P20, entorno_imagen.py) y cuyo sha256 entra en la clave de reanudación siguen siendo de
  una línea por paquete; (5) ningún lock de operacion/ fija un `certifi` anterior a 2026.10.18 (PYSEC-2026-4320).
NO HACE: instalar nada ni usar la red (los hashes se comprobaron al instalar en venvs limpios de CPython 3.11, 3.12 y 3.13; ver el registro); fijar la imagen base por digest.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPERACION = ROOT / "operacion"
DOCKERFILE = OPERACION / "Dockerfile"  # mudanza:vieja
LINEA_BASE = ROOT / "archivo/docs/ESTUDIOS/T666_DESLINDE_FORMACION_GLOBAL/comparacion/LINEA_BASE.json"
WORKFLOWS = ROOT / ".github/workflows"

# Pares (sin hashes → con hashes). Los sin hashes los leen los workflows por línea y su sha256 entra en la clave de reanudación; los con hashes los instala el Dockerfile.  # mudanza:vieja
PARES = {
    "requirements.lock": "requirements-hashes.lock",  # mudanza:vieja
    "requirements-gerrychain-m05.lock": "requirements-gerrychain-m05-hashes.lock",  # mudanza:vieja
}
# Locks que instala un workflow (no el Dockerfile) y que van con hashes: p40-publicacion.yml (visor analítico Congreso, opt-in).  # mudanza:vieja
CON_HASHES_EN_WORKFLOW = {"requirements-congreso-piloto.lock": "p40-publicacion.yml"}  # mudanza:vieja
CERTIFI_CORREGIDO = (2026, 10, 18)  # PYSEC-2026-4320 (certifi < 2026.10.18); fuente: aviso de PyPI/OSV citado en la auditoría a8_pruebas (§2.8)

LINEA_REQUISITO = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([A-Za-z0-9._+!-]+)((?:\s+--hash=sha256:[0-9a-f]{64})+)\s*$")


def norm(nombre: str) -> str:
    return re.sub(r"[-_.]+", "-", nombre).lower()


def lineas_logicas(texto: str) -> list[str]:
    """Une las continuaciones con «\\» y descarta comentarios y blancos, como el lector de requirements de pip."""
    salida, acum = [], ""
    for linea in texto.splitlines():
        if not acum and (not linea.strip() or linea.lstrip().startswith("#")):
            continue
        if linea.endswith("\\"):
            acum += linea[:-1] + " "
            continue
        salida.append((acum + linea).strip())
        acum = ""
    if acum:
        salida.append(acum.strip())
    return salida


def leer_lock_con_hashes(texto: str) -> tuple[dict[str, tuple[str, list[str]]], list[str]]:
    """({paquete: (versión, [sha256])}, violaciones). Toda línea lógica debe ser `nombre==versión` con ≥ 1 `--hash=sha256:`."""
    paquetes, malas = {}, []
    for linea in lineas_logicas(texto):
        m = LINEA_REQUISITO.match(linea)
        if not m:
            malas.append(f"sin ==versión o sin --hash válido (o con otra opción): {linea[:90]}")
            continue
        nombre = norm(m.group(1))
        hashes = re.findall(r"--hash=sha256:([0-9a-f]{64})", m.group(3))
        if nombre in paquetes:
            malas.append(f"paquete repetido: {nombre}")
        if len(set(hashes)) != len(hashes):
            malas.append(f"hash repetido en {nombre}")
        paquetes[nombre] = (m.group(2), hashes)
    if not paquetes:
        malas.append("lock vacío")
    return paquetes, malas


def pines_planos(texto: str) -> dict[str, str]:
    return {norm(k): v for k, v in re.findall(r"(?m)^([A-Za-z0-9_.-]+)==(\S+)", texto)}


def instalaciones_del_dockerfile(texto: str) -> tuple[list[str], list[str]]:
    """(locks que instala, violaciones) de cada `pip install` de las instrucciones RUN y de los COPY previos."""
    malas, locks = [], []
    instrucciones = re.sub(r"\\\n\s*", " ", texto)
    copiados = set()
    for linea in instrucciones.splitlines():
        if linea.startswith("COPY ") and linea.split()[1].startswith("operacion/"):
            copiados.add(linea.split()[2])
        if not linea.startswith("RUN "):
            continue
        for orden in linea[4:].split("&&"):
            if "pip install" not in orden:
                continue
            if re.search(r"--upgrade pip==\d+(\.\d+)*\s*$", orden):
                continue  # arranque de pip (por versión; sin hash: pendiente documentado en el Dockerfile)  # mudanza:vieja
            lock = re.findall(r"(?:^|\s)-r\s+(\S+)", orden)
            if "--require-hashes" not in orden or "--no-deps" not in orden or len(lock) != 1:
                malas.append(f"pip install sin --no-deps --require-hashes -r <lock>: {orden.strip()[:110]}")
                continue
            if re.search(r"\S==\S", re.sub(r"(?:^|\s)-r\s+\S+", " ", orden)):
                malas.append(f"requisitos sueltos junto al lock: {orden.strip()[:110]}")
            locks.append(lock[0])
            if lock[0] not in copiados:
                malas.append(f"{lock[0]} se instala sin COPY previo en el Dockerfile")  # mudanza:vieja
    if not locks:
        malas.append("el Dockerfile no instala ningún lock con hashes")  # mudanza:vieja
    return locks, malas


class ValidadoresDetectanLoMalo(unittest.TestCase):
    """Controles negativos: sin ellos, un validador que acepta todo daría verde."""

    HASH = "a" * 64

    def test_lock_sin_hash_en_un_paquete(self):
        _, malas = leer_lock_con_hashes(f"numpy==2.4.6 \\\n    --hash=sha256:{self.HASH}\npandas==2.3.2\n")
        self.assertEqual(len(malas), 1)
        self.assertIn("pandas==2.3.2", malas[0])

    def test_lock_con_rango_o_extras_o_hash_corto_o_opcion_de_indice(self):
        for texto in (f"numpy>=2 \\\n    --hash=sha256:{self.HASH}\n",
                      f"numpy[x]==2.4.6 \\\n    --hash=sha256:{self.HASH}\n",
                      "numpy==2.4.6 \\\n    --hash=sha256:abc\n",
                      f"--index-url https://otro.example/simple\nnumpy==2.4.6 \\\n    --hash=sha256:{self.HASH}\n",
                      f"numpy==2.4.6 \\\n    --hash=sha256:{self.HASH} \\\n    --hash=sha256:{self.HASH}\n"):
            with self.subTest(texto=texto[:50]):
                self.assertTrue(leer_lock_con_hashes(texto)[1])

    def test_lock_correcto_y_comentarios_no_cuentan(self):
        paquetes, malas = leer_lock_con_hashes(
            f"# cabecera\n\nNumPy==2.4.6 \\\n    --hash=sha256:{self.HASH} \\\n    --hash=sha256:{'b' * 64}\n# otro comentario\nsix==1.17.0 \\\n    --hash=sha256:{'c' * 64}\n")
        self.assertEqual(malas, [])
        self.assertEqual(paquetes, {"numpy": ("2.4.6", [self.HASH, "b" * 64]), "six": ("1.17.0", ["c" * 64])})

    def test_dockerfile_anterior_a_este_cambio_se_rechaza(self):
        anterior = ("COPY operacion/requirements.lock /app/operacion/requirements.lock\n"
                    "COPY operacion/requirements-gerrychain-m05.lock /app/operacion/requirements-gerrychain-m05.lock\n"
                    "COPY operacion/requirements-exacto.lock /app/operacion/requirements-exacto.lock\n"
                    "RUN python -m pip install --no-cache-dir --upgrade pip==25.2 \\\n"
                    " && python -m pip install --no-cache-dir -r /app/operacion/requirements.lock \\\n"
                    " && python -m pip install --no-cache-dir pytest==8.4.2 \\\n"
                    " && python -m pip install --no-cache-dir --no-deps --require-hashes -r /app/operacion/requirements-exacto.lock \\\n"
                    " && python -m venv /opt/ddd-gerrychain \\\n"
                    " && /opt/ddd-gerrychain/bin/python -m pip install --no-cache-dir --upgrade pip==25.2 \\\n"
                    " && /opt/ddd-gerrychain/bin/python -m pip install --no-cache-dir -r /app/operacion/requirements-gerrychain-m05.lock\n")
        locks, malas = instalaciones_del_dockerfile(anterior)
        self.assertEqual(locks, ["/app/operacion/requirements-exacto.lock"])
        self.assertEqual(len(malas), 3)  # requirements.lock, pytest suelto y el lock de GerryChain, los tres sin hashes  # mudanza:vieja

    def test_dockerfile_con_lock_sin_copy_se_rechaza(self):
        texto = "RUN python -m pip install --no-deps --require-hashes -r /app/operacion/requirements-hashes.lock\n"
        _, malas = instalaciones_del_dockerfile(texto)
        self.assertEqual(malas, ["/app/operacion/requirements-hashes.lock se instala sin COPY previo en el Dockerfile"])  # mudanza:vieja


class DockerfileInstalaConHashes(unittest.TestCase):
    def setUp(self):
        self.locks, self.malas = instalaciones_del_dockerfile(DOCKERFILE.read_text(encoding="utf-8"))

    def test_cada_pip_install_va_con_hashes_sin_dependencias_y_con_copy_previo(self):
        self.assertEqual(self.malas, [])

    def test_instala_el_entorno_principal_el_exacto_y_el_venv_de_gerrychain(self):
        self.assertEqual(sorted(Path(x).name for x in self.locks),
                         ["requirements-exacto.lock", "requirements-gerrychain-m05-hashes.lock", "requirements-hashes.lock"])  # mudanza:vieja

    def test_todo_lock_instalado_existe_y_lleva_hashes(self):
        for lock in self.locks:
            fichero = OPERACION / Path(lock).name
            with self.subTest(lock=fichero.name):
                _, malas = leer_lock_con_hashes(fichero.read_text(encoding="utf-8"))
                self.assertEqual(malas, [])

    def test_la_etiqueta_de_python_sigue_siendo_3_11_13(self):
        # entorno_imagen.python_de_la_imagen lee este FROM; fijarlo por digest exige verificar el digest en el registro (pendiente documentado)
        self.assertRegex(DOCKERFILE.read_text(encoding="utf-8"), r"(?m)^FROM python:3\.11\.13-slim-bookworm(@sha256:[0-9a-f]{64})?$")


class LocksConHashesDeWorkflows(unittest.TestCase):
    def test_el_workflow_sigue_instalando_el_lock_y_el_lock_lleva_hashes(self):
        for lock, workflow in CON_HASHES_EN_WORKFLOW.items():
            with self.subTest(lock=lock):
                self.assertIn(f"operacion/{lock}", (WORKFLOWS / workflow).read_text(encoding="utf-8"), "la lista del test está obsoleta")
                _, malas = leer_lock_con_hashes((OPERACION / lock).read_text(encoding="utf-8"))
                self.assertEqual(malas, [])


class MismosPinesQueLosLocksSinHashes(unittest.TestCase):
    def test_los_pines_directos_son_los_mismos(self):
        for plano, con_hashes in PARES.items():
            directos = pines_planos((OPERACION / plano).read_text(encoding="utf-8"))
            paquetes, malas = leer_lock_con_hashes((OPERACION / con_hashes).read_text(encoding="utf-8"))
            self.assertEqual(malas, [], con_hashes)
            with self.subTest(par=con_hashes):
                self.assertGreaterEqual(len(directos), 7)
                self.assertEqual({k: paquetes.get(k, ("AUSENTE",))[0] for k in directos}, directos)

    def test_el_entorno_de_huellas_es_el_de_linea_base(self):
        entorno = json.loads(LINEA_BASE.read_text(encoding="utf-8"))["entorno"]
        paquetes, _ = leer_lock_con_hashes((OPERACION / PARES["requirements.lock"]).read_text(encoding="utf-8"))  # mudanza:vieja
        for nombre in ("numpy", "shapely", "pandas", "geopandas", "pyogrio", "pyproj"):
            with self.subTest(paquete=nombre):
                self.assertEqual(paquetes[nombre][0], entorno[nombre])

    def test_el_cierre_trae_las_transitivas_de_pandas_y_geopandas(self):
        paquetes, _ = leer_lock_con_hashes((OPERACION / PARES["requirements.lock"]).read_text(encoding="utf-8"))  # mudanza:vieja
        # pandas 2.3 requiere python-dateutil, pytz y tzdata; pyproj y pyogrio, certifi; geopandas y pyogrio, packaging (metadatos de PyPI)
        for nombre in ("python-dateutil", "pytz", "tzdata", "certifi", "packaging"):
            self.assertIn(nombre, paquetes)

    def test_pytest_ya_no_se_instala_suelto(self):
        paquetes, _ = leer_lock_con_hashes((OPERACION / PARES["requirements.lock"]).read_text(encoding="utf-8"))  # mudanza:vieja
        self.assertEqual(paquetes["pytest"][0], "8.4.2")
        for nombre in ("iniconfig", "pluggy", "pygments"):
            self.assertIn(nombre, paquetes)


class LocksSinHashesSiguenSiendoDeUnaLineaPorPaquete(unittest.TestCase):
    """Los leen por línea: p90-automatico.yml (`grep -E '^PyYAML=='` → `pip install "<línea>"`), p80-verificacion-motor.yml (`grep -i`), `pins()` de P20 y de
    p80_cadenas.sh, herramientas/entorno_imagen.py y `test_bateria_motor` (ensemble); el sha256 de requirements.lock es la línea `@entorno` de la clave de reanudación (mudanza:vieja)
    (herramientas/reanudacion.py). Hashearlos en su sitio exige cambiar esas lecturas (workflows protegidos) y acepta invalidar las reanudaciones."""

    SIN_HASHES = ("requirements.lock", "requirements-gerrychain-m05.lock", "requirements-ensemble.lock")  # mudanza:vieja

    def test_sin_continuaciones_ni_hashes(self):
        for lock in self.SIN_HASHES:
            texto = (OPERACION / lock).read_text(encoding="utf-8")
            with self.subTest(lock=lock):
                self.assertNotIn("--hash", texto)
                self.assertFalse([l for l in texto.splitlines() if l.endswith("\\")])

    def test_el_grep_de_pyyaml_da_un_requisito_que_pip_acepta(self):
        lineas = [l for l in (OPERACION / "requirements.lock").read_text(encoding="utf-8").splitlines() if l.startswith("PyYAML==")]  # mudanza:vieja
        self.assertEqual(len(lineas), 1)
        self.assertRegex(lineas[0], r"^PyYAML==\d+(\.\d+)*$")


class CertifiSinAvisoDeVulnerabilidad(unittest.TestCase):
    def test_ningun_lock_de_operacion_fija_un_certifi_anterior_al_corregido(self):
        vistos = 0
        for lock in sorted(OPERACION.glob("requirements*.lock")):
            version = pines_planos(lock.read_text(encoding="utf-8")).get("certifi")
            if version is None:
                continue
            vistos += 1
            with self.subTest(lock=lock.name):
                self.assertGreaterEqual(tuple(int(x) for x in version.split(".")), CERTIFI_CORREGIDO)
        self.assertGreaterEqual(vistos, 4)  # cartografía-nacional, requirements-hashes, gerrychain-m05-hashes y congreso-piloto


if __name__ == "__main__":
    unittest.main()
