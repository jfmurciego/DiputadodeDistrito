## 2026-12-12 — T-784 — M04: el puente intramunicipal declarado une el municipio en la comprobación de acreditados

**Causa.** Con Alicante acreditado (#1509, #1536) el ensayo 48903128768 (nac03, 2011-11) para en M04 con `unaccredited disconnected municipality: 03099`: al haber un municipio acreditado en la provincia, M04 comprueba la conexión física de todos y no cuenta los puentes, de modo que Orihuela (puente declarado `municipal_discontinuity` de 665 m entre 0309907006 y 0309907004) queda en [40, 2]. Acreditarla no sirve: la evidencia se valida con el puente y la daría por conexa.

**Cambio (decisión del propietario, 12-12, opción A).** `motor/ddd_core/m04_seed_engine_v7410.py` 7.4.19 (copia 7.4.18 en `archivo/legacy/ddd_core/`): `adyacencia_fisica_acreditacion` añade a las aristas geométricas los puentes `municipal_discontinuity` entre dos secciones del MISMO municipio; ningún otro puente cuenta. Las provincias sin municipio acreditado no pasan por ahí.

**Efectos.** Toca M04: invalida los checkpoints M04 (la P00 siguiente va desde el principio).

**Pruebas.** `test_m04_administrative_atomic_groups` 1.1.0 (copia 1.0.0 en `archivo/legacy/tests/`): caso nuevo; con los de residual y techo, 29 OK. `catalogo_vivo_modulos.json` retrazado.
