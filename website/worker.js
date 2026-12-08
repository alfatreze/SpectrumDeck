// Cloudflare Worker for SpectrumDeck marketing site + strict allowlisted download CORS proxy.
// Locks `/proxy` strictly to SpectrumDeck GitHub release downloads and the 52 curated homebrew game URLs,
// routes HTML/oEmbed/metadata endpoints cleanly for browsers and social crawlers, and delegates static assets to ASSETS.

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
  'https://spectrumcomputing.co.uk/pub/sinclair/games/c/CherilPerils.tzx.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/s/SirAbabol.tzx.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030110/Ninjajar!_V1.1(128K)(en).tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/n/NanakoDescendsToHell.tzx.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0028044/RamiroElVampiro(EN)(2016).tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/c/CherilOfTheBosque.tzx.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/c/CherilTheGoddessV2.0.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030044/Cadaverion(EN).tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/z/ZombieCalaveraPrologue.tzx.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030327/JetPaco.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030084/Dreamwalker(128K).tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030156/MultiDude(SpectrumAY).tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030290/Tourmaline.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030064/LosAmoresDeBrunilda(128K)(EN).tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/g/GommyDefensorMedieval_2.tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/g/Genesis-DawnOfANewDay.tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/t/TeodoroNoSabeVolar.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0035160/JustAGal.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0037956/TravelThroughTimeVol1-NorthernLights.tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/e/EggheadInSpace.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0015866/Egghead4-EggheadEntertains(BUGFIX).tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/e/Egghead5-EggheadRoundTheMed.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030391/jubbles.tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/a/Albatrossity.tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/f/FarmerJackAndTheHedgeMonkeys.tzx.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030377/Ooze.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0035113/NixyAndTheSeedsOfDoom.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030103/ElStompo.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030368/CastleCapers.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030446/BiscuitsInHell.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0030380/CodeZero.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0031490/PixelQuest2000.tap.zip',
  'https://spectrumcomputing.co.uk/pub/sinclair/games/r/RequestInPeace.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0031491/RetroForce(128K).tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0035163/OrderOfSleepingDragon.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0036516/Marsmare-Alienation.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0039505/COINZAreMine.tap.zip',
  'https://spectrumcomputing.co.uk/zxdb/sinclair/entries/0045452/ShadowFields.tap.zip',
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

function resolveAssetPath(pathname) {
  if (pathname === '/') return '/index.html';
  if (pathname === '/games' || pathname === '/games/') return '/games.html';
  return pathname;
}

async function handleAsset(request, url, env) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method not allowed', { status: 405 });
  }

  const assetUrl = new URL(url.href);
  assetUrl.pathname = resolveAssetPath(url.pathname);

  const assetRequest =
    request.method === 'HEAD'
      ? new Request(assetUrl.toString(), { method: 'GET', headers: request.headers })
      : new Request(assetUrl.toString(), request);

  const upstream = await env.ASSETS.fetch(assetRequest);
  const headers = new Headers(upstream.headers);

  headers.set('X-Content-Type-Options', 'nosniff');
  headers.set('Referrer-Policy', 'strict-origin-when-cross-origin');

  if (assetUrl.pathname === '/oembed.json' || assetUrl.pathname === '/oembed-games.json') {
    headers.set('Content-Type', 'application/json; charset=utf-8');
    headers.set('Cache-Control', 'public, max-age=3600');
  } else if (assetUrl.pathname === '/site.webmanifest') {
    headers.set('Content-Type', 'application/manifest+json; charset=utf-8');
  }

  if (url.hostname.endsWith('.workers.dev')) {
    headers.set('X-Robots-Tag', 'noindex, nofollow');
  }

  return new Response(request.method === 'HEAD' ? null : upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers,
  });
}

const MAX_SUBSCRIBE_BYTES = 4096;
const SUBSCRIBE_RATE_LIMIT_MAX = 8;
const SUBSCRIBE_RATE_LIMIT_TTL = 600;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function jsonResponse(status, payload, headers = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      ...headers,
    },
  });
}

async function sha256Hex(value) {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

async function handleSubscribe(request, env) {
  const c = corsHeaders(request, env);
  const baseHeaders = {
    ...c.headers,
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
  };

  if (request.method === 'OPTIONS') {
    return new Response(null, {
      status: 204,
      headers: {
        ...baseHeaders,
        'Access-Control-Allow-Methods': 'POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type',
        'Access-Control-Max-Age': '86400',
      },
    });
  }

  if (!c.ok) {
    return jsonResponse(403, { ok: false, error: 'Origin not allowed.' }, c.headers);
  }
  if (request.method !== 'POST') {
    return jsonResponse(405, { ok: false, error: 'Method not allowed.' }, c.headers);
  }

  const contentLength = Number(request.headers.get('Content-Length'));
  if (Number.isFinite(contentLength) && contentLength > MAX_SUBSCRIBE_BYTES) {
    return jsonResponse(413, { ok: false, error: 'Request body too large.' }, c.headers);
  }

  let raw;
  try {
    raw = await request.text();
  } catch {
    return jsonResponse(400, { ok: false, error: 'Could not read request body.' }, c.headers);
  }

  if (new TextEncoder().encode(raw).byteLength > MAX_SUBSCRIBE_BYTES) {
    return jsonResponse(413, { ok: false, error: 'Request body too large.' }, c.headers);
  }

  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    return jsonResponse(400, { ok: false, error: 'Invalid JSON body.' }, c.headers);
  }

  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return jsonResponse(400, { ok: false, error: 'Invalid JSON body.' }, c.headers);
  }

  const honeypot = String(body.company || body.website || '').trim();
  if (honeypot) {
    return jsonResponse(200, { ok: true, message: "Thanks — you're on the list!" }, c.headers);
  }

  const email = String(body.email || '').trim().toLowerCase();
  if (!email || email.length > 254 || !EMAIL_RE.test(email)) {
    return jsonResponse(400, { ok: false, error: 'Please enter a valid email address.' }, c.headers);
  }

  if (!env?.TAU_OMEGA_SUBSCRIBERS) {
    return jsonResponse(503, { ok: false, error: 'Subscription service is unavailable.' }, c.headers);
  }

  const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
  const rlKey = `rl:${await sha256Hex(ip)}`;
  const attempts = Number(await env.TAU_OMEGA_SUBSCRIBERS.get(rlKey)) || 0;
  if (attempts >= SUBSCRIBE_RATE_LIMIT_MAX) {
    return jsonResponse(
      429,
      { ok: false, error: 'Too many requests. Please try again in a few minutes.' },
      c.headers,
    );
  }
  await env.TAU_OMEGA_SUBSCRIBERS.put(rlKey, String(attempts + 1), {
    expirationTtl: SUBSCRIBE_RATE_LIMIT_TTL,
  });

  const key = `sub:${email}`;
  const existing = await env.TAU_OMEGA_SUBSCRIBERS.get(key);
  if (existing) {
    return jsonResponse(
      200,
      {
        ok: true,
        alreadySubscribed: true,
        message: "You're already on the list — we'll email you when Tau Omega launches.",
      },
      c.headers,
    );
  }

  await env.TAU_OMEGA_SUBSCRIBERS.put(
    key,
    JSON.stringify({
      email,
      source: 'spectrumdeck-tau-omega',
      subscribedAt: new Date().toISOString(),
      country: request.cf?.country || '',
    }),
  );

  return jsonResponse(
    200,
    {
      ok: true,
      alreadySubscribed: false,
      message: "You're on the list! We'll send one email when Tau Omega is ready.",
    },
    c.headers,
  );
}

const UMAMI_SCRIPT_URL = 'https://cloud.umami.is/script.js';
const UMAMI_SEND_URL = 'https://gateway.umami.is/api/send';
const MAX_UMAMI_BYTES = 16384;

async function handleUmamiScript(request, ctx) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return fail(405, 'GET only');
  }

  const cache = caches.default;
  const cacheKey = new Request(request.url, { method: 'GET' });
  let cached = await cache.match(cacheKey);

  if (!cached) {
    let upstream;
    try {
      upstream = await fetch(UMAMI_SCRIPT_URL, {
        cf: { cacheTtlByStatus: { '200-299': 3600, '400-599': 0 } },
      });
    } catch {
      return fail(502, 'analytics script unavailable');
    }
    if (!upstream.ok) {
      return fail(502, `upstream answered ${upstream.status}`);
    }
    const body = await upstream.text();
    cached = new Response(body, {
      status: 200,
      headers: {
        'Content-Type': 'application/javascript; charset=utf-8',
        'Cache-Control': 'public, max-age=3600, stale-while-revalidate=86400',
        'X-Content-Type-Options': 'nosniff',
      },
    });
    if (ctx && typeof ctx.waitUntil === 'function') {
      ctx.waitUntil(cache.put(cacheKey, cached.clone()));
    }
  }

  if (request.method === 'HEAD') {
    return new Response(null, { status: cached.status, headers: cached.headers });
  }
  return cached;
}

async function handleUmamiSend(request, env) {
  const c = corsHeaders(request, env);
  if (request.method === 'OPTIONS') {
    return new Response(null, {
      status: 204,
      headers: {
        ...c.headers,
        'Access-Control-Allow-Methods': 'POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, x-umami-cache',
        'Access-Control-Max-Age': '86400',
      },
    });
  }
  if (request.method !== 'POST') return fail(405, 'POST only', c.headers);
  if (!c.ok) return fail(403, 'origin not allowed', c.headers);

  const contentLength = Number(request.headers.get('Content-Length'));
  if (Number.isFinite(contentLength) && contentLength > MAX_UMAMI_BYTES) {
    return fail(413, 'payload too large', c.headers);
  }

  let body;
  try {
    body = await request.text();
  } catch {
    return fail(400, 'invalid body', c.headers);
  }
  if (new TextEncoder().encode(body).byteLength > MAX_UMAMI_BYTES) {
    return fail(413, 'payload too large', c.headers);
  }

  const forwardHeaders = new Headers({
    'Content-Type': request.headers.get('Content-Type') || 'application/json',
  });
  const ua = request.headers.get('User-Agent');
  if (ua) forwardHeaders.set('User-Agent', ua);
  const lang = request.headers.get('Accept-Language');
  if (lang) forwardHeaders.set('Accept-Language', lang);
  const umamiCache = request.headers.get('x-umami-cache');
  if (umamiCache) forwardHeaders.set('x-umami-cache', umamiCache);
  const clientIp = request.headers.get('CF-Connecting-IP');
  if (clientIp) forwardHeaders.set('X-Forwarded-For', clientIp);

  let upstream;
  try {
    upstream = await fetch(UMAMI_SEND_URL, {
      method: 'POST',
      headers: forwardHeaders,
      body,
    });
  } catch {
    return fail(502, 'analytics gateway unavailable', c.headers);
  }

  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      ...c.headers,
      'Content-Type': upstream.headers.get('Content-Type') || 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
    },
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === '/u/t.js') {
      return handleUmamiScript(request, ctx);
    }
    if (url.pathname === '/u/api/send') {
      return handleUmamiSend(request, env);
    }
    if (url.pathname === '/api/subscribe') {
      return handleSubscribe(request, env);
    }
    if (url.pathname === '/proxy') {
      return handleProxy(request, env);
    }
    return handleAsset(request, url, env);
  },
};
