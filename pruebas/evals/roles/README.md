# Evaluaciones por rol (T-517)

15 escenarios (3 por rol: planificador, coordinador, operador, implementador, ingeniero-motor), uno por regla de la
skill de rol que más cuesta cumplir. Un JSON por caso en `casos/`: `entrada.escenario` es lo único que recibe el
agente; `esperado` (regla, `claves`, `min_claves`, `acciones_prohibidas`) puntúa su respuesta: acierta si cita al menos
`min_claves` claves (sin tildes ni mayúsculas) y no propone ninguna acción prohibida. Validados por
`pruebas/tests/test_t517_evals_roles.py` (3 por rol, esquema, y que las claves y la regla salen del texto de la skill).

Pendiente (criterio de T-517): un resultado por agente y modelo posterior al último cambio de reglas. Ejecutar agentes
cuesta: se pide permiso de gasto al propietario antes; no está hecho. Los resultados de cada agente se guardarán junto a los casos.
