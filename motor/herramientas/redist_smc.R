# PROYECTO: Diputado de Distrito
# COMPONENTE: SMC de redist para la comparativa (T-777)
# VERSIÓN: 1.0.0
# FECHA: 2026-12-11
# ESTADO: candidato (sin ejecutar: la sesión de desarrollo no tiene R; se prueba la primera vez donde haya R)
# ANTERIOR: ninguna (fichero nuevo)
# USO: Rscript redist_smc.R DIR K TOLERANCIA SIMULACIONES SEMILLA
#   DIR trae nodos.csv (id, poblacion) y aristas.csv (u, v); escribe DIR/asignacion.csv (id, distrito).
#   Sale con 3 si falta el paquete redist; con 2 si los argumentos o las entradas no son válidos.
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 5) quit(status = 2)
if (!requireNamespace("redist", quietly = TRUE)) quit(status = 3)
dir <- args[1]; k <- as.integer(args[2]); tol <- as.numeric(args[3])
nsims <- as.integer(args[4]); semilla <- as.integer(args[5])
nodos <- read.csv(file.path(dir, "nodos.csv"), stringsAsFactors = FALSE)
aristas <- read.csv(file.path(dir, "aristas.csv"), stringsAsFactors = FALSE)
if (nrow(nodos) == 0 || is.na(k) || k < 1) quit(status = 2)
# Lista de adyacencia de redist: índices desde 0, un vector por nodo.
pos <- setNames(seq_len(nrow(nodos)) - 1L, nodos$id)
adj <- lapply(seq_len(nrow(nodos)), function(i) integer(0))
for (i in seq_len(nrow(aristas))) {
  u <- pos[[as.character(aristas$u[i])]]; v <- pos[[as.character(aristas$v[i])]]
  adj[[u + 1L]] <- c(adj[[u + 1L]], v)
  adj[[v + 1L]] <- c(adj[[v + 1L]], u)
}
set.seed(semilla)
mapa <- redist::redist_map(data.frame(id = nodos$id, pop = nodos$poblacion), ndists = k, pop_tol = tol,
                           total_pop = pop, adj = adj)
sims <- redist::redist_smc(mapa, nsims = nsims, silent = TRUE)
plan <- redist::get_plans_matrix(sims)[, 1L]
write.csv(data.frame(id = nodos$id, distrito = as.integer(plan)), file.path(dir, "asignacion.csv"), row.names = FALSE)
