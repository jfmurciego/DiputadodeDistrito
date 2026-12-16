# Artículo JOSS — requisitos y pendientes

**Versión:** 2.0.0
**Fecha:** 2026-12-12
**Anterior:** 1.0.0 (2026-11-08)
**Motivo:** licencia AGPL-3.0 ya aplicada (D-301, PR 1511) y requisitos de JOSS comprobados en joss.readthedocs.io/en/latest/submitting.html (12-12).

## 1. Requisitos de JOSS (verificados el 12-12)

| Requisito | Estado |
|---|---|
| Licencia OSI | **Cumple**: `LICENSE` es AGPL-3.0. |
| Repositorio clonable sin registro e incidencias abiertas | **Cumple**: público, `has_issues` activo. |
| Ámbito de investigación no trivial | Plausible (motor, contrato, datos con hash). |
| **Público más de 6 meses, con desarrollo activo en ese tiempo** | **BLOQUEO hasta mayo de 2027 (ESTIMACIÓN).** No hay evento de visibilidad accesible desde la sesión. Indicios: repositorio creado el 2026-09-10, primera Release pública el 2026-10-31, D-196 (22-11) lo da por público y D-109 aparcó el paso a privado hasta después del 30-11; hoy es público. Estimación prudente: público sin interrupción desde el 2026-11-30 como tarde, así que el primer envío posible es **2027-05-31**. Si en Ajustes → Seguridad (registro de auditoría) consta otra fecha, manda esa. |
| Evidencia de investigación (no futura) | Parcial: datos, DOI de mapas, visor. Sin uso por terceros ni citas. |
| Autor único: varias señales de prácticas abiertas | `.github/CONTRIBUTING.md`, `.github/CODE_OF_CONDUCT.md`, tests y CI, documentación: hay. **Faltan versión etiquetada del motor** (hay tags de mapas, no del código) y registro de cambios público de versiones. |
| Declaración de uso de IA (modelos con versión, partes, revisión humana) | Borrador en `paper.md`; el autor debe completar. |
| Conflictos de interés, financiación, publicaciones relacionadas | Pendiente (autor). |
| Software sin dependencias propietarias | Cumple (Python, GerryChain, NetworkX). |

## 2. Qué falta para enviar

1. Contrastar la estimación del 2027-05-31 con el registro de auditoría de GitHub (lo ve el propietario; no bloquea el resto).
2. Etiquetar y publicar una versión del motor bajo AGPL (la hace el propietario; no se hace en esta PR).
3. Completar en `paper.md` las secciones marcadas PENDIENTE (impacto, IA, financiación, conflictos).
4. Comprobar los DOI de `paper.bib` (Crossref está bloqueado desde la sesión de trabajo).
5. Compilar el paper con el flujo de JOSS (Docker `openjournals/inara`), no probado aquí.
6. El envío lo hace el propietario.

## 3. Origen de las cifras del paper
- 49 escenarios y 325 distritos: suma de `n_distritos` en `datos/abiertos/INDEX.json`.
- Límites 0.80 / 1.75 / 0.12: `documentacion/POLITICA_K_LIMITES_Y_ESQUEMA.md` y `documentacion/CONTRATO_TERRITORIO.md`.
- GerryChain 1.0.0 y NetworkX 3.6.1: `operacion/requirements-gerrychain-m05.lock`.
- Líneas de código y tests: recuento local del 2026-11-08; **recontar antes del envío**.
