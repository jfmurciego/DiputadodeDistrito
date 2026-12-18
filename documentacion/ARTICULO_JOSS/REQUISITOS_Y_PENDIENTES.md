# Artículo JOSS — requisitos y pendientes

**Versión:** 2.1.0
**Fecha:** 2026-12-18
**Anterior:** `archivo/legacy/docs/REQUISITOS_Y_PENDIENTES_v2.0.0_20261218.md`
**Motivo:** las cifras del paper salen de las fuentes (`cifras.json`, M-A9GOB-11; §3). 2.0.0 (12-12): licencia AGPL-3.0 ya aplicada (D-301, PR 1511) y requisitos de JOSS comprobados en joss.readthedocs.io/en/latest/submitting.html.

## 1. Requisitos de JOSS (verificados el 12-12)

| Requisito | Estado |
|---|---|
| Licencia OSI | **Cumple**: `LICENSE` es AGPL-3.0. |
| Repositorio clonable sin registro e incidencias abiertas | **Cumple**: público, `has_issues` activo. |
| Ámbito de investigación no trivial | Plausible (motor, contrato, datos con hash). |
| **Público más de 6 meses, con desarrollo activo en ese tiempo** | **BLOQUEO.** El repositorio se creó el 2026-09-10; D-91/D-96 lo pasaron o planearon a privado y D-94 decía «sin JOSS ni OSF». Hace falta la fecha desde la que es público de forma continua: el envío no es posible antes de ese día + 6 meses (como pronto marzo de 2027). Un envío antes se rechaza («not yet»). |
| Evidencia de investigación (no futura) | Parcial: datos, DOI de mapas, visor. Sin uso por terceros ni citas. |
| Autor único: varias señales de prácticas abiertas | `.github/CONTRIBUTING.md`, `.github/CODE_OF_CONDUCT.md`, tests y CI, documentación: hay. **Faltan versión etiquetada del motor** (hay tags de mapas, no del código) y registro de cambios público de versiones. |
| Declaración de uso de IA (modelos con versión, partes, revisión humana) | Borrador en `paper.md`; el autor debe completar. |
| Conflictos de interés, financiación, publicaciones relacionadas | Pendiente (autor). |
| Software sin dependencias propietarias | Cumple (Python, GerryChain, NetworkX). |

## 2. Qué falta para enviar

1. Confirmar desde cuándo es público el repositorio (historial de visibilidad en los ajustes de GitHub) y fijar la fecha mínima de envío.
2. Etiquetar y publicar una versión del motor bajo AGPL (la hace el propietario; no se hace en esta PR).
3. Completar en `paper.md` las secciones marcadas PENDIENTE (impacto, IA, financiación, conflictos).
4. Comprobar los DOI de `paper.bib` (Crossref está bloqueado desde la sesión de trabajo).
5. Compilar el paper con el flujo de JOSS (Docker `openjournals/inara`), no probado aquí.
6. El envío lo hace el propietario.

## 3. Origen de las cifras del paper
`python motor/herramientas/cifras_articulo.py generar` escribe `documentacion/ARTICULO_JOSS/cifras.json` y `pruebas/tests/test_articulo_cifras.py` falla si `paper.md` cita una cifra distinta o si `cifras.json` se editó a mano.
- 52 escenarios y 407 distritos: suma de `n_distritos` en `datos/abiertos/INDEX.json`.
- Límites 0.80 / 1.75 / 0.12: `documentacion/POLITICA_K_LIMITES_Y_ESQUEMA.md` y `documentacion/CONTRATO_TERRITORIO.md` (valor vivo: `defaults` de `motor/configuracion/politica_generacion_territorial_2025.yaml`).
- GerryChain 1.0.0 y NetworkX 3.6.1: `operacion/requirements-gerrychain-m05.lock`.
- Líneas de código y tests: en `cifras.json` (grupo `aproximadas`); el paper aún no las cita. Si las cita deben ser las de `cifras.json`: regenerarlo antes del envío.
