import planner from '../docs/assets/planner.js';

const origin = 'https://koyu-ch.github.io';
const routes = new Set(['plan', 'revise', 'prices', 'recommendations', 'stay']);
const maxBytes = 80_000;

export default {
  async fetch(request) {
    const { pathname } = new URL(request.url);
    const route = pathname.startsWith('/api/') && pathname.slice(5);
    if (!routes.has(route)) return new Response('Not found', { status: 404 });
    if (request.headers.get('Origin') !== origin) {
      return new Response('Forbidden', { status: 403 });
    }

    const headers = {
      'Access-Control-Allow-Origin': origin,
      'Vary': 'Origin',
      'Cache-Control': 'no-store'
    };
    const errorResponse = (error, status) => Response.json({ error }, { status, headers });
    if (request.method === 'OPTIONS') {
      headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS';
      headers['Access-Control-Allow-Headers'] = 'Content-Type';
      return new Response(null, { status: 204, headers });
    }
    if (request.method !== 'POST') return errorResponse('只支援 POST。', 405);
    if (!request.headers.get('Content-Type')?.toLowerCase().startsWith('application/json')) {
      return errorResponse('請提供 JSON 格式。', 415);
    }
    if (!request.body) return errorResponse('缺少查詢資料。', 400);

    const reader = request.body.getReader();
    const decoder = new TextDecoder();
    let input = '';
    let size = 0;
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        size += value.byteLength;
        if (size > maxBytes) {
          await reader.cancel();
          return errorResponse('要求過大。', 413);
        }
        input += decoder.decode(value, { stream: true });
      }
      input += decoder.decode();
      const response = await planner.fetch(new Request(request.url, { method: 'POST', body: input }));
      headers['Content-Type'] = 'application/json; charset=utf-8';
      return new Response(response.body, { status: response.status, headers });
    } catch {
      return errorResponse('服務未能完成查詢，請稍後重試。', 502);
    }
  }
};
