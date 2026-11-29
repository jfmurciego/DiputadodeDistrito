# T-558 · Verificación independiente

Fecha: 2026-11-29. Veredicto: **CORREGIDO** (dos cifras de reloj; los resultados y la conclusión se sostienen).

1. **Cifras.** Releídos con un guion propio `RESULTADOS_HILOS1.json` (26), `RESULTADOS_HILOS4_AMPLIACION.json` (3),
   `RESULTADOS_HILOS1_T120.json` (4), `T519_REPETICION_EXACTO/RESULTADOS.json` (20) y `T507_EXACTO_K5/RESULTADOS.json`
   (de `main`). Con un hilo, los ocho territorios dan 1 valor de ganador, composición, `huella_resultado`, estado,
   huella del plan, clave y etapas con cota. Claves, diferencias frente a T-507 (+1,307 km en nac41, 0,17 %; −14,29 km
   en nac43; −80,38 km con t120) y relojes de T-519 cuadran.
2. **Corregido en INFORME.md.** La columna «reloj en reposo» de nac47 y nac09 daba la media de reposo y carga (84 y 200);
   en reposo son 80 y 203 s. No cambia el rango (−15 a +117 s) ni el máximo (272 s). «Tarda lo mismo» pasa a «casi lo
   mismo»: nac20 da 135-136 s en reposo y 120-122 s con un núcleo o con carga.
3. **Parche.** `git diff origin/main HEAD -- paquetes ddd_motor2` está vacío y ningún commit de la rama toca esas
   carpetas; la copia de trabajo está limpia. `hilos1.patch` solo cambia `HILOS = 4` → `1` en `exacto.py`, y
   `hilos1_t120.patch`, además, `TIEMPO_DETERMINISTA` 60 → 120.
4. **Repetición propia.** nac43 con `hilos1.patch` en una copia de trabajo aparte (en reposo, 173 s): ganador exacto,
   clave 0 · 6,10 % · 6 · 452,892 km · 14,10 %, `huella_resultado` 06d555bf…, composición 9d20d1f3…, huella del plan y
   las cinco etapas con su cota idénticas a las 4 ejecuciones del informe. Van 27 de 27.
5. **Conclusión.** Se sigue de los datos: con 4 hilos la cota (y en nac12/nac43 la huella o el mapa) variaba; con 1, no.
   `HILOS` fuera de la huella también se sostiene (nac15: misma huella con 1 y 4 hilos aunque la cota cambie). Límite:
   12 de los 17 territorios de T-507 sin medir, como dice el informe.
