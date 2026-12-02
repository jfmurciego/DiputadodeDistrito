## 2026-12-02 — T-666b — Deslinde 1.6: componentes físicos, reparto exacto de K e islas en la formación global (PR-2 de la fase 2)

Criterios (D-216). Qué pasa hoy: la formación global no cubre las islas (`FORMACION_GLOBAL_NO_APLICA`). Las exenciones insulares (P11-P20) están escritas a mano por territorio y sin prueba aritmética. El reparto de K por isla es Hamilton o una cifra declarada, sin comprobar que cada isla quepa. Por qué: D-266 punto 2 (aprobado) y D-268 (la clase «entre suelo y techo» la resuelve la escalera en su orden: el primer peldaño que resuelve; D-268 deroga D-83). Qué recibe el propietario: cada isla con sus distritos posibles; si no caben, su clase con un certificado aritmético; el reparto exacto de K comparado con el declarado; y la formación global también en islas. Qué pasa si no: las islas siguen fuera de la formación global y sus exenciones, sin prueba. Criterio de aceptación: (a) las provincias que hoy pasan dan la misma huella que `main` (LINEA_BASE); (b) islas sintéticas de cada clase, con mapa o con certificado; (c) Baleares y Las Palmas medidas; (d) tabla parche → parte → test para P08-P20 y P31.

Causa: D-266 punto 2.
Cambio:
- `paquetes/deslinde/src/deslinde/componentes.py` (nuevo): componentes físicos, intervalo ⌈P/techo⌉-⌊P/suelo⌋, clases («isla menor que un distrito», «isla indivisible mayor que el techo» con peldaño ② solo si ① no puede partirla, «isla entre suelo y techo» con peldaño ①, «reparto de K imposible») con su certificado, y reparto exacto de K (desviación máxima, suma de desviaciones y Hamilton como desempate; programación dinámica exacta) frente al declarado. Revisión de #1263 (T-666d): un reparto declarado que no suma K o cuyo K de una partición no se alcanza con los distritos permitidos de sus componentes (con las exenciones declaradas) falla cerrado con `COMPONENTES_DECLARADO_SUMA_K` o `COMPONENTES_DECLARADO_FUERA`; dentro del intervalo se respeta. Deslinde pasa a 1.6.0.
- `paquetes/deslinde/src/deslinde/formacion.py` 1.1.0: admite las exenciones por partición (techo solo con un distrito, D-83). Una partición de un distrito es la partición entera o el certificado de su clase. En islas, la exención municipal se compara por el código INE. `validar` pasa la partición al núcleo de reglas. Las instancias sin islas no cambian.
- `ddd_core/m04_formacion_global.py` 1.2.0: `componentes` en el informe y en el certificado, con qué exenciones declaradas quedan probadas, por tipo. Clasifica los componentes FÍSICOS de cada provincia o partición (también una isla en una provincia sin partir), no uno por partición, y para con el código si lo declarado no cabe.
- `herramientas/huella_checkpoint_motor.py` 1.4.0: `componentes.py` entra en la capa M04.
- `tests/test_t666_formacion_global.py` 1.1.0: las islas entran.
- Copias de las versiones anteriores en `legacy/`; `docs/MODULOS/M04_SOLUCION_INICIAL.md`; estudio en `docs/ESTUDIOS/T666B_DESLINDE_ENTRADAS/COMPONENTES.md`.

Pruebas:
- `tests/test_t666b_componentes.py` (22 tests; los 5 nuevos de T-666d fallan con el código anterior): bordes P = suelo y P = techo, declarado dentro y fuera, por partición con exenciones, y la ruta real de M04 sobre una provincia con isla sin partición.
- Baleares, con la formación global forzada en una copia del contrato: reparto exacto 7/1/2, igual al declarado. Las dos exenciones declaradas quedan probadas (Menorca, isla menor; Ibiza y Formentera, ①). PLAN en 20 s, `hard=0`.
- Las Palmas: reparto exacto 7/1/2 frente al declarado 8/1/1. Para Lanzarote y La Graciosa, el orden de D-268 da ① (2 distritos exentos de suelo, 0,288), no ② (D-83, 1 distrito exento de techo, 0,424); el planificador lo confirma y D-268 deroga D-83. Con lo declarado, PLAN en 88 s. Con el techo nominal 1,15, PLAN con los dos repartos; con el exacto, `hard=0`.
- Huellas de las 52 frente a `main` (montaje C, mismo entorno): **52 de 52 iguales**, Madrid y Málaga incluidas.

Modo de la 00: cambia la formación, así que va «Desde el principio». Los contratos con `physical_components` van con «Generar desde fuente territorial acreditada».

Riesgos: la formación global solo entra cuando la rápida se para o no repara; en islas, hoy no entra. El cambio de contrato de Las Palmas (8/1/1 → 7/1/2, ①; P08, P09 y P20) va en T-666c. La medición de aut04 y aut05 no se puede hacer: falta el seccionado INE 2023 en la nube.
