## 2026-12-02 — T-682c — La promoción a `mapas/` (P40) tampoco copia una fila con `apartada_en`

**Qué pasa hoy.** Tras T-682b (#1235) el publicador (`publicar_aut`) trata como apartada cualquier fila con `apartada_en`, pero `_promover_ambito`, que copia a `mapas/` los ZIP OK del informe fijado, solo mira `estado == "OK"`. Un informe antiguo o editado a mano con una fila OK que lleve `apartada_en` y su `clave_r2` copiaría su ZIP a `mapas/`.

**Cambio.** `herramientas/publicar_doble_vuelta.py` 1.8.2: `_promover_ambito` aplica `_sin_publicar_si_apartada` a cada fila antes de mirar el estado; una fila con `apartada_en` no se copia (tampoco si su `apartada_en` está mal formado: falla cerrado, no se promueve). El informe sigue copiándose tal cual (es el índice de lo promovido).

**Pruebas.** `tests/test_t443_promover_mapas.py` 1.0.1: informe con aut01 OK y aut02 OK con `apartada_en` (válido, sin estado, ilegible) → solo el ZIP de aut01 llega a `mapas/`; falla con el código anterior.

**Nota (huérfano).** El ZIP de una comunidad apartada queda huérfano en `interno/` hasta el siguiente run OK de esa comunidad: no se publica ni se promueve (no tiene fila OK en el informe), pero tampoco se borra ni se añade a `huerfanos`.

**Riesgos.** Ninguno de motor ni huellas; solo cierra una vía que hoy no produce `apartada_en` (el P75 1.4.2 ya no lo escribe).
