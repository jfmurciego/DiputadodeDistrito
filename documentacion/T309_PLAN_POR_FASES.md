# T-309: plan por fases para endurecer `mismo_territorio` (16-12)

`territorio_ids.mismo_territorio(a, b)` iguala ids legacy y canónicos (`congreso_alava` = `nac01`). Hay 88 usos en `motor/`
(6 en `motor/ddd_core/` y `motor/ddd_motor2/`, 82 en herramientas), inventariados en `documentacion/INVENTARIO_MISMO_TERRITORIO_T309.tsv`.

1. **Fase 1 (hecha en esta PR).** Inventario por riesgo (ALTO: motor/ddd_core/ y motor/ddd_motor2/; MEDIO: herramientas que escriben, promueven o
   resuelven; BAJO: el resto) y `test_t309_mismo_territorio`: ningún uso nuevo ni mayor que el inventariado; el inventario solo encoge.
   No cambia lógica ni huellas.
2. **Fase 2 (espera una P00 real).** Evidencia de `LECTURAS_LEGACY` (T-170 §2) de una P00 completa: cuántas lecturas siguen entrando con
   id legacy y desde qué llamador. Si no es cero, migrar primero esos productores a ids canónicos. Solo lectura.
3. **Fase 3 (BAJO y MEDIO sin huella).** Sustituir por comparación estricta (`resolver_id(a) == resolver_id(b)` sin alias) en
   herramientas de diagnóstico, una PR por grupo y con la fila del inventario bajada en la misma PR.
4. **Fase 4 (ALTO, cambia huellas).** Los contratos de `motor/ddd_core/` y `vigente.py`: tras la
   regeneración (D-229) y con el contador a cero un ciclo; después, endurecer `mismo_territorio` y retirar los alias.

Hasta la fase 4 no se toca `motor/ddd_core/` ni se cambia ninguna huella.
