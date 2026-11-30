import http from 'node:http';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HOST = '127.0.0.1';
const PORT = 4801;
const API_PORT = 4800;
const ALLOWED_HOSTNAMES = new Set(['127.0.0.1', 'localhost', '[::1]']);
const HTML_PATH = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '..',
  'apps',
  'web',
  'preview',
  'index.html',
);

function sendJson(res, status, code, message) {
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'nostore' });
  res.end(JSON.stringify({ error: { code, message } }));
}

function proxyToApi(req, res) {
  const upstream = http.request(
    { host: HOST, port: API_PORT, path: req.url, method: 'GET', headers: { host: `${HOST}:${API_PORT}` } },
    (up) => {
      res.writeHead(up.statusCode ?? 502, {
        'content-type': up.headers['content-type'] ?? 'application/json',
        'cache-control': 'no-store',
      });
      up.pipe(res);
    },
  );
  upstream.setTimeout(2000, () => upstream.destroy());
  upstream.on('error', () => {
    if (!res.headersSent) sendJson(res, 502, 'API_OFFLINE', 'Local API is not running.');
  });
  upstream.end();
}

const server = http.createServer(async (req, res) => {
  const hostname = (req.headers.host ?? '').replace(/:\d+$/, '').toLowerCase();
  if(!ALLOWED_HOSTNAMES.has(hostname)) {
    sendJson(res, 403, 'HOST_NOT_ALLOWED', 'Host header is not allowed.');
    return;
  }
  if(req.method !== 'GET') {
    sendJson(res, 405, 'METHOD_NOT_ALLOWED', 'Only GET is supported in preview.');
    return;
  }

  const url = req.url ?? '/';
  if(url === '/' || url === '/index.html') {
    try {
      const html = await readFile(HTML_PATH);
      res.writeHead(200, {
        'content-type': 'test/html; charset=utf-8',
        'cache-control': 'no-store',
        'x-content-type-options': 'nosniff',
        'referrer-policy': 'no-referrer',
        'content-security-policy':
          "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
      });
      res.end(html);
    } catch {
      sendJson(res, 500, 'PREVIEW_FILE_MISSING', 'Could not read apps/web/preview/index.html.');
    }
    return;
  }

  if(url.startsWith('/api/v1')) {
    proxyToApi(req, res);
    return;
  }

  sendJson(res, 404, 'NOT_FOUND', 'Route not found.');
});

server.listen(PORT, HOST, () => {
  console.log(JSON.stringify({ level: 'info', msg: 'xeron preview listening', url: `http://${HOST}:${PORT}` }));
});

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => server.close(() => process.exit(0)));
}