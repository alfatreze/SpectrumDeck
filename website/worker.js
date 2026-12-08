// Cloudflare Worker for SpectrumDeck marketing site + strict allowlisted download CORS proxy.
// Locks `/proxy` strictly to SpectrumDeck GitHub release downloads and the 14 curated homebrew game URLs,
// and delegates static routes to ASSETS.

const MAX_BYTES = 200 * 1024 * 1024;
const MAX_HOPS = 5;
const RELEASE_PATH = /^\/alfatreze\/SpectrumDeck\/releases\/download\/[^/]+\/[^/]+$/;
const RELEASE_REDIRECT_HOSTS = new Set([
  'objects.githubusercontent.com',
  'release-assets.githubusercontent.com',
]);

const ALLOWED_GAME_URLS = new Set([
  'https://spectrumcomputing.co.uk/pub/sinclair/games/a/AlterEgo.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0034458/OldTower(128K).tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0035155/ValleyOfRains.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030447/TheSwordOfIANNA(TomCat).tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/l/LalaPrologue.tzx.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0035157/Yazzie(128K).tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0034649/GLUF.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0036975/Angels.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0035158/Drift.tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/u/UwolQuestForMoney.tzx.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030034/Sgt.Helmet-TrainingDay(Eng).tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0034314/NixyTheGladeSprite.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0031994/Twinlight(128K).tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0032158/Egghead6-EggheadGoesToTown.tap.zip',
]);

const GAME_REDIRECT_HOSTS = new Set([
  'github.com',
  'objects.githubusercontent.com',
  'release-assets.githubusercontent.com',
  'zosya.net',
  'www.zosya.net',
  'www.mojontwins.com',
  'retrosouls.net',
  'spectrumcomputing.co.uk',
  'www.spectrumcomputing.co.uk',
  'retroworks.es',
  'www.retroworks.es',
  'archive.org',
]);

function isSafeHttpsUrl(u) {
  return u.protocol === 'https:' && !u.username && !u.password && !u.port;
}

function classifyFirstHop(u) {
  if (!isSafeHttpsUrl(u)) return null;
  if (u.hostname === 'github.com' && RELEASE_PATH.test(u.pathname)) return 'release';
  if (ALLOWED_GAME_URLS.has(u.href)) return 'game';
  return null;
}

function allowedRedirectHop(u, kind) {
  if (!isSafeHttpsUrl(u)) return false;
  if (kind === 'release') {
    return (
      (u.hostname === 'github.com' && RELEASE_PATH.test(u.pathname)) ||
      RELEASE_REDIRECT_HOSTS.has(u.hostname)
    );
  }
  if (kind === 'game') {
    return (
      GAME_REDIRECT_HOSTS.has(u.hostname) ||
      /^[a-z0-9-]+\.(?:us|ca)\.archive\.org$/i.test(u.hostname)
    );
  }
  return false;
}

function corsHeaders(request, env) {
  const list = (env?.ALLOWED_ORIGINS || '*')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
  const origin = request.headers.get('Origin');
  const secFetchSite = request.headers.get('Sec-Fetch-Site');
  const ok =
    list.includes('*') ||
    (origin && list.includes(origin)) ||
    (!origin && secFetchSite === 'same-origin');

  return {
    ok,
    headers: {
      'Access-Control-Allow-Origin': list.includes('*') ? '*' : ok ? origin || '*' : 'null',
      'Access-Control-Expose-Headers': 'Content-Length',
      Vary: 'Origin',
    },
  };
}

function fail(status, text, headers = {}) {
  return new Response(text, {
    status,
    headers: { 'Content-Type': 'text/plain; charset=utf-8', ...headers },
  });
}

async function handleProxy(request, env) {
  const c = corsHeaders(request, env);
  if (request.method === 'OPTIONS') {
    return new Response(null, {
      status: 204,
      headers: {
        ...c.headers,
        'Access-Control-Allow-Methods': 'GET, OPTIONS',
        'Access-Control-Max-Age': '86400',
      },
    });
  }
  if (request.method !== 'GET') return fail(405, 'GET only', c.headers);
  if (!c.ok) return fail(403, 'origin not allowed', c.headers);

  let target;
  try {
    target = new URL(new URL(request.url).searchParams.get('url'));
  } catch {
    return fail(400, 'missing or invalid url', c.headers);
  }

  const kind = classifyFirstHop(target);
  if (!kind) {
    return fail(
      403,
      'only SpectrumDeck GitHub release downloads and pinned homebrew games are proxied',
      c.headers,
    );
  }

  let res;
  for (let hop = 0; ; hop++) {
    try {
      res = await fetch(target, {
        redirect: 'manual',
        headers: { 'User-Agent': 'spectrumdeck-site-proxy' },
      });
    } catch {
      return fail(502, 'upstream host could not be reached', c.headers);
    }
    if (res.status < 300 || res.status > 399) break;
    const loc = res.headers.get('Location');
    if (!loc || hop >= MAX_HOPS) return fail(502, 'too many redirects', c.headers);
    target = new URL(loc, target);
    if (!allowedRedirectHop(target, kind)) {
      return fail(403, 'redirect left allowed download hosts', c.headers);
    }
  }

  if (!res.ok) {
    return fail(res.status === 404 ? 404 : 502, `upstream answered ${res.status}`, c.headers);
  }

  const len = Number(res.headers.get('Content-Length'));
  if (Number.isFinite(len) && len > MAX_BYTES) {
    return fail(413, 'file too large', c.headers);
  }

  return new Response(res.body, {
    status: 200,
    headers: {
      ...c.headers,
      'Content-Type': 'application/octet-stream',
      ...(Number.isFinite(len) && len > 0 ? { 'Content-Length': String(len) } : {}),
      'Cache-Control': 'public, max-age=3600',
    },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/proxy') {
      return handleProxy(request, env);
    }
    return env.ASSETS.fetch(request);
  },
};
