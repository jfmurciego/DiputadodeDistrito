## 2026-12-25 — Catálogo de procedencia — aut08 deja de salir como «sin copia en R2»

**Causa.** La nocturna de P90 fallaba en `test_t530_catalogo_licencias::test_sin_avisos_falsos_de_copia_r2`: la campaña 50839929593 (c4df45d6) sobrescribió en R2 la ruta `ultimo/minimo-m06.zip` de Castilla-La Mancha, que guardaba el M06 del run 49326090287, el vigente de aut08 en el visor. El catálogo lo daba por «sin copia» (`SIN_COPIA_R2`), aunque no faltaba: se pisó.

**Cambio.** `herramientas/catalogo_procedencia.py` 1.6.3: si el M06 vigente no tiene copia pero `ultimo` guarda otro run de la misma etapa, el aviso es `COPIA_R2_SOBREESCRITA`. Sin copia ni sustituta sigue siendo `SIN_COPIA_R2` (lo cubre `test_quitar_la_copia_del_indice_hace_avisar`). `catalogo_procedencia.json` regenerado (solo cambia ese aviso). Copia anterior en `legacy/`. No toca el motor ni su huella.

**Pendiente.** La copia propia del run 49326090287 en R2 sigue sin existir; solo se recupera archivándolo de nuevo (si su artefacto sigue vivo) o publicando el run nuevo.
