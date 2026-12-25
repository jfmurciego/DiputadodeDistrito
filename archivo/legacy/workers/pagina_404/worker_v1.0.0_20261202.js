// PROYECTO: Diputado de Distrito · COMPONENTE: Worker de página 404 propia y carpetas delante de R2 (T-661, D-262; REDISENO_R2 §1.3 opción B)
// VERSIÓN: 1.0.0 · FECHA: 2026-12-02 · ESTADO: candidato, sin desplegar · ANTERIOR: ninguna (fichero nuevo)
// FUNCIÓN: sirve el sitio del bucket R2 (binding SITIO): carpeta -> index.html, «/mapa» -> 301 a «/mapa/», y si no existe
// devuelve una 404 en español con noindex. No lee ni guarda IP, user-agent ni cookies; no escribe en logs.
export const PAGINA_404 = `<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Página no encontrada · Diputado de Distrito</title>
<style>body{font:18px/1.5 system-ui,sans-serif;max-width:34rem;margin:15vh auto;padding:0 16px}a{color:#0b5cad}</style></head>
<body><h1>No encontramos esta página</h1>
<p>La dirección no existe o ha cambiado de sitio. Puedes volver a la <a href="/">portada</a> o abrir el <a href="/mapa/">mapa</a>.</p>
</body></html>`;

const CABECERAS = { "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer" };

export function claveDe(ruta) {
  if (ruta.endsWith("/")) return ruta.slice(1) + "index.html";
  return ruta.slice(1);
}

export async function manejar(request, env) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response(null, { status: 405, headers: { Allow: "GET, HEAD", ...CABECERAS } });
  }
  const url = new URL(request.url);
  let ruta;
  try { ruta = decodeURIComponent(url.pathname); } catch (_) { ruta = ""; }
  if (!ruta.startsWith("/") || ruta.includes("..")) return noEncontrada(request);
  // «/mapa» (sin barra ni punto) -> «/mapa/»
  if (!ruta.endsWith("/") && !/\.[A-Za-z0-9]+$/.test(ruta)) {
    return new Response(null, { status: 301, headers: { Location: ruta + "/" + url.search, ...CABECERAS } });
  }
  const objeto = await env.SITIO.get(claveDe(ruta));
  if (!objeto) return noEncontrada(request);
  const cabeceras = new Headers(CABECERAS);
  if (objeto.httpMetadata?.contentType) cabeceras.set("Content-Type", objeto.httpMetadata.contentType);
  if (objeto.httpEtag) cabeceras.set("ETag", objeto.httpEtag);
  return new Response(request.method === "HEAD" ? null : objeto.body, { status: 200, headers: cabeceras });
}

function noEncontrada(request) {
  return new Response(request.method === "HEAD" ? null : PAGINA_404, {
    status: 404,
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", ...CABECERAS },
  });
}

export default { fetch: (request, env) => manejar(request, env) };
