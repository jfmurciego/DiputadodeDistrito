## 2026-12-05 — Tarea E (temas 3 y 13) — Ensayo en CI de la carga de resultados del 29-11-2026 y qué falta para Extremadura

**Qué pasaba.** Los pasos de la carga existían por separado (generador de los 52 contratos, T-564; quitar las marcas `PENDIENTES`, T-594; lector de la 03), pero ningún test los encadenaba con las 52 provincias, y el de T-564 solo cubría 2 provincias con un ZIP sin fecha fija. Nada demostraba que, al soltar el fichero de Interior, bastara con esa secuencia.

**Comprobación de fuentes (05-12).** Interior no ha publicado: en los releases de `jfmurciego/diputadodedistrito` solo hay `fuente-infoelectoral-02202307` (2023) y `fuente-ensayo-congreso-2026-11-29` (ensayo no oficial, 16-11); no existe `fuente-infoelectoral-02202611`. Desde la nube `infoelectoral.interior.gob.es` y los hosts de la Junta de Extremadura dan 403 del proxy; `boe.es` y el espejo R2 de Minsait dan 200.

**Cambio.** `tests/test_ensayo_carga_resultados_2026.py` (nuevo, 9 tests, ~18 s, sin red ni tocar el repositorio: raíz temporal):
- ZIP sintético de las 52 provincias con `ZipInfo` de fecha fija, sin compresión y orden fijo; sha256 fijado en el test (`3ef73bf8…1206`). Las siglas son candidaturas reales del BOE 2026 de cada provincia.
- Secuencia: `generar --escribir` (52 contratos, VERSIÓN 1.3.0 y copia en `legacy/`) → con contratos y marcas puestas el registro es inválido (`MARCA_PENDIENTE_CON_CONTRATO` ×52) → `vigente_congreso_2026 --escribir` quita las 52 marcas → registro válido → la 03 (resolve + convert; `convert` también por línea de órdenes) carga las 52 con los totales de la especificación (provincia k: 150+k votos a candidaturas, k+1 blancos, 3 nulos), CERA excluida.
- Paradas sin escribir nada: provincia ausente, miembros con otro prefijo, URL que no acaba en el nombre del ZIP, no-ZIP, sigla sin regla (orden `siglas`, código 4), ZIP alterado tras generar (sha no coincide) y doble escritura.
- `docs/NOCHE_29-11_HOJA_OPERADOR.md`: el paso B añade que `vigente_congreso_2026 --escribir` va en la misma PR.

**Pruebas.** `python -m unittest tests.test_ensayo_carga_resultados_2026` → OK (9). Valores esperados literales de la especificación del test, no recalculados con el código probado. Riesgo: el sha fijado depende de las dos primeras siglas BOE de cada provincia (`candidaturas_boe`); si cambia esa tabla, se actualiza el literal.

**Efectos.** Ninguno en datos, motor ni huellas; no lanza ni publica. Cuando Interior publique: el propietario sube `02202611_MESA.zip` al release `fuente-infoelectoral-02202611` y da la URL oficial; el implementador sigue la hoja (B-C) en una PR; el Operador lanza «Mapa y resultados» y la P40 con su frase. Si el formato real no encaja, `generar` sale con 5 (D-118) sin escribir.

**Tema 13, Extremadura (aut11): qué falta exactamente.**
Hoy está fuera de la doble vuelta por D-183 («hasta dato municipal oficial»; `NO_APLICA` en `p75_doble_vuelta_r2.py`). Existe solo el CSV provisional por sección de Minsait (966 secciones, 522.418 votos, sha256 `d09a4ad4…003d`, 200 desde la nube) con excepción del propietario del 29-10 para la 03 (delta 0,46 % frente a los 524.837 del DOE), pero eso no es el dato municipal oficial que pide D-183. Falta, y lo aporta el propietario:
1. El fichero oficial de resultados por municipio de la Asamblea 2025 (portal público `resultados.elecciones2025.juntaex.es`; la nube no llega: 403), guardado con URL, fecha de descarga y sha256 (como `fuentes/castilla_la_mancha_autonomicas_2023/`). Alternativa: credenciales del repositorio de prensa (`prensa.elecciones2025.juntaex.es`, sección, solo provisional) o permitir esos hosts en el entorno cloud.
2. Decisión suya: o espera al municipal oficial (D-183 tal cual), o acepta el provisional por sección con su delta declarado para la doble vuelta (cambiaría D-183).
3. Una muestra del fichero (formato): sin ella no se escribe el adaptador municipal sin adivinar columnas. Con el fichero, el trabajo del implementador es un adaptador análogo a `adaptador_clm_2023.py`, repartir a sección con la regla de 07 (marcado «aproximado_en_distrito») y quitar `aut11` de `NO_APLICA`. Nada de eso se puede preparar antes sin inventar el formato.
