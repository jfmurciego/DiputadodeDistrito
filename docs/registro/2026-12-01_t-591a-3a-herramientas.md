## 2026-12-01 — T-591a-3a — Herramientas de lanzamiento apuntan a la P00 nueva

- **Causa:** T-591a-3 retira la 00 antigua (`ejecucion-completa-proyecto.yml`) y la Legislatura
  (`preparacion-legislatura-vigente.yml`). Antes hay que reapuntar las herramientas que las lanzan o las nombran. Esta es
  la primera de las PR de T-591a-3: deja la suite en verde con los dos ficheros aún presentes. La última PR los borra.
- **Cambio:**
  - `herramientas/guion_lanzar.py` 1.2.0 añade `--workflow p00`. Lee de «Qué se lanza» la frase «P00 Campaña»
    (`p00-campana.yml`) con `eleccion`, `inicio`, `modo` y `publicar=no`. Traduce los valores internos que citan las
    fichas (`vigente`, «Generar desde fuente territorial acreditada», «comprobar y lanzar»…) a las opciones del botón y
    las valida contra el workflow. Los territorios salen de `--territorio`, dentro del alcance de la ficha.
    `--plan-seco` fuerza «Solo comprobar» y no pide la frase; «Comprobar y lanzar» la exige. Nunca publica.
  - `herramientas/clave_eleccion.py` 1.3.0: `completa` compone una sola «P00 Campaña» (D-130) con los códigos de la
    elección, «Solo comprobar» y sin publicar. `activar`, que antes era `prepare_one` de la Legislatura, prepara el
    electoral con P10 igual que `electoral`.
  - `herramientas/generar_provincias_congreso.py` 1.2.6 y `_350.py` 1.0.5: la 00 y la Legislatura salen de WORKFLOWS,
    porque la P00 nueva recibe códigos y no tiene selector.
- **Sin cambio, con motivo:** `medir_fallos_repetidos.py` ya cuenta `p00-campana.yml`; los nombres retirados se quedan
  para leer el historial de ejecuciones. `metricas_proceso.py` mide la 00 por territorio a partir de su nombre de
  ejecución. Las campañas de la P00 nueva son por campaña, con una cadena por territorio dentro, y medirlas por
  territorio exige leer los jobs de la cadena: queda para la PR que retira la 00, que es cuando deja de haber
  ejecuciones nuevas que medir. `legislatura_vigente.py` (su `lanzar` despacha la 00 por territorio y lo llamaba el
  Gestor, ya retirado) va también con la 3c, cuando desaparece `WF_00`. Allí se retira su `lanzar`, una función
  migrada a «Comprobar y lanzar» de la P00, y se conservan `generar` y `plan`.
- **Pruebas:** `test_t516_guion_lanzar`, con una clase `P00` nueva de 7 tests sobre una copia de la ficha de
  regeneración 2.0.1 con sha256. Cubre: plan en seco, que lanzar exige la frase, territorio fuera del alcance, ficha
  sin P00, `--plan-seco` solo con p00, valor desconocido con fallo cerrado y publicar «sí». `test_clave_eleccion`:
  «completa» es una P00 con 52 códigos y opciones válidas del botón. También pasan los tests de los generadores de
  provincias, `test_resolver_territorio`, `test_t375_p10_equivalencia` y `GovernanceHeaders`.
  `P00Gemelos`, 13 tests: cada caso de `--workflow 00` que se rompe al quitar la 00 (16 casos en total), repetido
  contra la P00 sobre la ficha 2.0.1. Cubre sin frase, frase que no nombra la ficha, alcance y FUERA, caducidad a
  14 días, estados vigentes, comando e inputs, envío simulado, ficha que publica, fases (prueba, olas 1 a 3) y
  `validar_inputs` de la P00. La 3c retira el modo 00 y sus casos.
