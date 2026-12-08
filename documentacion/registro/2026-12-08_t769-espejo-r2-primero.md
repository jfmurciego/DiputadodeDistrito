## 2026-12-08 — T-769 — El histórico toma las fuentes del Observatorio del espejo de R2 antes que del sitio vivo

**Causa.** Run 48128077444 (P00 Campaña, histórico 2019-11, «Histórico prueba 201911 nac01»): HUELLA_DISTINTA sobre `nazioenbehatokia.eus/data/201911/sekzioa/01.json`; el Observatorio cambió el fichero (sha256 obtenido 7bb4bdaa… frente al fijado 922d7718…). Cualquier cambio aguas arriba tumbaba el histórico de toda la época.

**Cambio.** `historico_campana.py` 1.6.0: `_bajar_espejo` toma el fichero de R2 por su clave y sha256 de `fuentes_r2.json` (vía `fuente_r2.bajar`) antes que del sitio. Sin objeto o sin credenciales sigue el sitio, que solo vale con el sha256 fijado (política sin cambios). Objeto de R2 con otro sha256, o índice distinto del manifiesto: falla cerrado sin probar el sitio. Sitio cambiado y sin espejo: `ESPEJO_SIN_COPIA_VALIDA` con fuente, clave R2 y sha esperado/obtenido. P00 Campaña 1.5.5: los tres pasos «Paso A del histórico» reciben las llaves de R2 (sin ellas en pull_request). Ningún sha fijado cambia. Copia legacy de ambos; retirada una copia no citada para el tope de t585.

**Pruebas.** `test_t769_espejo_r2_primero` (sitio cambiado + espejo bueno → espejo; espejo ausente o con otro sha → falla cerrado con mensaje; espejo ausente + sitio igual → permitido), con `cp` simulado (sin credenciales de R2 en la nube).

**Riesgos.** Los objetos de 201911 están «pendientes de subir a R2 (T-356)»: hasta que existan, el histórico sigue el sitio y, si este cambió, falla con mensaje claro. Subirlos con la fuente original (922d7718…) es del Operador. No cambia política ni criterios del motor.
