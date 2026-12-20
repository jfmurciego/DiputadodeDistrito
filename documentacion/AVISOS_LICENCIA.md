<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.2.0
NOMBRE DE VERSIÓN: Avisos de licencia: lo que no cubre LICENSE
FECHA: 2026-12-20
ESTADO: VIGENTE
CAMBIOS: 1.2.0 — M-A1-06: el aviso nombra las fuentes secundarias y las copias archivadas de las que parten algunos productos (Observatorio Electoral de las Naciones, Internet Archive) y remite al informe `licencias_fuentes.py informe`; texto a revisar por el propietario. 1.1.0 — D-301: AGPL-3.0-only más licencia comercial. 1.0.0 — fichero nuevo (T-557, D-218); PolyForm se aplica desde el 28-11-2026 (confirmado por el propietario). Recoge los apartados 3 a 5 de la antigua LICENSE 1.1.0, que deja de ser propia.
MOTIVO: D-301 (propietario, 11-12-2026): LICENSE pasa a ser el texto oficial de la AGPL-3.0, que no admite añadidos (byte a byte con el oficial), y se ofrece licencia comercial aparte. Antes era PolyForm Strict 1.0.0 (archivo/legacy/licencias/LICENSE_polyform-strict_hasta_2026-12-11.txt).
ANTERIOR: archivo/legacy/docs/AVISOS_LICENCIA_v1.1.0_20261220.md
ANTERIOR (1.1.0): archivo/legacy/docs/AVISOS_LICENCIA_v1.0.0_20261211.md
-->
# Avisos de licencia

Copyright (c) 2026 Jesus Murciego.

## Código

Todo el código de este repositorio (motor, módulos, herramientas, workflows, tests, scripts, Deslinde, visor y sitio web)
se licencia bajo **GNU AGPL-3.0-only** (`LICENSE`; <https://www.gnu.org/licenses/agpl-3.0.html>; SPDX `AGPL-3.0-only`) desde
el 11 de diciembre de 2026 (D-301). Antes: PolyForm Strict 1.0.0 (del 28 de noviembre al 11 de diciembre de 2026; texto en `archivo/legacy/licencias/LICENSE_polyform-strict_hasta_2026-12-11.txt`), licencia propia (del 14 al 28 de noviembre de 2026; texto en `archivo/legacy/licencias/LICENSE_pre_t557_20261128.txt`) y Apache-2.0 (hasta el 14 de noviembre de 2026; sigue vigente para quien recibió esas versiones).

**Licencia comercial.** Quien no quiera cumplir la AGPL puede pedir una licencia comercial, con términos bajo consulta:
diputadodedistrito.w3oan@passmail.com. Los mapas siguen siendo de investigación y sin valor oficial.

**Contribuciones.** Exigen aceptar el CLA descrito en `.github/CONTRIBUTING.md` para que el titular pueda ofrecer ambas licencias.

## Lo que no es código

- Datos abiertos (`datos/abiertos/`) y mapas y resultados por distrito publicados: CC BY 4.0, según `datos/abiertos/README.md`.
- Plan y arquitectura publicados: CC BY-NC 4.0.
- Material de terceros. Las fotografías de la galería territorial del visor (`web/visor/v2/galeria/`) no son obra del titular.
  Se rigen por su propia licencia Creative Commons (CC BY, CC BY-SA o CC0), indicada para cada una en
  `web/visor/v2/galeria/NOTICE.md`, y no por esta licencia.
- Las fuentes oficiales (INE, Ministerio del Interior, BOE) conservan sus propias condiciones de reutilización.
- Fuentes secundarias y copias archivadas. Algunos productos no parten solo de fuentes oficiales: los votos de las elecciones generales de
  2011 a 2019 (también los que lleva el paquete de datos abiertos) y los resultados autonómicos de varias comunidades parten de datos del
  Observatorio Electoral de las Naciones (<https://nazioenbehatokia.eus/>), que no es un organismo oficial, y alguno parte de una copia de
  datos oficiales archivada en Internet Archive (Wayback Machine). Los de las comunidades lo declaran en el campo `procedencia` de su
  manifiesto. Esos datos no tienen valor oficial y conservan las condiciones de reutilización de quien los publicó, que este repositorio no
  acredita; la licencia de arriba cubre solo el trabajo propio del proyecto sobre ellos.
  `python motor/herramientas/licencias_fuentes.py informe` lista, producto a producto, de qué fuentes parte y si su licencia consta.

## Versiones anteriores

- **Hasta el 14 de noviembre de 2026** el repositorio se distribuyó bajo la Licencia Apache 2.0 (texto en `archivo/legacy/licencias/`).
  Quien recibió versiones, commits, releases o depósitos publicados antes de esa fecha conserva sobre ellos los derechos de
  la Apache-2.0, que no pueden retirarse con efecto retroactivo.
- **Del 14 al 28 de noviembre de 2026** rigió la licencia propia 1.1.0 (texto en `archivo/legacy/licencias/LICENSE_pre_t557_20261128.txt`).
- **Del 28 de noviembre al 11 de diciembre de 2026** rigió PolyForm Strict 1.0.0 (texto en `archivo/legacy/licencias/LICENSE_polyform-strict_hasta_2026-12-11.txt`).
- **Desde el 11 de diciembre de 2026**, la AGPL-3.0-only se aplica al contenido y a todo cambio posterior (D-301).

## Sin garantía

El contenido se proporciona «tal cual». Los mapas son un ejercicio de investigación y no tienen valor oficial.
