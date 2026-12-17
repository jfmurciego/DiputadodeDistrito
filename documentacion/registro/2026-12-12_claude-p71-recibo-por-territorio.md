## 2026-12-12 — P70 Archivo 1.7.1 — P71 baja el paquete del territorio pedido

Causa: al archivar los paquetes nacionales 2025, 31 provincias fallaron con `BATERIA_PAQUETE_P10_OTRO_CONTRATO`. El paso de P71 buscaba el recibo en los recibos de todos los territorios y cogía el primero por orden alfabético; con un run de preparación compartido por varios territorios (hasta 15) bajaba el paquete de otro (nac41 bajó el de nac34).
Cambio: el recibo se busca solo bajo `motor/territorios/$TERRITORIOS/evidencia/fuentes_territoriales`. Copia de la 1.7.0 en `archivo/legacy/workflows/`. Los contratos y los paquetes no cambian: las 52 provincias tienen un `ddd-source-package` vivo con el `package_sha256` del contrato (caducan entre el 1 y el 3 de enero de 2027).
Pruebas: comprobado a mano que, con el run 47096278205, la búsqueda da el recibo de nac41. No se ha lanzado nada.
Riesgos: toca un workflow compartido (p70); solo cambia la búsqueda del recibo.
