// /show?sid=XXX → /?sid=XXX 로 리다이렉트 (sid 파라미터 유지)
export async function onRequest(context) {
  const url = new URL(context.request.url);
  url.pathname = '/';
  return Response.redirect(url.toString(), 302);
}
