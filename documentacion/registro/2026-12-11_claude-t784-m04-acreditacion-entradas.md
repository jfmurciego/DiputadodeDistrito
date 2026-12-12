## 2026-12-11 — T-784 — M04 respeta la acreditación de municipio no conexo en la validación de entradas

**Causa.** El ensayo 48893149159 (nac03, 2011-11) siguió parando en M04 con `ENTRADA_MUNICIPIO_NO_CONEXO` (`03014:[248, 1]`) aunque #1509 declara ese municipio en `topologia_administrativa.json`. La declaración sí llega al contrato; lo que no la lee es `validar_entradas` (T-666b, Deslinde), que corre ANTES del motor y solo conoce los enlaces declarados, no la acreditación T-405 que el motor comprueba después.

**Cambio.** `motor/ddd_core/m04_formacion_global.py` 1.4.1 (copia 1.4.0 en `archivo/legacy/ddd_core/`): `validar_entradas` valida por componente un municipio cuyos componentes del grafo coinciden EXACTAMENTE con los de una acreditación (`validation.topology_accreditation.administrative_components`). Con otros componentes, o sin acreditación, para como antes. No añade aristas; el binding y la evidencia siguen validándose en el motor.

**Efectos.** Toca `m04_*`: invalida los checkpoints M04 (la P00 siguiente va desde el principio, `huellas.md`). Fuente Palmera (nac14, 2011-11) queda en la misma ruta.

**Pruebas.** `test_t666b_entradas` 1.1.0 (copia 1.0.0 en `archivo/legacy/tests/`): caso nuevo con control negativo (otros componentes, sin acreditación). `catalogo_vivo_modulos.json` retrazado.
