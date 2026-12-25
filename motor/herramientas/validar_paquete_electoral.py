#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from datetime import date, datetime
from pathlib import Path
import sys

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "motor") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "motor"))


from ddd_core.electoral_contract import (
    STRUCTURAL_PROVENANCE_SCHEMA,
    SUPPORTED_ADAPTERS,
    validate_structural_provenance_document,
)
from herramientas.preparar_fuente_electoral import (
    _validate_raw_sources_against_structural,
)
import sys as _sys_t220  # noqa: E402
from pathlib import Path as _Path_t220  # noqa: E402
if str(_Path_t220(__file__).resolve().parents[1]) not in _sys_t220.path:
    _sys_t220.path.insert(0, str(_Path_t220(__file__).resolve().parents[1]))
from ddd_core.territorio_ids import mismo_territorio, ruta_existente  # noqa: E402  (T-220: id viejo o nuevo)
from herramientas.rutas_logicas import raiz_motor  # T-754: los datos guardan rutas relativas a motor/


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _static_election_identity_mode(contract: dict, manifest: dict) -> str:
    contract_id = str(contract.get("election_id") or "")
    contract_date = str(contract.get("election_date") or "")
    package_id = str(manifest.get("election_id") or "")
    package_date = str(manifest.get("election_date") or "")
    if not contract_id or not contract_date or not package_id or not package_date:
        raise ValueError("identidad electoral incompleta entre contrato estático y paquete")
    if contract_date != package_date:
        raise ValueError("election_date del contrato electoral estático no coincide con el paquete")
    if contract_id == package_id:
        return "exact"
    if contract_id == f"{package_id}-{package_date}":
        return "legacy_date_suffix_alias"
    raise ValueError("election_id del contrato electoral estático no coincide con el paquete")


def _validate_selected_source(package: Path, manifest: dict) -> tuple[dict, Path, str]:
    selected = manifest.get("selected_source") or {}
    source = package / str(selected.get("path") or "")
    if not source.is_file():
        raise ValueError("fuente electoral ausente del paquete")
    actual = sha256(source).lower()
    declared = str(selected.get("sha256") or "").lower()
    if not declared or actual != declared:
        raise ValueError("hash interno del paquete electoral no coincide")
    if source.stat().st_size != int(selected.get("bytes") or -1):
        raise ValueError("tamaño interno del paquete electoral no coincide")
    return selected, source, actual


def _hex64(value: object) -> bool:
    text = str(value or "").lower()
    return len(text) == 64 and all(ch in "0123456789abcdef" for ch in text)


# ---------------------------------------------------------------------------------------------------------------------
# M-A1-10 (auditoría 18-12): el esquema del contrato electoral, aplicado. Validador mínimo SIN dependencias nuevas
# (`jsonschema` no está en los locks): interpreta las palabras clave que usa `contrato_electoral.schema.json` y FALLA
# CERRADO ante una que no conoce (un esquema ampliado con `enum` o `$ref` no se ignora en silencio). Además de lo que dice el
# esquema, aplica las reglas que la cadena real ya exige a cada fuente (`ddd_core.electoral_contract.load_election_contract`:
# adaptador soportado, ruta y sha256 de 64 hex), de modo que no rechaza nada que hoy admita la cadena real.
# ---------------------------------------------------------------------------------------------------------------------
ESQUEMA_CONTRATO = "configuracion/esquemas/contrato_electoral.schema.json"  # relativa a motor/ (D-295)
SCHEMA_PAQUETE = "ddd-electoral-package/1.0"
DECISIONES_PAQUETE = {"REUSE", "ACQUIRE"}
CONTRATOS_INFOELECTORAL = "configuracion/contratos_infoelectoral.yaml"  # relativa a motor/
_ANOTACIONES_ESQUEMA = {"$schema", "$id", "$comment", "title", "description", "examples", "default"}
_PALABRAS_ESQUEMA = {"type", "const", "enum", "required", "properties", "additionalProperties", "items", "minItems",
                     "uniqueItems", "minLength", "pattern", "minProperties", "oneOf", "allOf", "if", "then", "else", "format"}
_FECHA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _es_fecha_iso(valor: object) -> bool:
    if not isinstance(valor, str) or not _FECHA_ISO.match(valor):
        return False
    try:
        date.fromisoformat(valor)
    except ValueError:
        return False
    return True


def _es_tipo(valor: object, tipo: str) -> bool:
    if tipo == "object":
        return isinstance(valor, dict)
    if tipo == "array":
        return isinstance(valor, list)
    if tipo == "string":
        return isinstance(valor, str)
    if tipo == "boolean":
        return isinstance(valor, bool)
    if tipo == "null":
        return valor is None
    if tipo == "integer":
        return (isinstance(valor, int) and not isinstance(valor, bool)) or (isinstance(valor, float) and valor.is_integer())
    if tipo == "number":
        return isinstance(valor, (int, float)) and not isinstance(valor, bool)
    raise ValueError(f"tipo de esquema no soportado: {tipo!r}")


def _igual(a: object, b: object) -> bool:
    """Igualdad de JSON: `true` no es `1` (en Python `True == 1`)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_igual(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_igual(a[k], b[k]) for k in a)
    return type(a) is type(b) and a == b


def validar_con_esquema(instancia: object, esquema: object, ruta: str = "$") -> list[str]:
    """Errores de `instancia` frente a `esquema` (subconjunto de JSON Schema 2020-12 que usa el contrato electoral)."""
    if esquema is True or esquema == {}:
        return []
    if esquema is False:
        return [f"{ruta}: no admitido por el esquema"]
    if not isinstance(esquema, dict):
        return [f"{ruta}: el esquema no es un objeto"]
    errores: list[str] = []
    for clave in esquema:
        if clave not in _ANOTACIONES_ESQUEMA and clave not in _PALABRAS_ESQUEMA:
            errores.append(f"{ruta}: el esquema usa «{clave}», que este validador no aplica (falla cerrado)")
    if "type" in esquema:
        tipos = esquema["type"] if isinstance(esquema["type"], list) else [esquema["type"]]
        if not any(_es_tipo(instancia, t) for t in tipos):
            errores.append(f"{ruta}: debe ser de tipo {'/'.join(map(str, tipos))}")
    if "const" in esquema and not _igual(instancia, esquema["const"]):
        errores.append(f"{ruta}: debe ser {json.dumps(esquema['const'], ensure_ascii=False)}")
    if "enum" in esquema and not any(_igual(instancia, v) for v in esquema["enum"]):
        errores.append(f"{ruta}: debe ser uno de {json.dumps(esquema['enum'], ensure_ascii=False)}")
    if isinstance(instancia, str):
        if "minLength" in esquema and len(instancia) < esquema["minLength"]:
            errores.append(f"{ruta}: debe tener al menos {esquema['minLength']} caracteres")
        if "pattern" in esquema and not re.search(esquema["pattern"], instancia):
            errores.append(f"{ruta}: no cumple el patrón {esquema['pattern']}")
        if "format" in esquema:
            if esquema["format"] != "date":
                errores.append(f"{ruta}: el esquema usa el formato «{esquema['format']}», que este validador no aplica (falla cerrado)")
            elif not _es_fecha_iso(instancia):
                errores.append(f"{ruta}: debe ser una fecha AAAA-MM-DD")
    if isinstance(instancia, dict):
        for clave in esquema.get("required", []):
            if clave not in instancia:
                errores.append(f"{ruta}: falta «{clave}»")
        if "minProperties" in esquema and len(instancia) < esquema["minProperties"]:
            errores.append(f"{ruta}: debe tener al menos {esquema['minProperties']} propiedades")
        propiedades = esquema.get("properties", {})
        for clave, sub in propiedades.items():
            if clave in instancia:
                errores += validar_con_esquema(instancia[clave], sub, f"{ruta}.{clave}")
        if "additionalProperties" in esquema:
            for clave in instancia:
                if clave not in propiedades:
                    errores += validar_con_esquema(instancia[clave], esquema["additionalProperties"], f"{ruta}.{clave}")
    if isinstance(instancia, list):
        if "minItems" in esquema and len(instancia) < esquema["minItems"]:
            errores.append(f"{ruta}: debe tener al menos {esquema['minItems']} elementos")
        if esquema.get("uniqueItems"):
            vistos = [json.dumps(x, sort_keys=True, ensure_ascii=False) for x in instancia]
            if len(set(vistos)) != len(vistos):
                errores.append(f"{ruta}: tiene elementos repetidos")
        if "items" in esquema:
            for i, elemento in enumerate(instancia):
                errores += validar_con_esquema(elemento, esquema["items"], f"{ruta}[{i}]")
    if "oneOf" in esquema:
        cumplen = sum(1 for sub in esquema["oneOf"] if not validar_con_esquema(instancia, sub, ruta))
        if cumplen != 1:
            errores.append(f"{ruta}: debe cumplir exactamente una de las alternativas del esquema (cumple {cumplen})")
    for sub in esquema.get("allOf", []):
        errores += validar_con_esquema(instancia, sub, ruta)
    if "if" in esquema:
        rama = "then" if not validar_con_esquema(instancia, esquema["if"], ruta) else "else"
        if rama in esquema:
            errores += validar_con_esquema(instancia, esquema[rama], ruta)
    return errores


def cargar_esquema_contrato(root: Path | None = None) -> dict:
    """El esquema versionado con el código (por defecto el de este repositorio, no el de la raíz de datos)."""
    return json.loads((raiz_motor(root or REPO_ROOT) / ESQUEMA_CONTRATO).read_text(encoding="utf-8"))


def errores_contrato_electoral(contrato: object, *, esquema: dict | None = None) -> list[str]:
    """Errores de un contrato `ddd-election`: el esquema, más adaptador soportado, ruta y sha256 de cada fuente y del diccionario."""
    errores = validar_con_esquema(contrato, esquema if esquema is not None else cargar_esquema_contrato())
    if not isinstance(contrato, dict):
        return errores
    fuentes = contrato.get("sources")
    for i, fuente in enumerate(fuentes if isinstance(fuentes, list) else []):
        contexto = f"$.sources[{i}]"
        if not isinstance(fuente, dict):
            continue  # ya lo dijo el esquema
        adaptador = fuente.get("adapter")
        tipo = adaptador.get("kind") if isinstance(adaptador, dict) else None
        if not isinstance(adaptador, dict):
            errores.append(f"{contexto}: falta adapter")
        elif tipo not in SUPPORTED_ADAPTERS:
            errores.append(f"{contexto}.adapter.kind {tipo!r} desconocido (admitidos: {', '.join(sorted(SUPPORTED_ADAPTERS))})")
        if not str(fuente.get("path") or "").strip():
            errores.append(f"{contexto}: falta path")
        if not _hex64(fuente.get("sha256")):
            errores.append(f"{contexto}: falta sha256 o no son 64 hexadecimales")
    diccionario = contrato.get("party_dictionary")
    if isinstance(diccionario, dict):
        if not str(diccionario.get("path") or "").strip():
            errores.append("$.party_dictionary: falta path")
        if not _hex64(diccionario.get("sha256")):
            errores.append("$.party_dictionary: falta sha256 o no son 64 hexadecimales")
    return errores


def errores_manifiesto_paquete(manifiesto: object) -> list[str]:
    """Errores del manifiesto `ddd-electoral-package/1.0` (lo común a todos los productores; el resto es opcional)."""
    if not isinstance(manifiesto, dict):
        return ["$: el manifiesto debe ser un objeto"]
    errores: list[str] = []
    if manifiesto.get("schema") != SCHEMA_PAQUETE:
        errores.append(f"$.schema debe ser {SCHEMA_PAQUETE}")
    if manifiesto.get("decision") not in DECISIONES_PAQUETE:
        errores.append(f"$.decision debe ser una de {', '.join(sorted(DECISIONES_PAQUETE))}")
    for clave in ("territory_id", "edition"):
        valor = manifiesto.get(clave)
        if isinstance(valor, bool) or not isinstance(valor, (str, int)) or not str(valor).strip():
            errores.append(f"$.{clave} ausente o vacío")
    seleccion = manifiesto.get("selected_source")
    if not isinstance(seleccion, dict):
        errores.append("$.selected_source ausente o no es un objeto")
    else:
        if not str(seleccion.get("path") or "").strip():
            errores.append("$.selected_source.path ausente")
        if not _hex64(seleccion.get("sha256")):
            errores.append("$.selected_source.sha256 ausente o no son 64 hexadecimales")
        tamano = seleccion.get("bytes")
        if isinstance(tamano, bool) or not isinstance(tamano, int) or tamano < 0:
            errores.append("$.selected_source.bytes debe ser un entero no negativo")
    if "source_sha256" in manifiesto and not _hex64(manifiesto["source_sha256"]):
        errores.append("$.source_sha256 no son 64 hexadecimales")
    if "election_date" in manifiesto and not _es_fecha_iso(manifiesto["election_date"]):
        errores.append("$.election_date debe ser una fecha AAAA-MM-DD")
    return errores


def errores_contratos_infoelectoral(documento: object) -> list[str]:
    """Errores de `contratos_infoelectoral.yaml` (`ddd-infoelectoral-contracts/1.0`), con las mismas exigencias que `fuente_infoelectoral_mesas.resolve`."""
    from herramientas.fuente_infoelectoral_mesas import FORMATO_CSV_LARIOJA, SCHEMA

    if not isinstance(documento, dict):
        return ["$: el documento debe ser un objeto"]
    errores: list[str] = []
    if documento.get("schema") != SCHEMA:
        errores.append(f"$.schema debe ser {SCHEMA}")
    contratos = documento.get("contracts")
    if not isinstance(contratos, dict) or not contratos:
        return errores + ["$.contracts debe ser un objeto con al menos un contrato"]
    comunes = {"territory_id", "election_date", "publisher", "source_url", "source_sha256", "province", "expected"}
    requeridos = {"": comunes | {"election_prefix", "files"},
                  FORMATO_CSV_LARIOJA: comunes | {"anio_electoral", "official_totals"}}
    for id_eleccion, fila in contratos.items():
        contexto = f"$.contracts.{id_eleccion}"
        if not isinstance(fila, dict):
            errores.append(f"{contexto}: debe ser un objeto")
            continue
        formato = str(fila.get("formato") or "")
        if formato not in requeridos:
            errores.append(f"{contexto}.formato {formato!r} desconocido (admitidos: zip por defecto y {FORMATO_CSV_LARIOJA})")
            continue
        faltan = sorted(requeridos[formato] - set(fila))
        if faltan:
            errores.append(f"{contexto}: incompleto, faltan {faltan}")
        if "source_sha256" in fila and not _hex64(fila["source_sha256"]):
            errores.append(f"{contexto}.source_sha256 no son 64 hexadecimales")
        if "election_date" in fila and not _es_fecha_iso(fila["election_date"]):
            errores.append(f"{contexto}.election_date debe ser una fecha AAAA-MM-DD")
        if "source_url" in fila and not str(fila["source_url"] or "").strip():
            errores.append(f"{contexto}.source_url vacío")
        if "source_bytes" in fila and (isinstance(fila["source_bytes"], bool) or not isinstance(fila["source_bytes"], int) or fila["source_bytes"] <= 0):
            errores.append(f"{contexto}.source_bytes debe ser un entero positivo")
        if "expected" in fila and (not isinstance(fila["expected"], dict) or not fila["expected"]):
            errores.append(f"{contexto}.expected debe ser un objeto no vacío")
        if "files" in fila and (not isinstance(fila["files"], dict) or not {"mesas", "candidaturas_mesa", "candidaturas"} <= set(fila["files"])):
            errores.append(f"{contexto}.files debe nombrar mesas, candidaturas_mesa y candidaturas")
    return errores


def contratos_electorales_territoriales(root: Path) -> list[Path]:
    """Contratos `ddd-election` de los territorios vigentes: los que citan `modulo_07….election_contract` en `motor/territorios/*/config/*.yaml`."""
    base = raiz_motor(root)
    rutas: list[Path] = []
    for config in sorted((base / "territorios").glob("*/config/*.yaml")):
        texto = config.read_text(encoding="utf-8")
        if "election_contract" not in texto:
            continue
        modulo = ((yaml.safe_load(texto) or {}).get("modulos") or {}).get("modulo_07_agregar_resultados_electorales") or {}
        if modulo.get("election_contract"):
            rutas.append(ruta_existente(base, str(modulo["election_contract"])))
    return rutas


def validar_contratos_vigentes(root: Path) -> dict:
    """Valida los contratos electorales de los territorios vigentes y los contratos Infoelectoral; cuenta lo que valida."""
    root = Path(root).resolve()
    esquema = cargar_esquema_contrato(root)
    electorales = []
    for ruta in contratos_electorales_territoriales(root):
        try:
            errores = errores_contrato_electoral(json.loads(ruta.read_text(encoding="utf-8")), esquema=esquema)
        except (OSError, ValueError) as exc:
            errores = [f"ilegible: {exc}"]
        try:
            nombre = ruta.relative_to(root).as_posix()
        except ValueError:
            nombre = str(ruta)
        electorales.append({"contrato": nombre, "errores": errores})
    documento = yaml.safe_load((raiz_motor(root) / CONTRATOS_INFOELECTORAL).read_text(encoding="utf-8"))
    errores_infoelectoral = errores_contratos_infoelectoral(documento)
    total_infoelectoral = len((documento or {}).get("contracts") or {})
    fallos = [e for e in electorales if e["errores"]]
    return {
        "schema": "ddd-contratos-electorales-validacion/1.0",
        "decision": "BLOCK" if fallos or errores_infoelectoral else "OK",
        "contratos_electorales": {"total": len(electorales), "con_errores": len(fallos), "detalle": electorales},
        "contratos_infoelectoral": {"total": total_infoelectoral, "errores": errores_infoelectoral},
    }


def _aware_timestamp(value: object, *, label: str) -> datetime:
    text = str(value or "").strip()
    try:
        instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"ELECCIONESDB_RETRIEVED_AT_BLOCK: {label} ausente o inválido") from exc
    if instant.tzinfo is None:
        raise ValueError(f"ELECCIONESDB_RETRIEVED_AT_BLOCK: {label} debe incluir zona horaria")
    return instant


def _verified_eleccionesdb_retrieved_at(
    manifest: dict,
    source: dict,
    *,
    root: Path,
) -> tuple[str, dict]:
    """Resolve legacy retrieved_at only from durable upstream artifact evidence."""
    if str(manifest.get("adapter") or "") != "eleccionesdb_sqlite/1.0":
        raise ValueError("contrato electoral embebido sin retrieved_at")
    if str(manifest.get("source_status") or "") != "VERIFIED_SOURCE_CHAIN":
        raise ValueError("ELECCIONESDB_RETRIEVED_AT_BLOCK: cadena de procedencia no está verificada")

    snapshot = str(manifest.get("snapshot_sha256") or "").lower()
    upstream = source.get("upstream_snapshot") or {}
    if not _hex64(snapshot) or str(upstream.get("snapshot_sha256") or "").lower() != snapshot:
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: snapshot SHA-256 no acredita la procedencia"
        )
    provenance = upstream.get("provenance") or manifest.get("provenance") or []
    if not isinstance(provenance, list) or not any(
        isinstance(row, dict) and (str(row.get("url") or "").strip() or str(row.get("fuente") or "").strip())
        for row in provenance
    ):
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: procedencia upstream verificable ausente"
        )

    registry_path = raiz_motor(root) / "configuracion/procedencia_eleccionesdb_legacy.json"
    if not registry_path.is_file():
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: evidencia temporal legacy durable ausente"
        )
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    if registry.get("schema") != "ddd-eleccionesdb-legacy-provenance/1.0":
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: schema de procedencia legacy inválido"
        )
    entry = (registry.get("snapshots") or {}).get(snapshot)
    if not isinstance(entry, dict):
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: snapshot legacy sin procedencia temporal acreditada"
        )
    if str(entry.get("rule") or "") != "retrieved_at_equals_upstream_artifact_created_at":
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: regla temporal legacy no reconocida"
        )

    retrieved_at = str(entry.get("retrieved_at") or "").strip()
    retrieved_instant = _aware_timestamp(retrieved_at, label="retrieved_at legacy")
    upstream_artifact = entry.get("upstream_artifact") or {}
    upstream_created_at = str(upstream_artifact.get("created_at") or "").strip()
    upstream_instant = _aware_timestamp(
        upstream_created_at,
        label="created_at del artefacto upstream",
    )
    if retrieved_instant != upstream_instant:
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: retrieved_at no coincide con created_at upstream"
        )
    if (
        str(upstream_artifact.get("repository") or "") != "hmeleiro/eleccionesdb-etl"
        or str(upstream_artifact.get("name") or "") != "eleccionesdb-descargas"
        or int(upstream_artifact.get("artifact_id") or 0) <= 0
        or not _hex64(upstream_artifact.get("extracted_sqlite_sha256"))
    ):
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: identidad o digest del artefacto upstream inválidos"
        )

    snapshot_artifact = entry.get("snapshot_artifact") or {}
    if (
        str(snapshot_artifact.get("repository") or "") != "jfmurciego/DiputadodeDistrito"
        or str(snapshot_artifact.get("name") or "") != "ddd-eleccionesdb-snapshot"
        or int(snapshot_artifact.get("producer_run_id") or 0) <= 0
        or int(snapshot_artifact.get("artifact_id") or 0) <= 0
        or str(snapshot_artifact.get("snapshot_sha256") or "").lower() != snapshot
        or not _hex64(snapshot_artifact.get("artifact_sha256"))
    ):
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: identidad o digest del snapshot durable inválidos"
        )
    snapshot_created_at = str(snapshot_artifact.get("created_at") or "").strip()
    snapshot_instant = _aware_timestamp(
        snapshot_created_at,
        label="created_at del snapshot durable",
    )
    if snapshot_instant < upstream_instant:
        raise ValueError(
            "ELECCIONESDB_RETRIEVED_AT_BLOCK: snapshot durable anterior al artefacto upstream"
        )

    return retrieved_at, {
        "mode": "verified_legacy_snapshot_registry",
        "rule": "retrieved_at_equals_upstream_artifact_created_at",
        "snapshot_sha256": snapshot,
        "upstream_artifact": {
            "repository": upstream_artifact["repository"],
            "name": upstream_artifact["name"],
            "artifact_id": int(upstream_artifact["artifact_id"]),
            "created_at": upstream_created_at,
            "extracted_sqlite_sha256": str(
                upstream_artifact["extracted_sqlite_sha256"]
            ).lower(),
        },
        "snapshot_artifact": {
            "producer_run_id": int(snapshot_artifact["producer_run_id"]),
            "artifact_id": int(snapshot_artifact["artifact_id"]),
            "created_at": snapshot_created_at,
            "artifact_sha256": str(snapshot_artifact["artifact_sha256"]).lower(),
        },
    }


def _load_package_structural_provenance(
    *,
    package: Path,
    manifest: dict,
    source_hash: str,
    adapter: dict,
) -> tuple[Path, str, dict] | None:
    manifest_decl = manifest.get("structural_provenance")
    adapter_decl = adapter.get("structural_provenance")
    if manifest_decl is None and adapter_decl is None:
        return None
    if not isinstance(manifest_decl, dict) or not isinstance(adapter_decl, dict):
        raise ValueError(
            "paquete y contrato deben declarar conjuntamente "
            "structural_provenance"
        )
    manifest_path = str(manifest_decl.get("path") or "").strip()
    adapter_path = str(adapter_decl.get("path") or "").strip()
    manifest_sha = str(manifest_decl.get("sha256") or "").lower()
    adapter_sha = str(adapter_decl.get("sha256") or "").lower()
    embedded = manifest.get("embedded_contract") or {}
    embedded_path = str(
        embedded.get("structural_provenance") or ""
    ).strip()
    embedded_sha = str(
        embedded.get("structural_provenance_sha256") or ""
    ).lower()
    if (
        not manifest_path
        or manifest_path != adapter_path
        or manifest_path != embedded_path
        or not _hex64(manifest_sha)
        or manifest_sha != adapter_sha
        or manifest_sha != embedded_sha
        or str(
            manifest_decl.get("merged_source_sha256") or ""
        ).lower() != source_hash
    ):
        raise ValueError(
            "declaración estructural del paquete no coincide con contrato"
        )
    sidecar = package / manifest_path
    if not sidecar.is_file() or sha256(sidecar).lower() != manifest_sha:
        raise ValueError(
            "procedencia estructural embebida ausente o alterada"
        )
    document = json.loads(sidecar.read_text(encoding="utf-8"))
    validate_structural_provenance_document(
        document,
        context="procedencia estructural del paquete",
        expected_source_sha256=source_hash,
    )
    raw_embedded = manifest_decl.get("raw_sources_embedded")
    if not isinstance(raw_embedded, bool):
        raise ValueError(
            "structural_provenance.raw_sources_embedded debe ser booleano"
        )
    raw_sources = manifest.get("raw_sources") or []
    if raw_embedded:
        _validate_raw_sources_against_structural(
            package=package,
            raw_sources=raw_sources,
            document=document,
            context="paquete electoral validado",
            required=True,
        )
    elif raw_sources:
        raise ValueError(
            "raw_sources presentes pero raw_sources_embedded=false"
        )
    return sidecar, manifest_sha, document


def _validate_static_structural_provenance(
    *,
    root: Path,
    package: Path,
    manifest: dict,
    source_hash: str,
    adapter: dict,
) -> str | None:
    contract_decl = adapter.get("structural_provenance")
    if contract_decl is None:
        if manifest.get("structural_provenance") is not None:
            raise ValueError(
                "paquete declara procedencia estructural ausente "
                "del contrato estático"
            )
        return None
    if not isinstance(contract_decl, dict):
        raise ValueError("structural_provenance contractual inválido")
    path_raw = str(contract_decl.get("path") or "").strip()
    expected = str(contract_decl.get("sha256") or "").lower()
    if not path_raw or not _hex64(expected):
        raise ValueError("structural_provenance contractual incompleto")
    sidecar = ruta_existente(raiz_motor(root), path_raw)
    if not sidecar.is_file() or sha256(sidecar).lower() != expected:
        raise ValueError("sidecar estructural contractual ausente o alterado")
    document = json.loads(sidecar.read_text(encoding="utf-8"))
    validate_structural_provenance_document(
        document,
        context="procedencia estructural contractual",
        expected_source_sha256=source_hash,
    )
    packaged = manifest.get("structural_provenance")
    if packaged is None:
        return expected
    if not isinstance(packaged, dict):
        raise ValueError(
            "procedencia estructural del paquete estático inválida"
        )
    package_path = str(packaged.get("path") or "").strip()
    package_sha = str(packaged.get("sha256") or "").lower()
    package_sidecar = package / package_path
    if (
        not package_path
        or package_sha != expected
        or str(
            packaged.get("merged_source_sha256") or ""
        ).lower() != source_hash
        or not package_sidecar.is_file()
        or sha256(package_sidecar).lower() != package_sha
    ):
        raise ValueError(
            "sidecar estructural del paquete no coincide "
            "con el contrato estático"
        )
    packaged_document = json.loads(
        package_sidecar.read_text(encoding="utf-8")
    )
    validate_structural_provenance_document(
        packaged_document,
        context="procedencia estructural empaquetada",
        expected_source_sha256=source_hash,
    )
    raw_embedded = packaged.get("raw_sources_embedded")
    if not isinstance(raw_embedded, bool):
        raise ValueError(
            "structural_provenance.raw_sources_embedded debe ser booleano"
        )
    raw_sources = manifest.get("raw_sources") or []
    if raw_embedded:
        _validate_raw_sources_against_structural(
            package=package,
            raw_sources=raw_sources,
            document=packaged_document,
            context="paquete electoral estático",
            required=True,
        )
    elif raw_sources:
        raise ValueError(
            "raw_sources presentes pero raw_sources_embedded=false"
        )
    return expected


def _materialize_embedded_contract(
    *,
    package: Path,
    manifest: dict,
    root: Path,
    territory_id: str,
    edition: str,
    source: Path,
    source_hash: str,
    materialize: bool,
) -> dict:
    embedded = manifest.get("embedded_contract") or {}
    contract_rel = str(embedded.get("election_contract") or "")
    dictionary_rel = str(embedded.get("party_dictionary") or "")
    if not contract_rel or not dictionary_rel:
        raise ValueError("paquete sin contrato electoral embebido completo")
    contract_src = package / contract_rel
    dictionary_src = package / dictionary_rel
    if not contract_src.is_file() or not dictionary_src.is_file():
        raise ValueError("contrato o diccionario electoral embebido ausente")
    expected_contract_hash = str(embedded.get("contract_sha256") or "").lower()
    expected_dictionary_hash = str(embedded.get("party_dictionary_sha256") or "").lower()
    if not expected_contract_hash or sha256(contract_src).lower() != expected_contract_hash:
        raise ValueError("hash del contrato electoral embebido no coincide")
    if not expected_dictionary_hash or sha256(dictionary_src).lower() != expected_dictionary_hash:
        raise ValueError("hash del diccionario electoral embebido no coincide")

    contract = json.loads(contract_src.read_text(encoding="utf-8"))
    if contract.get("schema_family") != "ddd-election" or contract.get("schema_version") != "1.0.0":
        raise ValueError("contrato electoral embebido con schema inválido")
    if not mismo_territorio(str(contract.get("territory_id") or ""), str(territory_id)):
        raise ValueError("contrato electoral embebido pertenece a otro territorio")
    if str(contract.get("election_id") or "") != str(manifest.get("election_id") or ""):
        raise ValueError("election_id del contrato electoral embebido no coincide con el paquete")
    if str(contract.get("election_date") or "") != str(manifest.get("election_date") or ""):
        raise ValueError("election_date del contrato electoral embebido no coincide con el paquete")
    sources = contract.get("sources") or []
    if len(sources) != 1 or str(sources[0].get("sha256") or "").lower() != source_hash:
        raise ValueError("contrato electoral embebido no referencia la fuente congelada")
    problemas = errores_contrato_electoral(contract)  # M-A1-10: el esquema, antes de escribir nada
    if problemas:
        raise ValueError("contrato electoral embebido incumple el esquema: " + "; ".join(problemas))

    runtime_rel = Path(".ddd-electoral-runtime") / territory_id / str(edition)
    runtime_dir = ruta_existente(raiz_motor(root), runtime_rel)
    runtime_contract = runtime_dir / "election_contract.json"
    runtime_dictionary = runtime_dir / "party_dictionary.json"
    runtime_source = runtime_dir / "data" / source.name
    runtime_structural = (
        runtime_dir / "evidence" / "structural_provenance.json"
    )

    runtime_source_contract = dict(sources[0])
    runtime_adapter = dict(runtime_source_contract.get("adapter") or {})
    structural = _load_package_structural_provenance(
        package=package,
        manifest=manifest,
        source_hash=source_hash,
        adapter=runtime_adapter,
    )
    if (
        str(manifest.get("adapter") or "") == "eleccionesdb_sqlite/1.0"
        and not str(runtime_source_contract.get("retrieved_at") or "").strip()
    ):
        retrieved_at, provenance = _verified_eleccionesdb_retrieved_at(
            manifest,
            runtime_source_contract,
            root=root,
        )
        runtime_source_contract["retrieved_at"] = retrieved_at
        runtime_source_contract["retrieved_at_provenance"] = provenance

    if materialize:
        runtime_source.parent.mkdir(parents=True, exist_ok=True)
        runtime_dictionary.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, runtime_source)
        shutil.copy2(dictionary_src, runtime_dictionary)
        if structural is not None:
            structural_src, structural_sha, _ = structural
            runtime_structural.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(structural_src, runtime_structural)
            if sha256(runtime_structural).lower() != structural_sha:
                raise ValueError(
                    "materialización alteró la procedencia estructural"
                )
            runtime_adapter["structural_provenance"] = {
                "path": runtime_structural.relative_to(root).as_posix(),
                "sha256": structural_sha,
            }
            runtime_source_contract["adapter"] = runtime_adapter
        runtime_contract_payload = dict(contract)
        runtime_contract_payload["sources"] = [runtime_source_contract]
        runtime_source_contract["path"] = runtime_source.relative_to(root).as_posix()
        runtime_contract_payload["party_dictionary"] = dict(contract.get("party_dictionary") or {})
        runtime_contract_payload["party_dictionary"]["path"] = runtime_dictionary.relative_to(root).as_posix()
        runtime_contract_payload["party_dictionary"]["sha256"] = sha256(runtime_dictionary)
        runtime_contract.write_text(
            json.dumps(runtime_contract_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        if sha256(runtime_source).lower() != source_hash:
            raise ValueError("materialización electoral alteró el hash")

    return {
        "mode": "embedded_runtime_contract",
        "runtime_contract_path": runtime_contract.relative_to(root).as_posix(),
        "contract_sha256": expected_contract_hash,
        "party_dictionary_sha256": expected_dictionary_hash,
        "structural_provenance_sha256": (
            structural[1] if structural is not None else None
        ),
        "election_identity_mode": "exact",
        "contract_election_id": contract.get("election_id"),
        "package_election_id": manifest.get("election_id"),
    }


def validate_package(
    *,
    package: Path,
    params: Path,
    territory_id: str,
    edition: str,
    root: Path,
    materialize: bool = False,
    esquema_estricto: bool = False,
) -> dict:
    """`esquema_estricto` (M-A1-10): aplica además el esquema a un contrato ESTÁTICO (la línea de órdenes lo pone siempre). El contrato
    embebido, que escribe un adaptador, y el manifiesto se comprueban siempre."""
    root = root.resolve()
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != "ddd-electoral-package/1.0":
        raise ValueError("schema electoral package inválido")
    if manifest.get("decision") not in {"REUSE", "ACQUIRE"}:
        raise ValueError("paquete electoral no utilizable")
    if str(manifest.get("territory_id")) != territory_id or str(manifest.get("edition")) != str(edition):
        raise ValueError("territorio o edición del paquete electoral no coincide")
    selected, source, actual = _validate_selected_source(package, manifest)
    problemas = errores_manifiesto_paquete(manifest)  # M-A1-10: después de las comprobaciones de siempre
    if problemas:
        raise ValueError("manifiesto del paquete electoral incumple el contrato: " + "; ".join(problemas))

    cfg = yaml.safe_load(params.read_text(encoding="utf-8")) or {}
    meta = cfg.get("meta") or {}
    if not mismo_territorio(str(meta.get("territory_id") or ""), str(territory_id)) or str(meta.get("year") or "") != str(edition):
        raise ValueError("contrato territorial no corresponde al paquete electoral")
    m07 = (cfg.get("modulos") or {}).get("modulo_07_agregar_resultados_electorales") or {}
    contract_raw = m07.get("election_contract")

    if contract_raw:
        contract_path = ruta_existente(raiz_motor(root), str(contract_raw))
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        if contract.get("schema_family") != "ddd-election" or contract.get("schema_version") != "1.0.0":
            raise ValueError("contrato electoral estático con schema inválido")
        if not mismo_territorio(str(contract.get("territory_id") or ""), str(territory_id)):
            raise ValueError("contrato electoral estático pertenece a otro territorio")
        election_identity_mode = _static_election_identity_mode(contract, manifest)
        matches = [s for s in (contract.get("sources") or []) if str(s.get("sha256") or "").lower() == actual]
        if len(matches) != 1:
            raise ValueError("hash de procedencia electoral distinto del hash contractual")
        target_raw = matches[0].get("path")
        if not target_raw:
            raise ValueError("fuente contractual sin path")
        target = ruta_existente(raiz_motor(root), str(target_raw))
        static_structural_sha = _validate_static_structural_provenance(
            root=root,
            package=package,
            manifest=manifest,
            source_hash=actual,
            adapter=dict(matches[0].get("adapter") or {}),
        )
        problemas = errores_contrato_electoral(contract) if esquema_estricto else []  # M-A1-10: antes de escribir nada
        if problemas:
            raise ValueError("contrato electoral estático incumple el esquema: " + "; ".join(problemas))
        if materialize:
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.resolve() != target.resolve():
                shutil.copy2(source, target)
            if sha256(target).lower() != actual:
                raise ValueError("materialización electoral alteró el hash")
        contract_info = {
            "mode": "static_contract",
            "runtime_contract_path": str(contract_raw),
            # Compatibilidad con el contrato histórico del validador: este campo
            # representa el hash contractual de la fuente seleccionada.
            "contract_sha256": actual,
            "contract_source_path": str(target_raw),
            "party_dictionary_sha256": None,
            "structural_provenance_sha256": static_structural_sha,
            "election_identity_mode": election_identity_mode,
            "contract_election_id": contract.get("election_id"),
            "package_election_id": manifest.get("election_id"),
        }
    else:
        contract_info = _materialize_embedded_contract(
            package=package,
            manifest=manifest,
            root=root,
            territory_id=territory_id,
            edition=str(edition),
            source=source,
            source_hash=actual,
            materialize=materialize,
        )

    return {
        "schema": "ddd-electoral-package-validation/1.1",
        "decision": "READY_PACKAGE",
        "territory_id": territory_id,
        "edition": str(edition),
        "election_id": manifest.get("election_id"),
        "package_sha256": actual,
        "provenance_hash_matches_contract": True,
        "package_source_path": str(selected.get("path")),
        "materialized": bool(materialize),
        **contract_info,
    }


def main(argv: list[str] | None = None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--contratos", action="store_true",
                    help="M-A1-10: valida los contratos electorales de los territorios vigentes y los de Infoelectoral (sin paquete)")
    ap.add_argument("--package", type=Path)
    ap.add_argument("--params", type=Path)
    ap.add_argument("--territory-id")
    ap.add_argument("--edition")
    ap.add_argument("--root-dir", type=Path, default=Path("."))
    ap.add_argument("--materialize", action="store_true")
    ap.add_argument("--output", type=Path)
    a = ap.parse_args(argv)
    if a.contratos:
        resumen = validar_contratos_vigentes(a.root_dir)
        print(json.dumps(resumen, ensure_ascii=False))
        raise SystemExit(0 if resumen["decision"] == "OK" else 2)
    for opcion in ("package", "params", "territory_id", "edition"):
        if getattr(a, opcion) is None:
            ap.error("faltan --package, --params, --territory-id y --edition (o use --contratos)")
    try:
        payload = validate_package(
            package=a.package,
            params=a.params,
            territory_id=a.territory_id,
            edition=a.edition,
            root=a.root_dir,
            materialize=a.materialize,
            esquema_estricto=True,
        )
    except Exception as exc:
        payload = {
            "schema": "ddd-electoral-package-validation/1.1",
            "decision": "BLOCK",
            "reason": str(exc),
        }
        if a.output:
            a.output.parent.mkdir(parents=True, exist_ok=True)
            a.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(payload, ensure_ascii=False))
        raise SystemExit(2)
    if a.output:
        a.output.parent.mkdir(parents=True, exist_ok=True)
        a.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
