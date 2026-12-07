"""T-698 (P20 1.0.12): deshace en memoria la vista de campaña de la puerta de generación, para las equivalencias.

En «Validar puerta efectiva antes de Formación inicial» (resolver_interfaz) quita las claves de `env` de T-698 (CAMPANA y
R2) y devuelve el `run` a su forma de 1.0.11 (sin la vista: catálogo, contrato y evidencia de main). Solo se deshace si
el texto es exactamente el de T-698.
"""
from __future__ import annotations

import copy

PUERTA = "Validar puerta efectiva antes de Formación inicial"
ENV = ("CAMPANA", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_DEFAULT_REGION", "R2_ACCOUNT_ID", "R2_BUCKET")
VISTA = (
    "# T-698: en campaña, la puerta lee el estado de ESTA campaña: main + capturas del territorio hasta P24 (orden 20),\n"
    "# en una carpeta aparte. P11 rematerializa el contrato y P24 lo habilita en el ensayo, que solo llega a main en el\n"
    "# cierre; leer main mezclaba una habilitación anterior con la evidencia de este run (P00 47049380663).\n"
    "VISTA_CAMPANA=''\n"
    'if [[ -n "${CAMPANA:-}" ]]; then\n'
    '  VISTA_CAMPANA="$RUNNER_TEMP/ddd-vista-campana-$TERRITORY_ID"\n'
    '  tocadas="$(python3 motor/herramientas/campana_registro.py vista --almacen "${ALMACEN:-r2}" --campana "$CAMPANA" \\\n'
    '    --territorio "$TERRITORY_ID" --antes 21 --destino "$VISTA_CAMPANA")"\n'
    "  # Sin capturas de este territorio no hay estado de campaña: leer main sería el fallo que se arregla.\n"
    '  [[ "$tocadas" != "[]" ]] || { echo "::error::P20_VISTA_CAMPANA_VACIA: la campaña $CAMPANA no tiene capturas de '
    '$TERRITORY_ID anteriores a P24 incluido (orden <21); la puerta no lee main."; exit 26; }\n'
    "fi\n"
    "export VISTA_CAMPANA\n"
)
SUSTITUCIONES = (
    (VISTA, ""),
    ("from herramientas.campana_registro import ruta_en_vista\n", ""),
    ('vista = env.get("VISTA_CAMPANA", "")\n'
     'catalog = yaml.safe_load(ruta_en_vista(root, vista, "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8")) or {}\n',
     'catalog = yaml.safe_load((root / "motor/configuracion/catalogo_preparacion.yaml").read_text(encoding="utf-8")) or {}\n'),
    ('evidence = json.loads(ruta_en_vista(root, vista, evidence_path).read_text(encoding="utf-8"))\n'
     'contract_path = state.get("contract_path")\n',
     'evidence = json.loads((root / evidence_path).read_text(encoding="utf-8"))\n'),
    ('contract_path=str(ruta_en_vista(root, vista, contract_path).resolve()) if contract_path else contract_path,\n',
     'contract_path=state.get("contract_path"),\n'),
)


def deshacer(nombre, doc):
    if not str(nombre).startswith("p20-distritos"):
        return doc
    d = copy.deepcopy(doc)
    job = (d.get("jobs") or {}).get("resolver_interfaz") or {}
    for s in job.get("steps") or []:
        if s.get("name") != PUERTA or "VISTA_CAMPANA" not in str(s.get("run", "")):
            continue
        run = s["run"]
        for viejo, nuevo in SUSTITUCIONES:
            if viejo in run:
                run = run.replace(viejo, nuevo, 1)
            else:  # sangrado del heredoc de Python: 10 espacios en el YAML, ninguno tras cargarlo
                raise AssertionError(f"T-698: texto no encontrado en la puerta: {viejo[:60]!r}")
        s["run"] = run
        for k in ENV:
            (s.get("env") or {}).pop(k, None)
    return d
