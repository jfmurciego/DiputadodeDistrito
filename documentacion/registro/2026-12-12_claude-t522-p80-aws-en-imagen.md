## 2026-12-12 — T-522 — P80: el CLI aws no corría dentro de la imagen

- **Causa:** `p80_en_imagen.sh arrancar` montaba el ejecutable `aws` en `/usr/local/bin` y su carpeta en otra ruta; el binario carga sus bibliotecas junto a sí mismo y falló con `P80_AWS_EN_IMAGEN` (run 48894205009). Es una hipótesis por lectura del script: no se pudo ejecutar en un runner desde la nube.
- **Cambio:** `motor/herramientas/p80_en_imagen.sh` 1.0.0 → 1.0.1 (copia en `archivo/legacy/herramientas/`): se monta la carpeta de `aws` con su ruta y se añade al `PATH` del contenedor; `aws --version` muestra su salida si falla. Sin tocar motor, huellas ni workflow.
- **Efectos:** ninguno en resultados. Tras fusionar, el Operador relanza P80 «motor vigente» (aut17, aut06, aut03, nac50, nac03, nac46).
