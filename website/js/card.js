// Analogue Pocket SD card handle management, IndexedDB persistence,
// connection-speed estimation, and AppleDouble dotfile cleanup.

export const idb = (fn) =>
  new Promise((resolve, reject) => {
    const open = indexedDB.open('spectrumdeck-installer', 1);
    open.onupgradeneeded = () => {
      if (!open.result.objectStoreNames.contains('kv')) {
        open.result.createObjectStore('kv');
      }
    };
    open.onsuccess = () => {
      const store = open.result.transaction('kv', 'readwrite').objectStore('kv');
      const req = fn(store);
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    };
    open.onerror = () => reject(open.error);
  });

const kvGet = (key) => idb((store) => store.get(key)).catch(() => undefined);
const kvPut = (key, value) => idb((store) => store.put(value, key)).catch(() => {});

// ---------- Active card state ----------
let root = null;
let current = null; // { id, name, identified, hasCores, hasAssets, folders, disconnected }
const listeners = new Set();

export const onCardChange = (fn) => {
  listeners.add(fn);
  return () => listeners.delete(fn);
};

const emit = () => {
  for (const fn of listeners) {
    fn(current);
  }
};

export const cardInfo = () => current;
export const hasCard = () => !!root;
export const isIdentified = () => !!(root && current?.identified);

// Analogue Pocket rule: a Pocket SD root contains BOTH `Cores` and `Assets` directories.
async function identify(handle) {
  const dirs = [];
  for await (const [name, entry] of handle.entries()) {
    if (entry.kind === 'directory') {
      dirs.push(name);
    }
  }
  const hasCores = dirs.includes('Cores');
  const hasAssets = dirs.includes('Assets');
  return {
    identified: hasCores && hasAssets,
    hasCores,
    hasAssets,
    folders: dirs,
  };
}

// ---------- Remembered cards (up to 8 recent handles) ----------
const MAX_CARDS = 8;

export const knownCards = async () => {
  const list = (await kvGet('cards')) || [];
  return [...list].sort((a, b) => (b.last || 0) - (a.last || 0));
};

async function remember(handle) {
  const list = (await kvGet('cards')) || [];
  let entry;
  for (const item of list) {
    if (await item.handle?.isSameEntry?.(handle).catch(() => false)) {
      entry = item;
      break;
    }
  }
  if (!entry) {
    entry = {
      id: crypto.randomUUID(),
      handle,
      name: handle.name || 'Pocket SD',
      last: 0,
    };
    list.push(entry);
  }
  entry.name = handle.name || 'Pocket SD';
  entry.last = Date.now();
  list.sort((a, b) => (b.last || 0) - (a.last || 0));
  await kvPut('cards', list.slice(0, MAX_CARDS));
  return entry;
}

export async function forgetCard(id) {
  const list = (await kvGet('cards')) || [];
  await kvPut(
    'cards',
    list.filter((c) => c.id !== id),
  );
  if ((await kvGet('lastCard')) === id) {
    await kvPut('lastCard', null);
  }
  if (current?.id === id) {
    root = null;
    current = null;
    emit();
  }
}

async function activate(handle, entry) {
  const info = await identify(handle);
  root = handle;
  current = {
    id: entry.id,
    name: handle.name || entry.name || 'Pocket SD',
    ...info,
    disconnected: false,
  };
  await remember(handle).catch(() => {});
  await kvPut('lastCard', entry.id);
  emit();
  return current;
}

export async function openCard(entry) {
  if (!entry?.handle) return null;
  if (
    (await entry.handle.queryPermission({ mode: 'readwrite' })) !== 'granted' &&
    (await entry.handle.requestPermission({ mode: 'readwrite' })) !== 'granted'
  ) {
    return null;
  }
  return activate(entry.handle, entry);
}

export async function chooseCard(demoHandle) {
  const handle =
    demoHandle ||
    (await window.showDirectoryPicker({
      id: 'spectrumdeck-pocket-sd',
      mode: 'readwrite',
    }));
  const entry = await remember(handle);
  return activate(handle, entry);
}

export async function reopenLast() {
  const id = await kvGet('lastCard');
  if (!id) return null;
  const entry = (await knownCards()).find((c) => c.id === id);
  if (!entry?.handle) return null;
  const perm = await entry.handle.queryPermission({ mode: 'readwrite' }).catch(() => 'denied');
  if (perm !== 'granted') return null;
  return activate(entry.handle, entry).catch(() => null);
}

export async function refreshIdentity() {
  if (!root || !current) return null;
  const info = await identify(root);
  current = { ...current, ...info };
  emit();
  return current;
}

export async function checkAlive() {
  if (!root || !current) return true;
  try {
    for await (const _ of root.entries()) {
      break;
    }
    if (current.disconnected) {
      current.disconnected = false;
      emit();
    }
    return true;
  } catch {
    if (!current.disconnected) {
      current.disconnected = true;
      emit();
    }
    return false;
  }
}

// ---------- Connection preference & throughput tracking ----------
export const CONNECTIONS = [
  { id: 'reader', label: 'USB / Built-in SD Card Reader (Fast)' },
  { id: 'direct', label: 'Analogue Pocket USB-C Direct Mode' },
  { id: 'unknown', label: 'Not sure / Other' },
];

const DEFAULT_MBPS = { direct: 1.5, reader: 20, unknown: 5 };
export const SLOW_LIMIT = 10 * 1024 * 1024;

export const getPrefs = async () => {
  const stored = current?.id ? await kvGet(`pref:${current.id}`) : undefined;
  return {
    connection: 'reader',
    slowSuppressed: false,
    mbps: 0,
    ...stored,
  };
};

export async function setPrefs(patch) {
  if (!current?.id) return;
  await kvPut(`pref:${current.id}`, { ...(await getPrefs()), ...patch });
  emit();
}

export async function etaSeconds(bytes) {
  const p = await getPrefs();
  const rate = p.mbps || DEFAULT_MBPS[p.connection || 'unknown'] || DEFAULT_MBPS.unknown;
  return bytes / (rate * 1024 * 1024);
}

async function noteSpeed(bytes, ms) {
  if (!current?.id || bytes < 256 * 1024 || ms < 50) return;
  const mbps = bytes / 1024 / 1024 / (ms / 1000);
  const p = await getPrefs();
  await kvPut(`pref:${current.id}`, {
    ...p,
    mbps: p.mbps ? p.mbps * 0.6 + mbps * 0.4 : mbps,
  });
}

// ---------- Error messages & translation ----------
export const MESSAGES = {
  notPocket: 'This folder does not contain both Cores and Assets at its root.',
  unreachable:
    'The SD card could not be reached. It may have been unplugged; reconnect it and try again.',
  readOnly:
    'The SD card is read-only or permission was denied. Check the physical lock switch and Pocket USB mode.',
  full: 'The SD card is full. Free up space and try again.',
  disconnected: 'This SD card is disconnected. Reconnect it to continue.',
  slowDirect:
    'Connected via Analogue Pocket USB-C Direct Mode: transfers over 10 MB are slow. A dedicated card reader is much faster.',
  eject: 'Safely eject the SD card from your OS before unplugging it or inserting it into your Pocket.',
};

export function friendlyError(err) {
  const name = err?.name || '';
  const msg = String(err?.message || err || '');
  if (name === 'AbortError') return null;
  if (name === 'InvalidStateError') {
    checkAlive();
    return 'The SD card state changed mid-operation. Please try again.';
  }
  if (name === 'NotFoundError' || /no such file|not found|disconnected/i.test(msg)) {
    checkAlive();
    return MESSAGES.unreachable;
  }
  if (
    name === 'NoModificationAllowedError' ||
    name === 'NotAllowedError' ||
    name === 'SecurityError' ||
    /read-only|permission denied/i.test(msg)
  ) {
    return MESSAGES.readOnly;
  }
  if (name === 'QuotaExceededError' || /no space|disk full/i.test(msg)) {
    return MESSAGES.full;
  }
  return msg;
}

// ---------- Filesystem helpers ----------
export async function dirAt(path, create = false) {
  if (!root) throw new Error('No SD card selected.');
  let dir = root;
  for (const part of String(path || '').split('/').filter(Boolean)) {
    dir = await dir.getDirectoryHandle(part, { create });
  }
  return dir;
}

export async function exists(path) {
  if (!root) return false;
  const parts = String(path).split('/').filter(Boolean);
  const name = parts.pop();
  if (!name) return false;
  try {
    const dir = await dirAt(parts.join('/'));
    try {
      await dir.getFileHandle(name);
      return true;
    } catch {
      await dir.getDirectoryHandle(name);
      return true;
    }
  } catch {
    return false;
  }
}

export async function readText(path) {
  const parts = String(path).split('/').filter(Boolean);
  const name = parts.pop();
  const dir = await dirAt(parts.join('/'));
  const file = await (await dir.getFileHandle(name)).getFile();
  return file.text();
}

export async function listDirs(path) {
  const out = [];
  if (!root) return out;
  try {
    const dir = await dirAt(path);
    for await (const [name, entry] of dir.entries()) {
      if (entry.kind === 'directory') out.push(name);
    }
  } catch {
    // Missing directory returns empty list.
  }
  return out;
}

// macOS writes hidden `._name` AppleDouble files beside FAT/exFAT entries.
// Sweep only the entries written or created during this session.
const written = new Set();
const createdDirs = new Set();
let sweepTimer = null;

export async function sweepNow() {
  clearTimeout(sweepTimer);
  sweepTimer = null;
  if (!root) {
    written.clear();
    createdDirs.clear();
    return;
  }
  const targets = [...written, ...createdDirs];
  written.clear();
  createdDirs.clear();
  for (const p of targets) {
    const parts = p.split('/').filter(Boolean);
    const name = parts.pop();
    if (!name) continue;
    try {
      const dir = await dirAt(parts.join('/'));
      await dir.removeEntry(`._${name}`);
    } catch {
      // AppleDouble file absent or already cleaned.
    }
  }
}

function scheduleSweep() {
  clearTimeout(sweepTimer);
  sweepTimer = setTimeout(() => {
    sweepNow().catch(() => {});
  }, 1500);
}

export async function writeFile(path, bytes) {
  if (!isIdentified()) throw new Error(MESSAGES.notPocket);
  const parts = String(path).split('/');
  if (parts.some((p) => p === '..' || p === '.' || p === '')) {
    throw new Error(`Unsafe path: ${path}`);
  }
  const name = parts.pop();
  let dir = root;
  let soFar = '';
  for (const part of parts) {
    soFar += (soFar ? '/' : '') + part;
    try {
      dir = await dir.getDirectoryHandle(part);
    } catch {
      dir = await dir.getDirectoryHandle(part, { create: true });
      createdDirs.add(soFar);
    }
  }

  const t0 = performance.now();
  const fileHandle = await dir.getFileHandle(name, { create: true });
  const writable = await fileHandle.createWritable();
  try {
    await writable.write(bytes);
    await writable.close();
  } catch (err) {
    await writable.abort().catch(() => {});
    throw err;
  }
  noteSpeed(bytes.byteLength ?? bytes.length ?? 0, performance.now() - t0);
  written.add(path);
  scheduleSweep();
}

export async function removeIfExists(path) {
  if (!isIdentified()) return false;
  const parts = String(path).split('/').filter(Boolean);
  const name = parts.pop();
  if (!name) return false;
  try {
    const dir = await dirAt(parts.join('/'));
    await dir.removeEntry(name);
    try {
      await dir.removeEntry(`._${name}`);
    } catch {
      // Ignore missing AppleDouble entry.
    }
    return true;
  } catch {
    return false;
  }
}
