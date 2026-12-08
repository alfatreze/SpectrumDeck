// Local dev server for SpectrumDeck website:
// - Serves static files under website/ with HTTP Range (206) support for MP4 videos
// - Maps / and /games (and /games/) cleanly to index.html and games.html
// - Provides GET /proxy?url=... strictly allowlisted to SpectrumDeck GitHub releases & 52 pinned homebrew games

import { createReadStream, readFileSync } from 'node:fs';
import { stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { extname, resolve, sep } from 'node:path';
import { Readable } from 'node:stream';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(fileURLToPath(new URL('.', import.meta.url)));
const HOST = process.env.HOST || '127.0.0.1';
const PORT = Number(process.env.PORT || 4173);

const MAX_BYTES = 200 * 1024 * 1024;
const MAX_HOPS = 5;
const RELEASE_PATH = /^\/alfatreze\/SpectrumDeck\/releases\/download\/[^/]+\/[^/]+$/;
const RELEASE_REDIRECT_HOSTS = new Set([
  'objects.githubusercontent.com',
  'release-assets.githubusercontent.com',
]);

const PINNED_GAME_URLS = [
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
];

function loadAllowedGameUrls() {
  const urls = new Set(PINNED_GAME_URLS);
  try {
    const raw = readFileSync(resolve(ROOT, 'data/homebrew-games.json'), 'utf8');
    const parsed = JSON.parse(raw);
    for (const game of parsed?.games || []) {
      if (typeof game?.downloadUrl === 'string' && game.downloadUrl.startsWith('https://')) {
        urls.add(game.downloadUrl);
      }
    }
  } catch (err) {
    console.warn('Could not load data/homebrew-games.json for proxy allowlist:', err?.message || err);
  }
  return urls;
}

const ALLOWED_GAME_URLS = loadAllowedGameUrls();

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

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.tsv': 'text/tab-separated-values; charset=utf-8',
  '.bin': 'application/octet-stream',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.otf': 'font/otf',
  '.woff2': 'font/woff2',
  '.mp4': 'video/mp4',
  '.zip': 'application/zip',
  '.wasm': 'application/wasm',
  '.txt': 'text/plain; charset=utf-8',
};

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

function corsHeaders(req) {
  const origin = req.headers.origin;
  return {
    'Access-Control-Allow-Origin': origin || '*',
    'Access-Control-Expose-Headers': 'Content-Length',
    Vary: 'Origin',
  };
}

function sendText(res, status, text, extraHeaders = {}) {
  res.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8', ...extraHeaders });
  res.end(text);
}

async function handleProxy(req, res, reqUrl) {
  const cors = corsHeaders(req);
  if (req.method === 'OPTIONS') {
    res.writeHead(204, {
      ...cors,
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Max-Age': '86400',
    });
    res.end();
    return;
  }
  if (req.method !== 'GET') {
    sendText(res, 405, 'GET only', cors);
    return;
  }

  let target;
  try {
    target = new URL(reqUrl.searchParams.get('url') || '');
  } catch {
    sendText(res, 400, 'missing or invalid url', cors);
    return;
  }

  const kind = classifyFirstHop(target);
  if (!kind) {
    sendText(
      res,
      403,
      'only SpectrumDeck GitHub release downloads and pinned homebrew games are proxied',
      cors,
    );
    return;
  }

  let upstream;
  for (let hop = 0; ; hop += 1) {
    try {
      upstream = await fetch(target, {
        redirect: 'manual',
        headers: { 'User-Agent': 'spectrumdeck-dev-proxy' },
      });
    } catch {
      sendText(res, 502, 'upstream host could not be reached', cors);
      return;
    }

    if (upstream.status < 300 || upstream.status > 399) break;
    const loc = upstream.headers.get('Location');
    if (!loc || hop >= MAX_HOPS) {
      sendText(res, 502, 'too many redirects', cors);
      return;
    }
    target = new URL(loc, target);
    if (!allowedRedirectHop(target, kind)) {
      sendText(res, 403, 'redirect left allowed download hosts', cors);
      return;
    }
  }

  if (!upstream.ok) {
    sendText(res, upstream.status === 404 ? 404 : 502, `upstream answered ${upstream.status}`, cors);
    return;
  }

  const len = Number(upstream.headers.get('Content-Length'));
  if (Number.isFinite(len) && len > MAX_BYTES) {
    sendText(res, 413, 'file too large', cors);
    return;
  }

  const headers = {
    ...cors,
    'Content-Type': 'application/octet-stream',
    'Cache-Control': 'public, max-age=3600',
  };
  if (Number.isFinite(len) && len > 0) {
    headers['Content-Length'] = String(len);
  }

  res.writeHead(200, headers);
  if (upstream.body) {
    Readable.fromWeb(upstream.body).pipe(res);
  } else {
    res.end();
  }
}

async function handleStatic(req, res, reqUrl) {
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    sendText(res, 405, 'Method not allowed');
    return;
  }

  let pathname;
  try {
    pathname = decodeURIComponent(reqUrl.pathname);
  } catch {
    sendText(res, 400, 'Malformed URI');
    return;
  }

  if (pathname === '/') pathname = '/index.html';
  if (pathname === '/games' || pathname === '/games/') pathname = '/games.html';

  const relPath = pathname.replace(/^\/+/, '');
  const fullPath = resolve(ROOT, relPath);

  if (fullPath !== ROOT && !fullPath.startsWith(ROOT + sep)) {
    sendText(res, 403, 'Forbidden');
    return;
  }

  let info;
  try {
    info = await stat(fullPath);
    if (info.isDirectory()) {
      sendText(res, 404, 'Not found');
      return;
    }
  } catch {
    sendText(res, 404, 'Not found');
    return;
  }

  const contentType = MIME_TYPES[extname(fullPath).toLowerCase()] || 'application/octet-stream';
  const size = info.size;
  const rangeHeader = req.headers.range;

  if (rangeHeader && size > 0) {
    const match = /^bytes=(\d*)-(\d*)$/.exec(rangeHeader.trim());
    if (!match) {
      res.writeHead(416, { 'Content-Range': `bytes */${size}` });
      res.end();
      return;
    }

    let start = match[1] ? Number(match[1]) : 0;
    let end = match[2] ? Number(match[2]) : size - 1;
    if (!match[1] && match[2]) {
      start = Math.max(0, size - Number(match[2]));
      end = size - 1;
    }

    if (
      !Number.isInteger(start) ||
      !Number.isInteger(end) ||
      start < 0 ||
      end >= size ||
      start > end
    ) {
      res.writeHead(416, { 'Content-Range': `bytes */${size}` });
      res.end();
      return;
    }

    const chunkSize = end - start + 1;
    res.writeHead(206, {
      'Content-Type': contentType,
      'Content-Range': `bytes ${start}-${end}/${size}`,
      'Accept-Ranges': 'bytes',
      'Content-Length': String(chunkSize),
      'X-Content-Type-Options': 'nosniff',
    });

    if (req.method === 'HEAD') {
      res.end();
      return;
    }
    createReadStream(fullPath, { start, end }).pipe(res);
    return;
  }

  res.writeHead(200, {
    'Content-Type': contentType,
    'Accept-Ranges': 'bytes',
    'Content-Length': String(size),
    'X-Content-Type-Options': 'nosniff',
  });

  if (req.method === 'HEAD') {
    res.end();
    return;
  }
  createReadStream(fullPath).pipe(res);
}

const MAX_SUBSCRIBE_BYTES = 4096;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function sendJson(res, status, payload, extraHeaders = {}) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    ...extraHeaders,
  });
  res.end(JSON.stringify(payload));
}

function readLimitedBody(req, maxBytes) {
  return new Promise((resolveBody, rejectBody) => {
    const chunks = [];
    let total = 0;
    let settled = false;

    req.on('data', (chunk) => {
      if (settled) return;
      total += chunk.length;
      if (total > maxBytes) {
        settled = true;
        req.destroy();
        rejectBody(Object.assign(new Error('Body too large'), { code: 'PAYLOAD_TOO_LARGE' }));
        return;
      }
      chunks.push(chunk);
    });

    req.on('end', () => {
      if (settled) return;
      settled = true;
      resolveBody(Buffer.concat(chunks).toString('utf8'));
    });

    req.on('error', (err) => {
      if (settled) return;
      settled = true;
      rejectBody(err);
    });
  });
}

async function handleSubscribe(req, res) {
  const cors = corsHeaders(req);
  if (req.method === 'OPTIONS') {
    res.writeHead(204, {
      ...cors,
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Max-Age': '86400',
    });
    res.end();
    return;
  }

  if (req.method !== 'POST') {
    sendJson(res, 405, { ok: false, error: 'Method not allowed.' }, cors);
    return;
  }

  const contentLength = Number(req.headers['content-length']);
  if (Number.isFinite(contentLength) && contentLength >= MAX_SUBSCRIBE_BYTES) {
    sendJson(res, 413, { ok: false, error: 'Request body too large.' }, cors);
    return;
  }

  let raw;
  try {
    raw = await readLimitedBody(req, MAX_SUBSCRIBE_BYTES - 1);
  } catch (err) {
    if (err?.code === 'PAYLOAD_TOO_LARGE') {
      sendJson(res, 413, { ok: false, error: 'Request body too large.' }, cors);
      return;
    }
    sendJson(res, 400, { ok: false, error: 'Could not read request body.' }, cors);
    return;
  }

  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    sendJson(res, 400, { ok: false, error: 'Invalid JSON body.' }, cors);
    return;
  }

  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    sendJson(res, 400, { ok: false, error: 'Invalid JSON body.' }, cors);
    return;
  }

  const honeypot = String(body.company || body.website || '').trim();
  if (honeypot) {
    sendJson(res, 200, { ok: true, message: "Thanks — you're on the list!" }, cors);
    return;
  }

  const email = String(body.email || '').trim().toLowerCase();
  if (!email || email.length > 254 || !EMAIL_RE.test(email)) {
    sendJson(res, 400, { ok: false, error: 'Please enter a valid email address.' }, cors);
    return;
  }

  sendJson(
    res,
    200,
    {
      ok: true,
      localPreview: true,
      message: 'Preview mode: your email looks valid! Subscriptions save on the live site.',
    },
    cors,
  );
}

const server = createServer(async (req, res) => {
  try {
    const reqUrl = new URL(req.url || '/', `http://${req.headers.host || `${HOST}:${PORT}`}`);
    if (reqUrl.pathname === '/u/t.js') {
      res.writeHead(200, {
        'Content-Type': 'application/javascript; charset=utf-8',
        'Cache-Control': 'no-store',
      });
      res.end('/* Umami disabled in local preview */\n');
      return;
    }
    if (reqUrl.pathname === '/u/api/send') {
      sendJson(res, 200, { ok: true, localPreview: true });
      return;
    }
    if (reqUrl.pathname === '/api/subscribe') {
      await handleSubscribe(req, res);
      return;
    }
    if (reqUrl.pathname === '/proxy') {
      await handleProxy(req, res, reqUrl);
      return;
    }
    await handleStatic(req, res, reqUrl);
  } catch (err) {
    console.error(err);
    if (!res.headersSent) {
      sendText(res, 500, 'Internal server error');
    } else {
      res.end();
    }
  }
});

server.listen(PORT, HOST, () => {
  console.log(`SpectrumDeck website serving at http://${HOST}:${PORT}`);
});
