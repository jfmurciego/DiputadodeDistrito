## 2026-12-18 — P03 — Guion de generales históricas: ZIP bajados con el navegador

Causa: el 18-12 el guion `SUBIR_RELEASES.sh` recibió 403 de Interior en las diez convocatorias desde el Mac del propietario (0 de 10 subidas).

Cambio: el guion acepta una carpeta con los ZIP que el propietario baja con su navegador (segundo argumento); un ZIP presente no se vuelve a bajar. Se quita el User-Agent falso: la bajada por script queda con el de curl y, si Interior la rechaza, se usa la carpeta. No se ha probado contra Interior desde la nube.
