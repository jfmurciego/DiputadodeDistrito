## 2026-12-01 — T-629 — P20 alinea el contrato del runner con el paquete de fuentes antes de M01

- **Causa.** Quinto intento de Tarragona (run 46695828840, job 142861387643, P21): «Fuentes aprobadas no llegaron a rutas M01:
  inputs/seccionado_2023.zip». D-236 pasó la declaración de las 52 provincias a 2025, pero `territorios/nacNN/config/nacNN_2025.yaml`
  sigue en 2023 (`io.input.seccionado.path`, `population_cip.filters.year_value`, `meta.source_*_year`). En campaña, P11 sí
  rematerializa el contrato con el paquete de 2025 («Registrar preparación territorial»), pero en el registro de ensayo: llega a
  `main` en el cierre. P20 hace checkout de `main`, lee el contrato de 2023 y busca un fichero que P21 no instala (instala el de la
  declaración, `seccionado_2025.zip`). Mismo origen que T-610. Cambiar solo la ruta no bastaba: M01 filtra por `year_value` y
  escribe `POP_<año>`, que leen M02-M06.
- **Cambio.** `herramientas/contrato_m01_desde_paquete.py` (nuevo): si los años del contrato no son los del paquete durable
  (`resolved_source_contract.temporal`), lo rematerializa en el runner con `materializar_contrato_generacion.materialize` (la misma
  función que usa P11) y comprueba que escribe el mismo `PARAMS`; con el mismo año no lo toca. En M01, además, comprueba las rutas
  con el mensaje de siempre. Antes de tocar nada, para si el paquete no es del territorio o la edición del contrato
  (PAQUETE_OTRO_TERRITORIO, PAQUETE_OTRA_EDICION), solo con la clave presente y distinta (un id legacy del mismo territorio o
  una clave ausente no paran). `p20-distritos.yml` 1.0.5: el paso «Instalar fuentes en sus rutas contractuales» corre en todas las
  etapas del ancla de módulos (M01-M06) y P24 «Preparar unidades internas» alinea igual al restaurar, para que todas las etapas
  lean el mismo contrato. Sin commit: `main` lo sigue actualizando el cierre. Se poda una copia no citada de `legacy/workflows`
  (`g10-ejecutar-tramo-certificado_v1.0.2.yml`, límite de T-585); la cabecera de su sucesora en `legacy/workflows/local_first/`
  ya no la cita como ruta.
- **Pruebas.** `tests/test_t629_contrato_m01_paquete.py` (8): con el contrato real de nac43 y un paquete sintético de 2025,
  `rutas_m01_faltantes` reproduce `inputs/seccionado_2023.zip` y, tras alinear, no falta nada (`year_value` 2025); un contrato ya
  alineado no cambia; un paquete de otro territorio (nac11) o de otra edición se para sin tocar el contrato; sin la fuente
  sigue fallando con el mensaje; el bloque `run` real del paso bajo `bash -eo pipefail` (M01 bien,
  M01 sin fuente falla, M04 alinea sin comprobar rutas). Equivalencias de P20 con `tests/_t629.py` (cadena de `_t379_3b`).
  Ensayo local de nac43: paquete 2025 desde `inputs/partes` (P11 en `verified_snapshot`, 47 s), paso de P21 → REMATERIALIZADO,
  M01 (568 secciones, 0 sin población), M02 (1.532 aristas) y M03 (568 nodos, 0 aislados) en verde; segunda pasada SIN_CAMBIOS.
- **Revisión de las 52 provincias (solo lectura).** Las 52 (nac01-nac52) tienen la declaración en 2025/2025 y el contrato en
  2023/2023 con `inputs/seccionado_2023.zip`: todas fallarían igual en P21; el arreglo no depende del territorio.
- **Modo de la 00/P00.** Cambian `contract_sha256` y `POP_<año>`: un checkpoint de 2023 no vale. Las campañas de las 52 provincias
  van con «P00 Campaña» en inicio «Desde el principio» («Ejecutar desde el principio») o el inicio por omisión («Generar desde
  fuente territorial acreditada»); nunca «Reutilizar lo ya hecho» con checkpoints de 2023.
- **Riesgos.** Las huellas de checkpoint (M05, motor) de una campaña se calculan con el contrato alineado (2025): no casan con
  checkpoints de 2023, que ya eran de otra fuente. Archipiélagos (nac07, nac35, nac38): `materialize` recalcula el reparto por
  componentes con la población de 2025; si no cuadra, falla en este paso con el motivo (antes fallaba en P21 por la ruta). Los jobs
  `auditoria` y `registrar` no alinean: leen rutas y `meta.year`, que no cambian, y el registro usa el ensayo (ya con 2025).
