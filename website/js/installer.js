import { CONFIG } from '../config.js';
import * as C from './card.js';
import {
  decodeArtwork,
  decodeIndex,
  mergeLibraryEntries,
  normalizeTitle,
} from './catalog.js';
import { LAUNCHABLE_EXTS, normalizeGameKey } from './custom-games.js';
import { trackEvent } from './analytics.js';

const FFLATE_CDN = 'https://cdn.jsdelivr.net/npm/fflate@0.8.2/esm/browser.js';
const MAX_ZIP_BYTES = 200 * 1024 * 1024;
const MAX_UNCOMPRESSED_BYTES = 250 * 1024 * 1024;
const MAX_FILES = 2000;

const CATALOG_CACHES = [
  'System/core_viewby_platform.bin',
  'System/corelist_cache.bin',
  'System/cores_cache.bin',
  'System/platform_viewby_category.bin',
  'System/platforms_cache.bin',
];

const CORE_JSON_PATH = `Cores/${CONFIG.coreId}/core.json`;
const BOOT_ROM_PATH = `Assets/spectrumdeck/${CONFIG.coreId}/boot.rom`;
const INDEX_BIN_PATH = `Assets/spectrumdeck/${CONFIG.coreId}/index.bin`;
const ARTWORK_BIN_PATH = `Assets/spectrumdeck/${CONFIG.coreId}/artwork.bin`;
const COMMON_ROOT_PATH = 'Assets/spectrumdeck/common';

const PROTECTED_BASENAMES = new Set(['controls.sav', 'boot.rom', 'index.bin', 'artwork.bin']);

let fflateModulePromise = null;
async function loadUnzipSync() {
  if (!fflateModulePromise) {
    fflateModulePromise = import(FFLATE_CDN);
  }
  const mod = await fflateModulePromise;
  return mod.unzipSync;
}

function fmtBytes(bytes) {
  if (!bytes || bytes <= 0) return '';
  if (bytes >= 1048576) return `${(bytes / 1048576).toFixed(1)} MB`;
  return `${Math.max(1, Math.ceil(bytes / 1024))} KB`;
}

function isMacJunk(path) {
  if (path.startsWith('__MACOSX/')) return true;
  const segments = path.split('/');
  return segments.some((seg) => seg === '.DS_Store' || seg.startsWith('._'));
}

function isPreservedUserPath(path) {
  if (path.startsWith('Assets/spectrumdeck/common/')) return true;
  const base = path.split('/').pop();
  return PROTECTED_BASENAMES.has(base);
}

function isAllowedInstallPath(path) {
  if (path.startsWith(`Cores/${CONFIG.coreId}/`)) return true;
  if (path === 'Platforms/spectrumdeck.json') return true;
  if (path === 'Platforms/_images/spectrumdeck.bin') return true;
  if (path.startsWith(`Assets/spectrumdeck/${CONFIG.coreId}/`)) return true;
  return false;
}

async function sha256Hex(bytes) {
  const buf = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const digest = await crypto.subtle.digest('SHA-256', buf);
  const out = new Uint8Array(digest);
  let hex = '';
  for (let i = 0; i < out.length; i += 1) {
    hex += out[i].toString(16).padStart(2, '0');
  }
  return hex;
}

async function readBytesIfExists(path) {
  const parts = String(path).split('/').filter(Boolean);
  const name = parts.pop();
  if (!name) return null;
  try {
    const dir = await C.dirAt(parts.join('/'));
    const fh = await dir.getFileHandle(name);
    const file = await fh.getFile();
    return new Uint8Array(await file.arrayBuffer());
  } catch {
    return null;
  }
}

async function walkCommonFiles(basePath = COMMON_ROOT_PATH) {
  const found = [];
  let startDir;
  try {
    startDir = await C.dirAt(basePath);
  } catch {
    return found;
  }

  async function walkDir(dirHandle, relPrefix) {
    for await (const [name, entry] of dirHandle.entries()) {
      if (name === '.DS_Store' || name.startsWith('._')) continue;
      const rel = relPrefix ? `${relPrefix}/${name}` : name;
      if (entry.kind === 'directory') {
        await walkDir(entry, rel);
      } else if (entry.kind === 'file') {
        found.push(rel);
      }
    }
  }

  await walkDir(startDir, '');
  return found;
}

function findZipMember(archive, memberName) {
  const entries = Object.entries(archive).filter(([p]) => !p.endsWith('/') && !isMacJunk(p));
  if (memberName) {
    const exact = entries.find(([p]) => p === memberName);
    if (exact) return exact[1];
    const targetLower = memberName.toLowerCase();
    const caseInsensitive = entries.find(([p]) => p.toLowerCase() === targetLower);
    if (caseInsensitive) return caseInsensitive[1];
    const targetBase = memberName.split(/[\\/]/).pop().toLowerCase();
    const byBase = entries.find(([p]) => p.split(/[\\/]/).pop().toLowerCase() === targetBase);
    if (byBase) return byBase[1];
  }
  const fallback = entries.find(([p]) => /\.(?:tap|tzx|z80|sna)$/i.test(p));
  return fallback ? fallback[1] : null;
}

export async function vetSpectrumDeckZip(zipBytes) {
  if (!(zipBytes instanceof Uint8Array)) {
    throw new Error('Expected ZIP bytes.');
  }
  if (zipBytes.byteLength === 0) {
    throw new Error('The ZIP file is empty.');
  }
  if (zipBytes.byteLength > MAX_ZIP_BYTES) {
    throw new Error(`ZIP exceeds the ${fmtBytes(MAX_ZIP_BYTES)} safety limit.`);
  }

  const unzipSync = await loadUnzipSync();
  const archive = unzipSync(zipBytes);
  const allEntries = Object.entries(archive);

  const writtenEntries = [];
  const preservedSkipped = [];
  const topLevelDocsSkipped = [];
  let fileCount = 0;
  let totalUncompressed = 0;

  for (const [rawPath, data] of allEntries) {
    if (rawPath.includes('\0') || rawPath.includes('\\') || rawPath.startsWith('/')) {
      throw new Error(`Unsafe path in ZIP: ${rawPath}`);
    }
    const segments = rawPath.split('/').filter(Boolean);
    if (segments.includes('..') || segments.includes('.')) {
      throw new Error(`Path traversal rejected: ${rawPath}`);
    }

    if (rawPath.endsWith('/')) continue;
    if (isMacJunk(rawPath)) continue;

    fileCount += 1;
    if (fileCount > MAX_FILES) {
      throw new Error(`ZIP contains more than ${MAX_FILES} files.`);
    }

    totalUncompressed += data.byteLength;
    if (totalUncompressed > MAX_UNCOMPRESSED_BYTES) {
      throw new Error(`Uncompressed ZIP contents exceed ${fmtBytes(MAX_UNCOMPRESSED_BYTES)}.`);
    }

    if (isPreservedUserPath(rawPath)) {
      preservedSkipped.push(rawPath);
      continue;
    }

    if (!rawPath.includes('/')) {
      topLevelDocsSkipped.push(rawPath);
      continue;
    }

    if (!isAllowedInstallPath(rawPath)) {
      throw new Error(`Unexpected file outside SpectrumDeck folder layout: ${rawPath}`);
    }

    writtenEntries.push([rawPath, data]);
  }

  const coreEntry = writtenEntries.find(([p]) => p === CORE_JSON_PATH);
  if (!coreEntry) {
    throw new Error('This does not appear to be a SpectrumDeck release ZIP.');
  }

  let version = '';
  let dateRelease = '';
  try {
    const parsed = JSON.parse(new TextDecoder().decode(coreEntry[1]));
    version = String(parsed?.core?.metadata?.version || '').trim();
    dateRelease = String(parsed?.core?.metadata?.date_release || '').trim();
  } catch {
    throw new Error('Could not read SpectrumDeck core metadata from this ZIP.');
  }

  if (!version) {
    throw new Error('Missing SpectrumDeck version inside this ZIP.');
  }

  return {
    version,
    dateRelease,
    totalUncompressed,
    writtenEntries,
    preservedSkipped,
    topLevelDocsSkipped,
  };
}

export function initInstaller({
  toast,
  getSelectedGames,
  onSelectStarterPack,
  onCardLibraryChange,
  onInstallComplete,
} = {}) {
  const notify = (msg) => {
    if (typeof toast === 'function') toast(msg);
  };

  const el = {
    versionBadge: document.getElementById('release-version-badge'),
    releaseMeta: document.getElementById('release-meta'),
    downloadZipBtn: document.getElementById('download-zip-btn'),
    downloadNotesLink: document.getElementById('download-notes-link'),
    browserWarning: document.getElementById('sd-browser-warning'),
    connectBtn: document.getElementById('sd-connect-btn'),
    recentList: document.getElementById('sd-recent-list'),
    cardStatus: document.getElementById('sd-card-status'),
    headerSdPill: document.getElementById('header-sd-pill'),
    connectionSelect: document.getElementById('sd-connection-select'),
    installLatestBtn: document.getElementById('sd-install-latest-btn'),
    dropzone: document.getElementById('sd-zip-dropzone'),
    zipInput: document.getElementById('sd-zip-input'),
    bootRomInput: document.getElementById('sd-bootrom-input'),
    progressWrap: document.getElementById('sd-progress-wrap'),
    progressBar: document.getElementById('sd-progress-bar'),
    progressText: document.getElementById('sd-progress-text'),
    installLog: document.getElementById('sd-install-log'),
    emptyDialog: document.getElementById('empty-library-dialog'),
  };

  const fsSupported = typeof window !== 'undefined' && 'showDirectoryPicker' in window;
  let currentRelease = { ...CONFIG.fallbackRelease };
  let busy = false;
  let pendingEmptyInstall = null;

  let cardState = {
    identified: false,
    disconnected: false,
    name: '',
    coreInstalled: false,
    coreVersion: '',
    hasBootRom: false,
    onCardGamesCount: 0,
    onCardGames: {
      sha256s: new Set(),
      paths: new Set(),
      basenames: new Set(),
      normTitles: new Set(),
    },
  };

  function getCardState() {
    return cardState;
  }

  function appendLog(line) {
    if (!el.installLog) return;
    const prefix = el.installLog.textContent ? '\n' : '';
    el.installLog.textContent += `${prefix}${line}`;
    el.installLog.scrollTop = el.installLog.scrollHeight;
  }

  function setProgress(pct, text) {
    if (!el.progressWrap || !el.progressBar || !el.progressText) return;
    if (pct === null) {
      el.progressWrap.hidden = true;
      el.progressBar.style.width = '0%';
      el.progressText.textContent = 'Waiting…';
      return;
    }
    el.progressWrap.hidden = false;
    const clamped = Math.max(0, Math.min(100, Math.round(pct)));
    el.progressBar.style.width = `${clamped}%`;
    el.progressText.textContent = text || '';
  }

  function updateHeaderSdPill() {
    if (!el.headerSdPill) return;
    const textEl = el.headerSdPill.querySelector('.sd-pill-text') || el.headerSdPill;
    if (!fsSupported) {
      el.headerSdPill.classList.remove('is-connected');
      textEl.textContent = 'SD: Desktop Chrome/Edge';
      el.headerSdPill.title = 'Direct SD install requires Chrome, Edge, or Brave on desktop';
      return;
    }
    if (cardState.identified && !cardState.disconnected) {
      el.headerSdPill.classList.add('is-connected');
      const noun = cardState.onCardGamesCount === 1 ? 'game' : 'games';
      textEl.textContent = `SD: ${cardState.name} (${cardState.onCardGamesCount} ${noun})`;
      el.headerSdPill.title = `Connected to ${cardState.name}`;
    } else if (cardState.disconnected) {
      el.headerSdPill.classList.remove('is-connected');
      textEl.textContent = 'SD: Reconnect';
      el.headerSdPill.title = 'Click to reconnect your Analogue Pocket SD card';
    } else {
      el.headerSdPill.classList.remove('is-connected');
      textEl.textContent = 'Connect SD Card';
      el.headerSdPill.title = 'Select your Analogue Pocket SD card folder';
    }
  }

  function syncActionButtons() {
    const cardReady = C.isIdentified() && !C.cardInfo()?.disconnected && !busy;
    if (el.installLatestBtn) {
      el.installLatestBtn.disabled = !cardReady;
      const selCount = typeof getSelectedGames === 'function' ? getSelectedGames()?.totalCount || 0 : 0;
      el.installLatestBtn.textContent =
        selCount > 0
          ? `Install Core + ${selCount} ${selCount === 1 ? 'Game' : 'Games'} to SD`
          : 'Install Latest SpectrumDeck to SD';
    }
    if (el.bootRomInput) el.bootRomInput.disabled = !cardReady;
    if (el.zipInput) el.zipInput.disabled = busy;
    if (el.connectBtn) el.connectBtn.disabled = !fsSupported || busy;
    if (el.connectionSelect) el.connectionSelect.disabled = !C.isIdentified() || busy;
    updateHeaderSdPill();
  }

  async function renderRecentCards() {
    if (!el.recentList) return;
    const cards = await C.knownCards();
    el.recentList.replaceChildren();
    if (!fsSupported || cards.length === 0) return;

    const activeId = C.cardInfo()?.id;
    for (const entry of cards) {
      const wrap = document.createElement('div');
      wrap.style.display = 'inline-flex';
      wrap.style.alignItems = 'center';
      wrap.style.gap = '0.25rem';

      const openBtn = document.createElement('button');
      openBtn.type = 'button';
      openBtn.className = entry.id === activeId ? 'btn btn-xs btn-accent' : 'btn btn-xs btn-secondary';
      openBtn.textContent = entry.name || 'Pocket SD';
      openBtn.title = `Reconnect ${entry.name || 'Pocket SD'}`;
      openBtn.addEventListener('click', async () => {
        try {
          const info = await C.openCard(entry);
          if (!info) {
            notify('Permission was not granted for that SD card.');
          }
        } catch (err) {
          const msg = C.friendlyError(err);
          if (msg) {
            appendLog(`Error: ${msg}`);
            notify(msg);
          }
        }
      });

      const forgetBtn = document.createElement('button');
      forgetBtn.type = 'button';
      forgetBtn.className = 'btn btn-xs btn-ghost';
      forgetBtn.setAttribute('aria-label', `Forget ${entry.name || 'Pocket SD'}`);
      forgetBtn.textContent = '×';
      forgetBtn.addEventListener('click', async () => {
        await C.forgetCard(entry.id);
        await renderRecentCards();
      });

      wrap.append(openBtn, forgetBtn);
      el.recentList.append(wrap);
    }
  }

  async function inspectCardStatus() {
    const info = C.cardInfo();
    const emptyOnCard = {
      sha256s: new Set(),
      paths: new Set(),
      basenames: new Set(),
      normTitles: new Set(),
    };

    if (!info) {
      cardState = {
        identified: false,
        disconnected: false,
        name: '',
        coreInstalled: false,
        coreVersion: '',
        hasBootRom: false,
        onCardGamesCount: 0,
        onCardGames: emptyOnCard,
      };
      if (el.cardStatus) el.cardStatus.textContent = 'No SD card selected.';
      syncActionButtons();
      await renderRecentCards();
      if (typeof onCardLibraryChange === 'function') onCardLibraryChange(cardState);
      return cardState;
    }

    if (info.disconnected) {
      cardState = {
        ...cardState,
        identified: false,
        disconnected: true,
        name: info.name || '',
      };
      if (el.cardStatus) el.cardStatus.textContent = `${info.name}: disconnected. Reconnect SD card.`;
      syncActionButtons();
      await renderRecentCards();
      if (typeof onCardLibraryChange === 'function') onCardLibraryChange(cardState);
      return cardState;
    }

    if (!info.identified) {
      cardState = {
        identified: false,
        disconnected: false,
        name: info.name || '',
        coreInstalled: false,
        coreVersion: '',
        hasBootRom: false,
        onCardGamesCount: 0,
        onCardGames: emptyOnCard,
      };
      if (el.cardStatus) {
        el.cardStatus.textContent = `${info.name}: not an Analogue Pocket SD root (${C.MESSAGES.notPocket})`;
      }
      syncActionButtons();
      await renderRecentCards();
      if (typeof onCardLibraryChange === 'function') onCardLibraryChange(cardState);
      return cardState;
    }

    let installedVer = 'not installed';
    let coreInstalled = false;
    try {
      const raw = await C.readText(CORE_JSON_PATH);
      const parsed = JSON.parse(raw);
      const ver = parsed?.core?.metadata?.version;
      if (ver) {
        installedVer = `v${ver}`;
        coreInstalled = true;
      }
    } catch {
      // Core not yet present on card.
    }

    const hasBootRom = await C.exists(BOOT_ROM_PATH);

    const sha256s = new Set();
    const paths = new Set();
    const basenames = new Set();
    const normTitles = new Set();
    const indexedRelPaths = new Set();
    let indexedGameCount = 0;

    const indexBytes = await readBytesIfExists(INDEX_BIN_PATH);
    if (indexBytes && indexBytes.length > 0) {
      try {
        const decoded = decodeIndex(indexBytes);
        indexedGameCount = decoded.games.length;
        for (const g of decoded.games) {
          const normTitle = normalizeTitle(g.title);
          if (normTitle) normTitles.add(normTitle);
          for (const rel of g.releases) {
            if (rel.sha256) sha256s.add(rel.sha256.toLowerCase());
            const cleanRel = rel.path.startsWith('common/')
              ? rel.path.slice('common/'.length)
              : rel.path;
            const cleanLower = cleanRel.toLowerCase();
            paths.add(cleanLower);
            indexedRelPaths.add(cleanLower);
            const base = cleanLower.split('/').pop();
            if (base) {
              basenames.add(base);
              const stemNorm = normalizeGameKey(base);
              if (stemNorm) normTitles.add(stemNorm);
            }
          }
        }
      } catch {
        // Ignore corrupt/unrecognized catalog cleanly.
      }
    }

    const walkedFiles = await walkCommonFiles(COMMON_ROOT_PATH);
    let looseLaunchableCount = 0;
    for (const relPath of walkedFiles) {
      const lower = relPath.toLowerCase();
      paths.add(lower);
      const base = lower.split('/').pop() || '';
      const ext = base.includes('.') ? base.slice(base.lastIndexOf('.') + 1) : '';
      if (LAUNCHABLE_EXTS.has(ext)) {
        basenames.add(base);
        const stemNorm = normalizeGameKey(base);
        if (stemNorm) normTitles.add(stemNorm);
        if (!indexedRelPaths.has(lower)) {
          looseLaunchableCount += 1;
        }
      }
    }

    const onCardGamesCount = indexedGameCount + looseLaunchableCount;
    cardState = {
      identified: true,
      disconnected: false,
      name: info.name || 'Pocket SD',
      coreInstalled,
      coreVersion: installedVer,
      hasBootRom,
      onCardGamesCount,
      onCardGames: { sha256s, paths, basenames, normTitles },
    };

    if (el.cardStatus) {
      const gameNoun = onCardGamesCount === 1 ? 'game' : 'games';
      el.cardStatus.textContent = `${info.name} · Core: ${installedVer} · ${onCardGamesCount} ${gameNoun} · System ROM: ${
        hasBootRom ? 'custom boot.rom' : 'built-in ROM'
      }`;
    }

    if (el.connectionSelect) {
      const prefs = await C.getPrefs();
      el.connectionSelect.value = prefs.connection || 'reader';
    }

    syncActionButtons();
    await renderRecentCards();
    if (typeof onCardLibraryChange === 'function') {
      onCardLibraryChange(cardState);
    }
    return cardState;
  }

  async function clearCatalogCaches() {
    let cleared = 0;
    for (const cachePath of CATALOG_CACHES) {
      if (await C.removeIfExists(cachePath)) {
        cleared += 1;
      }
    }
    return cleared;
  }

  async function fetchLatestReleaseZipBytes() {
    const zipUrl = currentRelease.zipUrl;
    const isDirectZipAsset = /\.zip($|\?)/i.test(zipUrl) || zipUrl.includes('/releases/download/');
    if (!isDirectZipAsset && !CONFIG.proxyUrl) {
      throw new Error('MANUAL_ZIP_FALLBACK: No direct release .zip asset URL was returned by GitHub.');
    }

    let res = null;
    try {
      if (CONFIG.proxyUrl) {
        const proxyTarget = `${CONFIG.proxyUrl}?url=${encodeURIComponent(zipUrl)}`;
        res = await fetch(proxyTarget);
      } else {
        const localBundle = `./releases/${CONFIG.coreId}-latest.zip`;
        const localRes = await fetch(localBundle).catch(() => null);
        if (
          localRes &&
          localRes.ok &&
          !/text\/html/i.test(localRes.headers.get('content-type') || '')
        ) {
          res = localRes;
        } else {
          res = await fetch(zipUrl);
        }
      }
    } catch (err) {
      throw new Error(`MANUAL_ZIP_FALLBACK: Direct download unavailable (${err?.message || 'connection blocked'}).`);
    }

    if (!res || !res.ok) {
      throw new Error(`MANUAL_ZIP_FALLBACK: Download returned HTTP ${res?.status || 'error'}.`);
    }

    return new Uint8Array(await res.arrayBuffer());
  }

  async function writeVettedCore(zipBytes, sourceLabel, progressBase = 0, progressSpan = 100) {
    const report = (localPct, text) => {
      setProgress(progressBase + (localPct / 100) * progressSpan, text);
    };

    report(2, `Checking ${sourceLabel}…`);
    appendLog(`Checking ${sourceLabel}…`);

    const vetted = await vetSpectrumDeckZip(zipBytes);
    const total = vetted.writtenEntries.length;
    appendLog(
      `Ready: SpectrumDeck v${vetted.version}${
        vetted.dateRelease ? ` (${vetted.dateRelease})` : ''
      } — ${total} files (${fmtBytes(vetted.totalUncompressed)}).`,
    );

    const prefs = await C.getPrefs();
    if (prefs.connection === 'direct' && vetted.totalUncompressed > C.SLOW_LIMIT) {
      const mins = Math.max(1, Math.round((await C.etaSeconds(vetted.totalUncompressed)) / 60));
      appendLog(`Note: Pocket USB-C Direct Mode may take ~${mins} min for this size.`);
    }

    for (let i = 0; i < total; i += 1) {
      const [path, bytes] = vetted.writtenEntries[i];
      report(5 + ((i + 1) / total) * 88, `Installing ${i + 1}/${total}: ${path.split('/').pop()}`);
      await C.writeFile(path, bytes);
    }

    report(96, 'Refreshing Pocket launcher cache…');
    const clearedCaches = await clearCatalogCaches();

    if (vetted.preservedSkipped.length > 0) {
      appendLog(
        `Preserved your existing games, cover artwork, and saved controller layouts (${vetted.preservedSkipped.length} files kept safe).`,
      );
    }
    if (clearedCaches > 0) {
      appendLog(`Refreshed ${clearedCaches} Pocket menu cache file(s).`);
    }

    return vetted;
  }

  async function fetchCuratedGameArchive(game) {
    let res = null;
    if (CONFIG.proxyUrl) {
      const proxyUrl = `${CONFIG.proxyUrl}?url=${encodeURIComponent(game.downloadUrl)}`;
      res = await fetch(proxyUrl).catch(() => null);
    }
    if (!res || !res.ok) {
      res = await fetch(game.downloadUrl).catch(() => null);
    }
    if (!res || !res.ok) {
      throw new Error(
        `Could not download "${game.title}" (${res ? `HTTP ${res.status}` : 'network blocked'}). Download it manually from ${game.downloadUrl} and drop the game file into Bring Your Own Games.`,
      );
    }
    return new Uint8Array(await res.arrayBuffer());
  }

  async function fetchCuratedTileBytes(game) {
    if (!game.coverTile) return null;
    try {
      const res = await fetch(`./${game.coverTile}`);
      if (!res.ok) return null;
      const bytes = new Uint8Array(await res.arrayBuffer());
      return bytes.byteLength === 9008 ? bytes : null;
    } catch {
      return null;
    }
  }

  async function installGamesBundle({ coreMode = null, coreZipBytes = null, games = [], onProgress } = {}) {
    if (!C.isIdentified()) {
      throw new Error(C.MESSAGES.notPocket);
    }
    if (busy) {
      notify('An installation is already in progress.');
      return;
    }

    const gameList = Array.isArray(games) ? games : [];
    const hasCore = Boolean(coreMode);
    if (!hasCore && gameList.length === 0) {
      notify('Select at least one game or release archive to install.');
      return;
    }

    busy = true;
    syncActionButtons();
    const reportProgress = (pct, text) => {
      setProgress(pct, text);
      if (typeof onProgress === 'function') onProgress(pct, text);
    };

    try {
      let vettedCore = null;
      const coreEndPct = hasCore ? (gameList.length > 0 ? 45 : 95) : 0;

      if (hasCore) {
        let zipBytes = coreZipBytes;
        let sourceLabel = 'release.zip';
        if (coreMode === 'latest') {
          reportProgress(2, `Downloading ${currentRelease.tag}…`);
          appendLog(`Downloading SpectrumDeck ${currentRelease.tag}…`);
          zipBytes = await fetchLatestReleaseZipBytes();
          sourceLabel = `${currentRelease.tag}.zip`;
        } else if (coreMode === 'zip' && zipBytes) {
          sourceLabel = 'local release .zip';
        }
        vettedCore = await writeVettedCore(zipBytes, sourceLabel, 2, coreEndPct - 2);
      }

      if (gameList.length > 0) {
        const unzipSync = gameList.some((g) => g.kind === 'curated') ? await loadUnzipSync() : null;
        const incomingGames = [];
        const startPct = hasCore ? coreEndPct : 4;
        const perGameSpan = (90 - startPct) / gameList.length;

        for (let i = 0; i < gameList.length; i += 1) {
          const g = gameList[i];
          const basePct = startPct + i * perGameSpan;

          if (g.kind === 'curated') {
            reportProgress(basePct, `Downloading ${g.title} (${i + 1}/${gameList.length})…`);
            appendLog(`Downloading ${g.title}…`);
            const downloadBytes = await fetchCuratedGameArchive(g);

            if (g.downloadSha256) {
              const dlHash = await sha256Hex(downloadBytes);
              if (dlHash !== g.downloadSha256.toLowerCase()) {
                throw new Error(`Downloaded file verification failed for "${g.title}".`);
              }
            }

            let mediaBytes = downloadBytes;
            const looksZip =
              downloadBytes.length >= 4 &&
              downloadBytes[0] === 0x50 &&
              downloadBytes[1] === 0x4b &&
              downloadBytes[2] === 0x03 &&
              downloadBytes[3] === 0x04;
            if (looksZip || /\.zip$/i.test(g.downloadUrl || '')) {
              const archive = unzipSync(downloadBytes);
              const extracted = findZipMember(archive, g.zipMember);
              if (!extracted) {
                throw new Error(`Could not find "${g.zipMember || g.filename}" inside ${g.title} archive.`);
              }
              mediaBytes = extracted;
            }

            const mediaHash = await sha256Hex(mediaBytes);
            if (g.mediaSha256 && mediaHash !== g.mediaSha256.toLowerCase()) {
              throw new Error(`Game file verification failed for "${g.title}".`);
            }

            const targetPath = `${COMMON_ROOT_PATH}/Games/${g.filename}`;
            reportProgress(basePct + perGameSpan * 0.65, `Copying ${g.filename}…`);
            await C.writeFile(targetPath, mediaBytes);

            const tileBytes = await fetchCuratedTileBytes(g);
            incomingGames.push({
              slug: g.slug,
              title: g.title,
              details: [g.year, g.author, g.genre].filter(Boolean).join(' · '),
              mediaPath: `Games/${g.filename}`,
              mediaSha256Hex: mediaHash,
              mediaBytes: mediaBytes.byteLength,
              format: g.format,
              model: g.model || '48k',
              releaseLabel: g.filename,
              controls: g.controls || null,
              tileBytes,
            });
          } else {
            const targetPath = `${COMMON_ROOT_PATH}/${g.relPath}`;
            reportProgress(basePct + perGameSpan * 0.4, `Copying ${g.filename}…`);
            await C.writeFile(targetPath, g.bytes);

            incomingGames.push({
              title: g.title,
              details: g.details || [g.year, g.author, g.genre].filter(Boolean).join(' · '),
              mediaPath: g.relPath,
              mediaSha256Hex: g.sha256Hex,
              mediaBytes: g.bytes.byteLength,
              format: g.format,
              model: g.model || '48k',
              releaseLabel: g.filename,
              controls: g.controls || null,
              tileBytes: g.tileBytes || null,
            });
          }
        }

        reportProgress(92, 'Updating your game library and cover artwork…');
        appendLog('Saving your game library, cover artwork, and controller layouts (keeping existing games safe)…');

        let existingIndexBytes = await readBytesIfExists(INDEX_BIN_PATH);
        let existingArtworkBytes = await readBytesIfExists(ARTWORK_BIN_PATH);

        if (existingIndexBytes) {
          try {
            decodeIndex(existingIndexBytes);
          } catch {
            appendLog('Note: Existing game library could not be read; rebuilding cleanly.');
            existingIndexBytes = null;
          }
        }
        if (existingArtworkBytes) {
          try {
            decodeArtwork(existingArtworkBytes);
          } catch {
            appendLog('Note: Existing cover artwork cache could not be read; rebuilding cleanly.');
            existingArtworkBytes = null;
          }
        }

        const merged = mergeLibraryEntries({
          existingIndexBytes,
          existingArtworkBytes,
          incomingGames,
        });

        await C.writeFile(INDEX_BIN_PATH, merged.indexBytes);
        if (merged.artworkBytes) {
          await C.writeFile(ARTWORK_BIN_PATH, merged.artworkBytes);
        }

        appendLog(
          `Your game library is updated: +${merged.addedCount} added, ${merged.updatedCount} updated (${merged.totalGames} total games).`,
        );
      }

      reportProgress(97, 'Cleaning temporary macOS files…');
      await C.sweepNow();

      const summaryParts = [];
      if (vettedCore) summaryParts.push(`SpectrumDeck v${vettedCore.version}`);
      if (gameList.length > 0) summaryParts.push(`${gameList.length} ${gameList.length === 1 ? 'game' : 'games'}`);
      const doneLabel = `Installed ${summaryParts.join(' + ')}`;

      reportProgress(100, doneLabel);
      const hasBootRom = await C.exists(BOOT_ROM_PATH);
      if (vettedCore && !hasBootRom) {
        appendLog(
          'Tip: No custom boot.rom found. SpectrumDeck includes a clean built-in system ROM, or you can add your own ZX Spectrum system ROM (boot.rom) anytime.',
        );
      }
      appendLog(`Done! ${C.MESSAGES.eject}`);

      await inspectCardStatus();
      const curatedCount = gameList.filter((g) => g.kind === 'curated').length;
      trackEvent('sd_install_complete', {
        has_core: hasCore,
        game_count: gameList.length,
        curated_count: curatedCount,
        custom_count: gameList.length - curatedCount,
      });
      if (gameList.length > 0 && typeof onInstallComplete === 'function') {
        onInstallComplete();
      }
      notify(`${doneLabel} to your Pocket SD card!`);
    } catch (err) {
      setProgress(null);
      const msg = String(err?.message || err || '');
      if (msg.startsWith('MANUAL_ZIP_FALLBACK:')) {
        promptManualZipFallback(msg.replace(/^MANUAL_ZIP_FALLBACK:\s*/, ''));
      } else {
        const friendly = C.friendlyError(err);
        if (friendly) {
          appendLog(`Install failed: ${friendly}`);
          notify(friendly);
        }
      }
    } finally {
      busy = false;
      syncActionButtons();
    }
  }

  async function loadLatestRelease() {
    try {
      const res = await fetch(CONFIG.githubApiLatest, {
        headers: { Accept: 'application/vnd.github+json' },
      });
      if (!res.ok) throw new Error(`GitHub API ${res.status}`);
      const data = await res.json();
      const assets = Array.isArray(data.assets) ? data.assets : [];
      const zipAsset =
        assets.find((a) => /spectrumdeck.*\.zip$/i.test(a.name || '')) ||
        assets.find((a) => /\.zip$/i.test(a.name || ''));

      currentRelease = {
        tag: data.tag_name || CONFIG.fallbackRelease.tag,
        name: data.name || data.tag_name || CONFIG.fallbackRelease.name,
        publishedAt: data.published_at || '',
        sizeBytes: zipAsset?.size || 0,
        zipUrl: zipAsset?.browser_download_url || data.html_url || CONFIG.fallbackRelease.zipUrl,
        notesUrl: data.html_url || CONFIG.fallbackRelease.notesUrl,
      };
    } catch {
      currentRelease = { ...CONFIG.fallbackRelease };
    }

    if (el.versionBadge) {
      el.versionBadge.textContent = currentRelease.tag;
    }
    if (el.releaseMeta) {
      const parts = [currentRelease.name];
      if (currentRelease.publishedAt) {
        parts.push(new Date(currentRelease.publishedAt).toLocaleDateString());
      }
      if (currentRelease.sizeBytes > 0) {
        parts.push(fmtBytes(currentRelease.sizeBytes));
      }
      el.releaseMeta.textContent = parts.filter(Boolean).join(' · ');
    }
    if (el.downloadZipBtn) {
      el.downloadZipBtn.href = currentRelease.zipUrl;
    }
    if (el.downloadNotesLink) {
      el.downloadNotesLink.href = currentRelease.notesUrl;
    }
  }

  function promptManualZipFallback(reason) {
    appendLog(reason);
    appendLog(
      'Click "Download Release ZIP" on the left, then drop the downloaded .zip into the box above (or pick it with "Choose Release .ZIP").',
    );
    if (el.dropzone) {
      el.dropzone.classList.add('is-dragover');
      setTimeout(() => el.dropzone.classList.remove('is-dragover'), 2200);
    }
    notify('Download the Release ZIP on the left and drop it here to install.');
  }

  async function runCoreInstallTrigger(trigger) {
    const selectedBundle = typeof getSelectedGames === 'function' ? getSelectedGames() : null;
    const selectedGames = selectedBundle?.all || [];

    if (selectedGames.length === 0 && cardState.onCardGamesCount === 0 && el.emptyDialog?.showModal) {
      pendingEmptyInstall = trigger;
      el.emptyDialog.returnValue = '';
      el.emptyDialog.showModal();
      return;
    }

    await installGamesBundle({
      coreMode: trigger.type,
      coreZipBytes: trigger.zipBytes || null,
      games: selectedGames,
    });
  }

  async function handleInstallLatest() {
    if (!C.isIdentified()) {
      notify('Select your Analogue Pocket SD card first.');
      return;
    }
    await runCoreInstallTrigger({ type: 'latest' });
  }

  async function handleZipFile(file) {
    if (!file) return;
    if (!C.isIdentified()) {
      notify('Select your Analogue Pocket SD card before dropping a ZIP.');
      return;
    }
    if (!/\.zip$/i.test(file.name)) {
      notify(`"${file.name}" is not a .zip archive.`);
      return;
    }
    try {
      const zipBytes = new Uint8Array(await file.arrayBuffer());
      await runCoreInstallTrigger({ type: 'zip', zipBytes, fileName: file.name });
    } catch (err) {
      setProgress(null);
      const msg = C.friendlyError(err);
      if (msg) {
        appendLog(`Error: ${msg}`);
        notify(msg);
      }
    }
  }

  async function handleBootRomFile(file) {
    if (!file) return;
    if (!C.isIdentified()) {
      notify('Select your Analogue Pocket SD card first.');
      return;
    }
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      if (bytes.byteLength < 16384 || bytes.byteLength > 65536) {
        appendLog(
          `Note: "${file.name}" is ${bytes.byteLength} bytes (standard 48K system ROM is 16,384 bytes; 16 KB–64 KB expected).`,
        );
      } else if (bytes.byteLength !== 16384) {
        appendLog(
          `Note: "${file.name}" is ${bytes.byteLength} bytes (standard 48K ROM is 16,384 bytes). Saving anyway.`,
        );
      }

      await C.writeFile(BOOT_ROM_PATH, bytes);
      await C.sweepNow();
      appendLog(`Saved ZX Spectrum system ROM "${file.name}" (${bytes.byteLength} bytes) to your Pocket SD card.`);
      await inspectCardStatus();
      trackEvent('sd_boot_rom_install');
      notify('ZX Spectrum system ROM (boot.rom) installed to your SD card.');
    } catch (err) {
      const msg = C.friendlyError(err);
      if (msg) {
        appendLog(`boot.rom error: ${msg}`);
        notify(msg);
      }
    }
  }

  async function connectCard() {
    if (!fsSupported) {
      notify('Direct SD card installation requires Chrome, Edge, or Brave on desktop.');
      return null;
    }
    try {
      const info = await C.chooseCard();
      if (info?.identified) {
        appendLog(`Connected to Pocket SD card "${info.name}".`);
        const status = await inspectCardStatus();
        trackEvent('sd_card_connect', {
          core_installed: Boolean(status?.coreInstalled),
          on_card_games: Number(status?.onCardGamesCount || 0),
        });
        return status;
      }
      appendLog(`Selected "${info?.name || 'folder'}", but ${C.MESSAGES.notPocket}`);
      notify(C.MESSAGES.notPocket);
      return null;
    } catch (err) {
      const msg = C.friendlyError(err);
      if (msg) {
        appendLog(`Error: ${msg}`);
        notify(msg);
      }
      return null;
    }
  }

  // Empty Library Dialog lifecycle + closedby fallback
  if (el.emptyDialog) {
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      const outside = (e, dialog) => {
        const r = dialog.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      let pressedOutside = false;
      el.emptyDialog.addEventListener('pointerdown', (e) => {
        pressedOutside = outside(e, el.emptyDialog);
      });
      el.emptyDialog.addEventListener('pointerup', (e) => {
        if (pressedOutside && outside(e, el.emptyDialog)) {
          el.emptyDialog.close('');
        }
      });
    }

    el.emptyDialog.addEventListener('close', async () => {
      const choice = el.emptyDialog.returnValue;
      el.emptyDialog.returnValue = '';
      const pending = pendingEmptyInstall;
      pendingEmptyInstall = null;
      if (!pending || !choice || choice === 'cancel') return;

      if (choice === 'browse') {
        if (document.getElementById('gallery-grid')) {
          document.getElementById('gallery-grid')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } else {
          window.location.href = './games.html';
        }
        return;
      }
      if (choice === 'starter') {
        const starterBundle =
          typeof onSelectStarterPack === 'function' ? onSelectStarterPack() : { all: [] };
        await installGamesBundle({
          coreMode: pending.type,
          coreZipBytes: pending.zipBytes || null,
          games: starterBundle?.all || [],
        });
        return;
      }
      if (choice === 'core-only') {
        await installGamesBundle({
          coreMode: pending.type,
          coreZipBytes: pending.zipBytes || null,
          games: [],
        });
      }
    });
  }

  // ---------- Event wiring ----------
  if (el.browserWarning) {
    el.browserWarning.hidden = fsSupported;
    if (!fsSupported) {
      el.browserWarning.textContent =
        'Direct SD card installation requires Chrome, Edge, or Brave on desktop. You can still download the Release ZIP on the left and copy it to your SD card manually.';
    }
  }

  if (el.connectBtn) {
    el.connectBtn.addEventListener('click', connectCard);
  }

  if (el.headerSdPill) {
    el.headerSdPill.addEventListener('click', async () => {
      if (!cardState.identified || cardState.disconnected) {
        await connectCard();
      } else {
        const target =
          document.getElementById('install') || document.getElementById('games-sd-panel');
        target?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  }

  if (el.connectionSelect) {
    el.connectionSelect.addEventListener('change', async () => {
      const connection = el.connectionSelect.value;
      await C.setPrefs({ connection });
      if (connection === 'direct') {
        appendLog(C.MESSAGES.slowDirect);
        notify('Direct USB-C mode selected (a card reader is much faster).');
      }
    });
  }

  if (el.installLatestBtn) {
    el.installLatestBtn.addEventListener('click', handleInstallLatest);
  }

  if (el.zipInput) {
    el.zipInput.addEventListener('change', async () => {
      const file = el.zipInput.files?.[0];
      el.zipInput.value = '';
      await handleZipFile(file);
    });
  }

  if (el.bootRomInput) {
    el.bootRomInput.addEventListener('change', async () => {
      const file = el.bootRomInput.files?.[0];
      el.bootRomInput.value = '';
      await handleBootRomFile(file);
    });
  }

  if (el.dropzone) {
    el.dropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      el.dropzone.classList.add('is-dragover');
    });
    el.dropzone.addEventListener('dragleave', () => {
      el.dropzone.classList.remove('is-dragover');
    });
    el.dropzone.addEventListener('drop', async (e) => {
      e.preventDefault();
      el.dropzone.classList.remove('is-dragover');
      const file = e.dataTransfer?.files?.[0];
      await handleZipFile(file);
    });
  }

  C.onCardChange(() => {
    inspectCardStatus().catch(() => {});
  });

  // Initial load
  syncActionButtons();
  loadLatestRelease().catch(() => {});
  (fsSupported ? C.reopenLast() : Promise.resolve(null))
    .catch(() => null)
    .finally(() => {
      inspectCardStatus().catch(() => {});
    });

  return {
    getCardState,
    installGamesBundle,
    connectCard,
    syncActionButtons,
    inspectCardStatus,
  };
}
