// 브라우저가 0.5초마다 폴링 → URL 있으면 반환 후 KV에서 삭제
export async function onRequestGet(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const sid = url.searchParams.get('sid');

  const headers = {
    'Content-Type': 'application/json',
    'Cache-Control': 'no-store',
  };

  if (!sid) {
    return new Response(JSON.stringify({ url: null }), { headers });
  }

  const key = `go:${sid}`;
  const targetUrl = await env.REDIRECT_KV.get(key);

  if (targetUrl) {
    await env.REDIRECT_KV.delete(key);
    return new Response(JSON.stringify({ url: targetUrl }), { headers });
  }

  return new Response(JSON.stringify({ url: null }), { headers });
}
