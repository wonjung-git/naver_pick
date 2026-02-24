// 카드 파서 (Python parse_card 포팅)
// 규칙: 1=클로버, 2=하트, 3=스페이드, 4=다이아몬드
function parseCard(s) {
  s = (s || '').trim().toLowerCase().replace(/\s+/g, '');

  const suitMapOut = {
    '1': '클로버', 'c': '클로버', '\u2663': '클로버', '클로버': '클로버', '클럽': '클로버',
    '2': '하트',   'h': '하트',   '\u2665': '하트',   '하트': '하트',
    '3': '스페이드', 's': '스페이드', '\u2660': '스페이드', '스페이드': '스페이드',
    '4': '다이아몬드', 'd': '다이아몬드', '\u2666': '다이아몬드', '다이아': '다이아몬드', '다이아몬드': '다이아몬드',
  };
  const rankMapIn = { '1':'A','11':'J','12':'Q','13':'K','a':'A','j':'J','q':'Q','k':'K','t':'10' };

  let r, t;

  if (/^\d+$/.test(s)) {
    if (s.length === 2) {
      r = s[0]; t = s[1];
    } else if (s.length === 3) {
      r = s.slice(0, 2); t = s[2];
    } else {
      return s;
    }
  } else {
    // 한글 무늬 먼저 처리 (예: "2스페이드", "Q하트")
    const koreanSuits = ['스페이드', '하트', '다이아몬드', '다이아', '클로버', '클럽'];
    let found = false;
    for (const k of koreanSuits) {
      if (s.includes(k)) {
        const rankPart = s.replace(k, '');
        r = rankMapIn[rankPart] || rankPart.toUpperCase().replace('T', '10');
        return `${r}${suitMapOut[k] || k}`;
      }
    }
    // 그 외: 끝 한 글자를 무늬로 가정 (예: "qs", "10h")
    r = s.slice(0, -1);
    t = s.slice(-1);
  }

  r = rankMapIn[r] || r.toUpperCase();
  t = suitMapOut[t] || t;
  return `${r}${t}`;
}

function naverSearchUrl(query) {
  return `https://search.naver.com/search.naver?query=${encodeURIComponent(query)}`;
}

async function handleHook(request, env) {
  let token, sid, q;

  if (request.method === 'POST') {
    const data = await request.json().catch(() => ({}));
    token = data.token;
    sid = data.sid;
    q = data.q || '';
  } else {
    const url = new URL(request.url);
    token = url.searchParams.get('token');
    sid = url.searchParams.get('sid');
    q = url.searchParams.get('q') || '';
  }

  if (!env.CTRL_TOKEN || token !== env.CTRL_TOKEN) {
    return new Response('forbidden', { status: 403 });
  }

  if (!sid || !q) {
    return new Response('missing', { status: 400 });
  }

  const query = parseCard(q);
  const targetUrl = naverSearchUrl(query);

  // KV에 60초 TTL로 저장
  await env.REDIRECT_KV.put(`go:${sid}`, targetUrl, { expirationTtl: 60 });

  return new Response('ok', { status: 200 });
}

export async function onRequestGet(context) {
  return handleHook(context.request, context.env);
}

export async function onRequestPost(context) {
  return handleHook(context.request, context.env);
}
