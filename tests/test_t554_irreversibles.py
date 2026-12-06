"""T-554 (D-287, propietario 05-12; excepción a D-127): publicar, borrar de R2 y depositar en Zenodo de verdad exigen una confirmación
que un workflow no puede dar solo.

Contrato que vigila este test (lee los workflows reales, sin red ni git):
  1. Todo job que ejecuta una operación irreversible (despliegue de Pages, Release pública, depósito real en Zenodo, poda o borrado en R2)
     tiene, entre sus `needs` (transitivos), un job puerta: `environment: irreversible` (el entorno con revisor humano que crea el
     propietario), `permissions: {}`, sin secretos ni variables, sin `uses` en sus pasos.
  2. Los jobs que dependen directamente de la puerta citan `needs.<puerta>.result == 'success'` en su `if` (una puerta saltada por
     error no abre el paso).
  3. Los jobs con operaciones irreversibles declaran sus propios `permissions` (nunca heredan los del workflow ni `write-all`).
  4. `irreversible` solo lo usan jobs puerta; el resto de entornos (`produccion`, `publicacion`, `registro`) no cambia aquí.
`produccion` sigue sin revisor (D-127): la campaña se controla con la frase del propietario (D-52), no con esta puerta.
"""
import copy
import re
import unittest
from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows"

# Operaciones irreversibles reconocidas en `run:` / `uses:` de un paso. Lo que no esté aquí no lo vigila este test.
MARCAS = {
    "despliegue de Pages": re.compile(r"actions/deploy-pages@"),
    "Release pública": re.compile(r"\bgh release (create|delete|upload)\b"),
    "depósito real en Zenodo": re.compile(r"zenodo_deposito\.py\s+depositar\s+--destino\s+Zenodo\b"),
    "poda de R2": re.compile(r"\bpodar_r2\.py\b"),
    "borrado en R2": re.compile(r"\baws\s+s3\s+rm\b|\bdelete-objects?\b|\baws\s+s3\s+sync\b[^\n]*--delete\b"),
}
PUERTAS_ESPERADAS = {
    ("p40-publicacion.yml", "confirmar"),
    ("p50-publicacion-academica.yml", "confirmar"),
    ("p70-archivo.yml", "confirmar_poda"),
}


def cargar():
    return {p.name: yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(WF.glob("*.yml"))}


def _needs(job):
    n = job.get("needs") or []
    return [n] if isinstance(n, str) else list(n)


def _texto_paso(paso):
    return f"{paso.get('run', '')}\n{paso.get('uses', '')}"


def marcas_del_job(job):
    return sorted({nombre for paso in job.get("steps") or [] for nombre, rx in MARCAS.items() if rx.search(_texto_paso(paso))})


def es_puerta(job):
    """Job puerta: entorno `irreversible`, sin permisos, sin secretos ni variables y sin acciones de terceros."""
    if job.get("environment") != "irreversible":
        return False
    if job.get("permissions") != {}:
        return False
    texto = yaml.safe_dump(job)
    if re.search(r"\b(secrets|vars)\.|inherit", texto):
        return False
    return all("uses" not in paso for paso in job.get("steps") or [])


def ancestros(jobs, nombre):
    visto, pendientes = set(), list(_needs(jobs[nombre]))
    while pendientes:
        n = pendientes.pop()
        if n in visto or n not in jobs:
            continue
        visto.add(n)
        pendientes.extend(_needs(jobs[n]))
    return visto


def defectos(docs):
    """Lista de defectos (texto) del conjunto de workflows; vacía si se cumple el contrato."""
    malos = []
    for wf, doc in docs.items():
        jobs = doc.get("jobs") or {}
        puertas = {n for n, j in jobs.items() if j.get("environment") == "irreversible"}
        for n in sorted(puertas):
            if not es_puerta(jobs[n]):
                malos.append(f"{wf}:{n}: el entorno irreversible solo vale para un job puerta (permissions: {{}}, sin secretos, sin uses)")
        for nombre, job in jobs.items():
            marcas = marcas_del_job(job)
            if not marcas:
                continue
            if nombre in puertas:
                malos.append(f"{wf}:{nombre}: una puerta no puede ejecutar {marcas}")
                continue
            puertas_previas = sorted(a for a in ancestros(jobs, nombre) if a in puertas and es_puerta(jobs[a]))
            if not puertas_previas:
                malos.append(f"{wf}:{nombre}: ejecuta {marcas} sin una puerta `environment: irreversible` entre sus needs")
            perm = job.get("permissions")
            if not isinstance(perm, dict) or not perm:
                malos.append(f"{wf}:{nombre}: declara sus permisos por job (no hereda los del workflow)")
            elif any(v == "write" and k in ("packages", "deployments", "security-events") for k, v in perm.items()):
                malos.append(f"{wf}:{nombre}: permiso de escritura que ninguna operación irreversible necesita")
        for nombre, job in jobs.items():
            for p in _needs(job):
                if p in puertas and es_puerta(jobs[p]):
                    cond = str(job.get("if", ""))
                    if f"needs.{p}.result == 'success'" not in cond:
                        malos.append(f"{wf}:{nombre}: depende de la puerta {p} pero su `if` no exige `needs.{p}.result == 'success'`")
    return malos


class IrreversiblesConPuerta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = cargar()

    def test_el_contrato_se_cumple_en_los_workflows_reales(self):
        self.assertEqual(defectos(self.docs), [])

    def test_las_tres_puertas_existen_y_son_puertas(self):
        for wf, job in PUERTAS_ESPERADAS:
            with self.subTest(wf=wf, job=job):
                self.assertTrue(es_puerta(self.docs[wf]["jobs"][job]))

    def test_cada_operacion_irreversible_conocida_esta_vigilada(self):
        """Control de que el test no es vacuo: las marcas aparecen en P40, P50 y P70 y cada una cuelga de su puerta."""
        vistas = {(wf, nombre): marcas_del_job(j) for wf, d in self.docs.items() for nombre, j in (d.get("jobs") or {}).items()}
        con_marca = {k: v for k, v in vistas.items() if v}
        self.assertIn("despliegue de Pages", con_marca[("p40-publicacion.yml", "publicar")])
        self.assertIn("Release pública", con_marca[("p50-publicacion-academica.yml", "publicar")])
        self.assertIn("depósito real en Zenodo", con_marca[("p50-publicacion-academica.yml", "zenodo")])
        self.assertIn("poda de R2", con_marca[("p70-archivo.yml", "podar")])

    def test_la_simulacion_y_la_prueba_no_pasan_por_la_puerta(self):
        """Quien simula o deposita en el sandbox no debe quedar esperando a un revisor: las puertas llevan `if` que las salta."""
        p70 = self.docs["p70-archivo.yml"]["jobs"]["confirmar_poda"]["if"]
        self.assertIn("!inputs.simular", p70)
        self.assertIn("inputs.destino == 'Zenodo'", self.docs["p50-publicacion-academica.yml"]["jobs"]["confirmar"]["if"])
        p40 = self.docs["p40-publicacion.yml"]["jobs"]["confirmar"]["if"]
        self.assertIn("inputs.simular != true", p40)
        self.assertIn("github.workflow == 'P40 Publicación'", p40)  # desde P00 Campaña (otro workflow) no hay puerta nueva

    def test_el_paso_siguiente_a_la_puerta_no_se_abre_si_la_puerta_fallo_o_no_corrio_cuando_hacia_falta(self):
        """Las tres condiciones del paso siguiente solo dejan pasar a una puerta saltada cuando no se pedía confirmación."""
        p70 = self.docs["p70-archivo.yml"]["jobs"]["podar"]["if"]
        self.assertIn("inputs.simular || needs.confirmar_poda.result == 'success'", p70)
        p50 = self.docs["p50-publicacion-academica.yml"]["jobs"]
        for job in ("publicar", "zenodo"):
            self.assertIn("inputs.destino != 'Zenodo' || needs.confirmar.result == 'success'", p50[job]["if"], job)
        p40 = self.docs["p40-publicacion.yml"]["jobs"]["preparar"]["if"]
        self.assertIn("needs.confirmar.result == 'success' || !(github.workflow == 'P40 Publicación' && inputs.simular != true)", p40)

    def test_la_puerta_de_p50_espera_al_resolutor(self):
        """Sin resolutor correcto no hay nada que publicar: la puerta no pide aprobación para nada."""
        self.assertEqual(self.docs["p50-publicacion-academica.yml"]["jobs"]["confirmar"]["needs"], "resolver")

    def test_irreversible_no_cambia_los_entornos_de_las_llaves(self):
        """Las llaves y secretos siguen en sus entornos; la puerta no lleva ninguno (D-127: `produccion` sin revisor)."""
        jobs = self.docs["p70-archivo.yml"]["jobs"]
        self.assertEqual(jobs["podar"]["environment"], "${{ !inputs.simular && 'produccion' || '' }}")
        self.assertEqual(self.docs["p50-publicacion-academica.yml"]["jobs"]["zenodo"]["environment"], "publicacion")
        self.assertEqual(self.docs["p50-publicacion-academica.yml"]["jobs"]["publicar"]["environment"], "publicacion")


class ControlesNegativos(unittest.TestCase):
    """Cada mutación en memoria de los workflows reales debe producir un defecto: el test no pasa en vacío."""

    @classmethod
    def setUpClass(cls):
        cls.base = cargar()

    def mutar(self, f):
        docs = copy.deepcopy(self.base)
        f(docs)
        return defectos(docs)

    def test_quitar_la_puerta_de_los_needs_de_podar(self):
        malos = self.mutar(lambda d: d["p70-archivo.yml"]["jobs"]["podar"].pop("needs"))
        self.assertTrue(any("podar" in m and "sin una puerta" in m for m in malos), malos)

    def test_quitar_la_puerta_de_los_needs_de_preparar_deja_a_publicar_sin_puerta(self):
        malos = self.mutar(lambda d: d["p40-publicacion.yml"]["jobs"]["preparar"].__setitem__("needs", ["resolver"]))
        self.assertTrue(any(m.startswith("p40-publicacion.yml:publicar") and "sin una puerta" in m for m in malos), malos)

    def test_puerta_con_entorno_distinto(self):
        malos = self.mutar(lambda d: d["p50-publicacion-academica.yml"]["jobs"]["confirmar"].__setitem__("environment", "registro"))
        self.assertTrue(any("sin una puerta" in m for m in malos), malos)

    def test_puerta_con_secretos(self):
        def f(d):
            d["p70-archivo.yml"]["jobs"]["confirmar_poda"]["env"] = {"X": "${{ secrets.R2_ACCESS_KEY_ID }}"}
        malos = self.mutar(f)
        self.assertTrue(any("solo vale para un job puerta" in m for m in malos), malos)

    def test_puerta_con_permisos(self):
        malos = self.mutar(lambda d: d["p40-publicacion.yml"]["jobs"]["confirmar"].__setitem__("permissions", {"contents": "write"}))
        self.assertTrue(any("solo vale para un job puerta" in m for m in malos), malos)

    def test_if_que_no_exige_el_exito_de_la_puerta(self):
        malos = self.mutar(lambda d: d["p50-publicacion-academica.yml"]["jobs"]["zenodo"].__setitem__("if", "${{ !cancelled() }}"))
        self.assertTrue(any("zenodo" in m and "su `if` no exige" in m for m in malos), malos)

    def test_job_nuevo_con_poda_sin_puerta(self):
        def f(d):
            d["p70-archivo.yml"]["jobs"]["otra_poda"] = {"runs-on": "ubuntu-24.04", "permissions": {"contents": "read"},
                                                          "steps": [{"run": "python3 herramientas/podar_r2.py --ejecutar"}]}
        malos = self.mutar(f)
        self.assertTrue(any("otra_poda" in m and "sin una puerta" in m for m in malos), malos)

    def test_irreversible_solo_en_puertas(self):
        def f(d):
            d["p90-automatico.yml"]["jobs"]["catalogo"]["environment"] = "irreversible"
        malos = self.mutar(f)
        self.assertTrue(any("p90-automatico.yml:catalogo" in m for m in malos), malos)

    def test_job_irreversible_sin_permisos_propios(self):
        malos = self.mutar(lambda d: d["p70-archivo.yml"]["jobs"]["podar"].pop("permissions"))
        self.assertTrue(any("podar" in m and "permisos por job" in m for m in malos), malos)

    def test_borrado_de_r2_con_aws_cli_sin_puerta(self):
        def f(d):
            d["p90-automatico.yml"]["jobs"]["catalogo"]["steps"].append({"run": "aws s3 rm s3://bucket/ --recursive"})
        malos = self.mutar(f)
        self.assertTrue(any("p90-automatico.yml:catalogo" in m and "borrado en R2" in m for m in malos), malos)


if __name__ == "__main__":
    unittest.main()
