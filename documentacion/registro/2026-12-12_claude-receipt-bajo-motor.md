## 2026-12-12 — Promoción de fuente — Receipt del producto territorial bajo motor/

- **Causa.** Tras la mudanza a `motor/` (T-754), la P00 fallaba en «Registrar fuentes territoriales preparadas» con «Receipt de producto territorial histórico inexistente» (runs 49017051081 y 49018862259, también en `main`): `promover_catalogo_tras_preparacion.py` buscaba el receipt bajo la raíz del repositorio y no bajo `motor/`.
- **Cambio.** `_capture_territorial_product_guard` y `_assert_territorial_product_guard` resuelven el receipt con `raiz_motor(root)` (árbol plano de pruebas sigue valiendo). Test nuevo `test_promocion_receipt_bajo_motor`.
- **Efecto.** Ninguno en mapas ni huellas; solo desbloquea la preparación.
- **Pruebas.** Promoción automática del catálogo y desacoplo de preparación en local (15 verdes), más el test nuevo.
