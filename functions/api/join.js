// 새 세션 ID 발급 (자동화 앱에서 사용)
function randomHex(bytes) {
  const arr = new Uint8Array(bytes);
  crypto.getRandomValues(arr);
  return Array.from(arr).map(b => b.toString(16).padStart(2, '0')).join('');
}

export async function onRequestPost(context) {
  const { env } = context;
  const sid = randomHex(4);
  await env.REDIRECT_KV.put(`session:${sid}`, String(Date.now()), { expirationTtl: 600 });
  return new Response(JSON.stringify({ sid }), {
    headers: { 'Content-Type': 'application/json' },
  });
}
