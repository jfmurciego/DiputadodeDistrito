// PROYECTO: Diputado de Distrito · COMPONENTE: Worker de página 404 propia y carpetas delante de R2 (T-661, D-262; REDISENO_R2 §1.3 opción B)
// VERSIÓN: 1.1.0 · FECHA: 2026-12-18 · ESTADO: candidato, sin desplegar · ANTERIOR: archivo/legacy/workers/pagina_404/worker_v1.0.0_20261202.js
// CAMBIOS 1.1.0 (M-A6-06, auditoría 18-12): cabeceras de seguridad en toda respuesta (CSP limitada a frame-ancestors/base-uri/object-src, X-Frame-Options, Permissions-Policy);
//   los objetos de R2 reenvían Cache-Control, Content-Encoding y ETag y atienden Range (206, Content-Range, Accept-Ranges) y If-None-Match (304).
// La política con script-src va en el <meta> de cada página de la V4 (web/visor/v4): este Worker también sirve V1-V3, el visor técnico y los documentos, con scripts en línea
// que un script-src 'self' en la cabecera rompería. El HSTS no se pone aquí: es una regla de Cloudflare (ver wrangler.toml).
// FUNCIÓN: sirve el sitio del bucket R2 (binding SITIO): carpeta -> index.html, «/mapa» -> 301 a «/mapa/», y si no existe
// devuelve una 404 en español con noindex. No lee ni guarda IP, user-agent ni cookies; no escribe en logs.
export const PAGINA_404 = `<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Página no encontrada · Diputado de Distrito</title>
<style>body{font:18px/1.5 system-ui,sans-serif;max-width:34rem;margin:15vh auto;padding:0 16px}a{color:#0b5cad}</style></head>
<body><h1>No encontramos esta página</h1>
<p>La dirección no existe o ha cambiado de sitio. Puedes volver a la <a href="/">portada</a> o abrir el <a href="/mapa/">mapa</a>.</p>
</body></html>`;

// frame-ancestors 'self' (y no 'none'): web/visor/v2/index.html incrusta /nacional/ en un iframe del mismo sitio.
export const CABECERAS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "X-Frame-Options": "SAMEORIGIN",
  "Content-Security-Policy": "frame-ancestors 'self'; base-uri 'self'; object-src 'none'",
  "Permissions-Policy": "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
};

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
  // R2 resuelve Range e If-None-Match/If-Match desde las cabeceras de la petición: con condición no cumplida devuelve el objeto sin cuerpo (304).
  const objeto = await env.SITIO.get(claveDe(ruta), { range: request.headers, onlyIf: request.headers });
  if (!objeto) return noEncontrada(request);
  const cabeceras = new Headers(CABECERAS), meta = objeto.httpMetadata || {};
  if (meta.contentType) cabeceras.set("Content-Type", meta.contentType);
  if (meta.cacheControl) cabeceras.set("Cache-Control", meta.cacheControl);
  if (meta.contentEncoding) cabeceras.set("Content-Encoding", meta.contentEncoding);
  if (objeto.httpEtag) cabeceras.set("ETag", objeto.httpEtag);
  cabeceras.set("Accept-Ranges", "bytes");
  if (!objeto.body) return new Response(null, { status: 304, headers: cabeceras });
  let status = 200;
  if (objeto.range && request.headers.get("Range") !== null) {
    const r = objeto.range, total = objeto.size;
    const ini = r.suffix !== undefined ? Math.max(0, total - r.suffix) : (r.offset ?? 0);
    const fin = r.end !== undefined ? r.end : r.suffix !== undefined ? total - 1 : r.length !== undefined ? ini + r.length - 1 : total - 1;
    cabeceras.set("Content-Range", `bytes ${ini}-${fin}/${total}`);
    status = 206;
  }
  return new Response(request.method === "HEAD" ? null : objeto.body, { status, headers: cabeceras });
}

function noEncontrada(request) {
  return new Response(request.method === "HEAD" ? null : PAGINA_404, {
    status: 404,
    headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", ...CABECERAS },
  });
}

export default { fetch: (request, env) => manejar(request, env) };
