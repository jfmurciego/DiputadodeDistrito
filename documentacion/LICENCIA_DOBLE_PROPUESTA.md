<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0
NOMBRE DE VERSIÓN: Licencia doble: borrador de propuesta
FECHA: 2026-12-11
ESTADO: BORRADOR (opción B elegida por el propietario el 11-12). No cambia ninguna licencia; `LICENSE` sigue en PolyForm Strict hasta el visto bueno del propietario
CAMBIOS: 1.2.0 — AGPL-3.0-only y CLA ligero decididos. 1.1.0 — se ajusta a la opción B (AGPL-3.0 + comercial). 1.0.0 — fichero nuevo (D-301).
MOTIVO: D-301 (10-12): licencia doble, abierta para investigación y restringida para uso comercial. PolyForm Strict impide JOSS.
ANTERIOR: documentacion/LICENCIA_OPCIONES.md (D-214)
-->
# Licencia doble: borrador de propuesta

No es asesoramiento jurídico. Lo que dice JOSS y Zenodo no se ha podido comprobar desde la sesión (proxy): está marcado
«a verificar».

## 1. Decisión

El propietario elige la **opción B** (11-12): todo el código bajo **AGPL-3.0** y una **licencia comercial aparte**, con
términos «bajo consulta». Las alternativas descartadas (A: Apache-2.0 por módulos + PolyForm; C: PolyForm Noncommercial) no
se desarrollan. Nota: Apache-2.0 permitiría el uso comercial, por eso no sirve como parte abierta de una licencia doble.

## 2. Parte abierta: AGPL-3.0

- Texto: GNU AGPL v3 oficial, sin añadidos, en `LICENSE` (SPDX `AGPL-3.0-only`; a decidir `-only` o `-or-later`).
- Alcance: todo el código (motor, módulos, herramientas, workflows, tests, Deslinde, visor y web). Cada fichero lleva su
  cabecera SPDX; una comprobación en CI evita ficheros sin licencia.
- Copyleft de red: quien ofrezca el programa modificado como servicio debe publicar su código bajo AGPL.
- Lo publicado antes del 14-11-2026 bajo Apache-2.0 sigue siéndolo y no puede retirarse.
- Datos y mapas: siguen en CC BY 4.0; plan y arquitectura publicados, en CC BY-NC 4.0; fotos de la galería y fuentes
  oficiales conservan su licencia (`documentacion/AVISOS_LICENCIA.md`).

## 3. Licencia comercial

- Para quien no quiera cumplir la AGPL (uso privado sin publicar modificaciones, integración en producto cerrado).
- Términos: **bajo consulta**, caso a caso. Mínimos a fijar con el asesor: ámbito, plazo, precio o gratuidad para
  administraciones y universidades, sin garantía, atribución, y que los mapas siguen siendo «de investigación, sin valor oficial».
- Contacto comercial: **[PENDIENTE: lo dará el propietario]**.
- Requisito: un único titular (Jesus Murciego) debe poder otorgar ambas licencias. Las contribuciones externas exigen cesión
  de derechos o CLA; confirmar que no hay contribuciones previas sin cesión.

## 4. Efecto en JOSS (a verificar en joss.theoj.org)

- La AGPL-3.0 está aprobada por la OSI: no hay obstáculo de licencia (hasta donde se recuerda de los requisitos de JOSS).
- Siguen los otros pendientes de `documentacion/ARTICULO_JOSS/REQUISITOS_Y_PENDIENTES.md` (historial desde 2026-11-07,
  impacto, declaración de uso de IA). D-94 («sin JOSS») debe revisarse con esta decisión.

## 5. Efecto en Zenodo

- La serie de mapas (10.5281/zenodo.24093967) y sus versiones son «solo mapas, CC BY 4.0»: no cambian.
- Un depósito nuevo de software llevaría la licencia AGPL-3.0 en el campo de Zenodo; los antiguos conservan la suya
  (comprobar en la web de Zenodo qué muestran; no verificado desde la sesión).

## 6. Cambios previstos al aplicar (tras el ok final)

| Fichero | Cambio |
|---|---|
| `LICENSE` | Texto oficial de AGPL-3.0 (hoy PolyForm Strict byte a byte con el oficial; el actual se archiva en `archivo/legacy/licencias/`). |
| `documentacion/AVISOS_LICENCIA.md` | Reescribir: AGPL-3.0, licencia comercial bajo consulta, contacto, no-código. |
| `CITATION.cff` | `license: AGPL-3.0-only`; `license-url` sin cambio; el `message` aclara que los mapas son CC BY 4.0. |
| `README.md` (apartado «Licencia», línea 89) | Reescribir: AGPL-3.0, licencia comercial bajo consulta, contacto, y que lo anterior al 14-11 sigue en Apache-2.0. |
| `.github/CONTRIBUTING.md` | Contribuciones bajo AGPL con cesión al titular (CLA) para poder relicenciar. |
| `motor/paquetes/deslinde/README.md`, `pyproject.toml` | Sustituir «sin licencia de uso» por AGPL-3.0. |
| Cabeceras SPDX y CI | `SPDX-License-Identifier: AGPL-3.0-only` por fichero y comprobación. |
| Web (pie «Todos los derechos reservados») | Nueva redacción con AGPL y contacto comercial. |

## 7. Decisiones y pendientes

Decididas (11-12, propietario: «sigo tu recomendación»):
1. **`AGPL-3.0-only`**: evita que terceros adopten una versión futura de la AGPL que el titular no haya valorado.
2. **Cesión de derechos para contribuciones externas**: CLA ligero (el contribuyente conserva su autoría y concede al titular
   licencia amplia para relicenciar), aceptado en la PR; sin él, no se fusiona código externo. Redacción final con el asesor.

Pendientes:
1. Contacto comercial (marcador del apartado 3).
2. Ok final del propietario; después, una PR aparte cambia `LICENSE` y los ficheros del apartado 6.
