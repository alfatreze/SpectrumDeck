// SpectrumDeck SD Catalog Contract v1.2 (SDEKIDX1) + Artwork v1.1 (SDEKART1) binary codec.
// Pure standard ESM JavaScript with zero external dependencies (runs in Chrome and Node).

export const UUID5_NAMESPACE = '7f3b9a20-4c18-5d42-9c10-500000000001';

export const HEADER_BYTES = 64;
export const GAME_STRIDE = 64;
export const RELEASE_STRIDE = 80;
export const NAV_TRAILER_BYTES = 248;
export const CTL_HEADER_BYTES = 16;
export const CTL_ENTRY_BYTES = 256;

export const ART_HEADER_BYTES = 40;
export const ART_GLOBAL_PAL_BYTES = 768;
export const TILE_HEADER_BYTES = 16;
export const COVER_PALETTE_BYTES = 672;
export const TILE_PIXEL_AREA = 8320;
export const TILE_V10_BYTES = TILE_HEADER_BYTES + TILE_PIXEL_AREA; // 8336
export const TILE_V11_BYTES = TILE_HEADER_BYTES + COVER_PALETTE_BYTES + TILE_PIXEL_AREA; // 9008

export const MAX_CATALOG_BYTES = 64 * 1024 * 1024;
export const MAX_GAMES = 100_000;
export const MAX_RELEASES = 1_600_000;
export const MAX_TEXT_BYTES = 4096;
export const COMMON_REL_MAX_BYTES = 227;
export const ROOT_REL_MAX_BYTES = 234;

export const FLAG_V11_NAV = 1;
export const FLAG_V12_CTL = 2;
export const INVALID_U32 = 0xffffffff;

export const FORMAT_IDS = Object.freeze({
  fixture: 0,
  tap: 1,
  tzx: 2,
  z80: 3,
  sna: 4,
  dsk: 5,
  trd: 6,
  vhd: 7,
  szx: 8,
});

export const FORMAT_NAMES = Object.freeze([
  'fixture',
  'tap',
  'tzx',
  'z80',
  'sna',
  'dsk',
  'trd',
  'vhd',
  'szx',
]);

export const MODEL_IDS = Object.freeze({
  '48k': 1,
  '128k': 2,
  pentagon: 3,
});

export const MODEL_NAMES = Object.freeze({
  1: '48k',
  2: '128k',
  3: 'pentagon',
});

/** Canonical UI palette entries 0..11 matching `src/companion/sd_gfx.c` & `covers.rs`. */
export const UI_COLORS_RGB = Object.freeze([
  [0x10, 0x10, 0x10], // 0: ink background
  [0xf5, 0xf3, 0xe8], // 1: cream paper
  [0xb7, 0xb7, 0xaa], // 2: muted label
  [0xff, 0x51, 0x4b], // 3: SpectrumDeck red
  [0xef, 0xd3, 0x47], // 4: yellow
  [0x57, 0xb8, 0x79], // 5: green
  [0x48, 0xbb, 0xce], // 6: cyan
  [0x5d, 0x8f, 0xdb], // 7: blue
  [0x1c, 0x1c, 0x1e], // 8: elevated dark panel
  [0x3a, 0x3a, 0x3c], // 9: hairline divider
  [0xd2, 0xce, 0xc2], // 10: light divider on paper
  [0x5c, 0x5c, 0x56], // 11: subtle dark text on paper
]);

const textEncoder = new TextEncoder();
const textDecoderFatal = new TextDecoder('utf-8', { fatal: true });

// Exact Unicode codepoints for IBM CP437 bytes 0x80..0xFF (matches `library.rs`).
const CP437_HIGH_SET = new Set([
  199, 252, 233, 226, 228, 224, 229, 231, 234, 235, 232, 239, 238, 236, 196, 197,
  201, 230, 198, 244, 246, 242, 251, 249, 255, 214, 220, 162, 163, 165, 8359, 402,
  225, 237, 243, 250, 241, 209, 170, 186, 191, 8976, 172, 189, 188, 161, 171, 187,
  9617, 9618, 9619, 9474, 9508, 9569, 9570, 9558, 9557, 9571, 9553, 9559, 9565, 9564, 9563, 9488,
  9492, 9524, 9516, 9500, 9472, 9532, 9566, 9567, 9562, 9556, 9577, 9574, 9568, 9552, 9580, 9575,
  9576, 9572, 9573, 9561, 9560, 9554, 9555, 9579, 9578, 9496, 9484, 9608, 9604, 9612, 9616, 9600,
  945, 223, 915, 960, 931, 963, 181, 964, 934, 920, 937, 948, 8734, 966, 949, 8745,
  8801, 177, 8805, 8804, 8992, 8993, 247, 8776, 176, 8729, 183, 8730, 8319, 178, 9632, 160,
]);

// IEEE 802.3 reflected CRC32 table.
const CRC32_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) {
      c = (c & 1) !== 0 ? (0xedb88320 ^ (c >>> 1)) >>> 0 : c >>> 1;
    }
    table[i] = c >>> 0;
  }
  return table;
})();

function need(cond, msg) {
  if (!cond) {
    throw new Error(msg);
  }
}

function asUint8Array(input, label = 'bytes') {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError(`${label}: expected Uint8Array or ArrayBuffer`);
}

function u16le(data, at) {
  return data[at] | (data[at + 1] << 8);
}

function u32le(data, at) {
  return (
    (data[at] |
      (data[at + 1] << 8) |
      (data[at + 2] << 16) |
      (data[at + 3] << 24)) >>>
    0
  );
}

function put16le(out, at, v) {
  out[at] = v & 0xff;
  out[at + 1] = (v >>> 8) & 0xff;
}

function put32le(out, at, v) {
  out[at] = v & 0xff;
  out[at + 1] = (v >>> 8) & 0xff;
  out[at + 2] = (v >>> 16) & 0xff;
  out[at + 3] = (v >>> 24) & 0xff;
}

function asciiBytesEqual(data, at, ascii) {
  if (at + ascii.length > data.length) return false;
  for (let i = 0; i < ascii.length; i++) {
    if (data[at + i] !== ascii.charCodeAt(i)) return false;
  }
  return true;
}

function writeAscii(out, at, ascii) {
  for (let i = 0; i < ascii.length; i++) {
    out[at + i] = ascii.charCodeAt(i);
  }
}

function bytesAllZero(data, start, end) {
  for (let i = start; i < end; i++) {
    if (data[i] !== 0) return false;
  }
  return true;
}

function compareBytes(a, b) {
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i++) {
    if (a[i] !== b[i]) return a[i] - b[i];
  }
  return a.length - b.length;
}

function utf8Bytes(str, field = 'text', maxBytes = MAX_TEXT_BYTES) {
  need(typeof str === 'string' && !str.includes('\0'), `${field}: invalid text`);
  const raw = textEncoder.encode(str);
  need(raw.length <= maxBytes, `${field}: text too long`);
  return raw;
}

function checkInt(value, name, min = 0, max = 0xffffffff) {
  need(
    Number.isInteger(value) && value >= min && value <= max,
    `${name}: invalid integer`
  );
  return value;
}

/**
 * Computes IEEE 802.3 reflected CRC32 (table-driven, unsigned 32-bit).
 * @param {Uint8Array | ArrayBuffer | ArrayLike<number>} bytes
 * @returns {number}
 */
export function crc32(bytes) {
  const data = bytes instanceof Uint8Array ? bytes : asUint8Array(bytes, 'crc32');
  let crc = 0xffffffff;
  for (let i = 0; i < data.length; i++) {
    crc = (CRC32_TABLE[(crc ^ data[i]) & 0xff] ^ (crc >>> 8)) >>> 0;
  }
  return (crc ^ 0xffffffff) >>> 0;
}

// Pure-JS synchronous SHA-1 (RFC 3174) for deterministic UUIDv5 in all browser/Node contexts.
function sha1(bytes) {
  const data = bytes instanceof Uint8Array ? bytes : asUint8Array(bytes, 'sha1');
  const bitLen = BigInt(data.length) * 8n;
  const paddedLen = Math.ceil((data.length + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(data, 0);
  padded[data.length] = 0x80;
  const view = new DataView(padded.buffer);
  view.setBigUint64(paddedLen - 8, bitLen, false);

  let h0 = 0x67452301;
  let h1 = 0xefcdab89;
  let h2 = 0x98badcfe;
  let h3 = 0x10325476;
  let h4 = 0xc3d2e1f0;

  const w = new Uint32Array(80);
  const rotl = (x, n) => ((x << n) | (x >>> (32 - n))) >>> 0;

  for (let off = 0; off < paddedLen; off += 64) {
    for (let i = 0; i < 16; i++) {
      w[i] = view.getUint32(off + i * 4, false);
    }
    for (let i = 16; i < 80; i++) {
      w[i] = rotl(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
    }

    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;

    for (let i = 0; i < 80; i++) {
      let f;
      let k;
      if (i < 20) {
        f = (b & c) | (~b & d);
        k = 0x5a827999;
      } else if (i < 40) {
        f = b ^ c ^ d;
        k = 0x6ed9eba1;
      } else if (i < 60) {
        f = (b & c) | (b & d) | (c & d);
        k = 0x8f1bbcdc;
      } else {
        f = b ^ c ^ d;
        k = 0xca62c1d6;
      }
      const temp = (rotl(a, 5) + f + e + k + w[i]) >>> 0;
      e = d;
      d = c;
      c = rotl(b, 30);
      b = a;
      a = temp;
    }

    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
  }

  const out = new Uint8Array(20);
  const outView = new DataView(out.buffer);
  outView.setUint32(0, h0, false);
  outView.setUint32(4, h1, false);
  outView.setUint32(8, h2, false);
  outView.setUint32(12, h3, false);
  outView.setUint32(16, h4, false);
  return out;
}

const UUID_RE =
  /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

/**
 * Parses a canonical UUID string into 16 raw bytes.
 * @param {string} str
 * @returns {Uint8Array}
 */
export function uuidStringToBytes(str) {
  need(typeof str === 'string' && UUID_RE.test(str), `invalid UUID string: ${str}`);
  const hex = str.replace(/-/g, '');
  const out = new Uint8Array(16);
  for (let i = 0; i < 16; i++) {
    out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

/**
 * Formats 16 raw UUID bytes as a lowercase hyphenated UUID string.
 * @param {Uint8Array} u8
 * @returns {string}
 */
export function uuidBytesToString(u8) {
  const bytes = asUint8Array(u8, 'uuid');
  need(bytes.length === 16, 'UUID must be 16 bytes');
  let hex = '';
  for (let i = 0; i < 16; i++) {
    hex += bytes[i].toString(16).padStart(2, '0');
  }
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

/**
 * Computes a deterministic RFC 4122 UUIDv5 (16 raw bytes) synchronously.
 * @param {string | Uint8Array} canonicalKey
 * @param {string | Uint8Array} [namespace]
 * @returns {Uint8Array}
 */
export function uuid5Bytes(canonicalKey, namespace = UUID5_NAMESPACE) {
  const nsBytes =
    namespace instanceof Uint8Array ? namespace : uuidStringToBytes(namespace);
  need(nsBytes.length === 16, 'UUIDv5 namespace must be 16 bytes');
  const keyBytes =
    typeof canonicalKey === 'string'
      ? textEncoder.encode(canonicalKey)
      : asUint8Array(canonicalKey, 'canonicalKey');

  const input = new Uint8Array(16 + keyBytes.length);
  input.set(nsBytes, 0);
  input.set(keyBytes, 16);

  const digest = sha1(input);
  const out = digest.slice(0, 16);
  out[6] = (out[6] & 0x0f) | 0x50;
  out[8] = (out[8] & 0x3f) | 0x80;
  return out;
}

/**
 * Checks whether every Unicode scalar value in `str` is representable in IBM CP437.
 * Matches `integrations/pocketsync/src/library.rs::is_cp437_str`.
 * @param {string} str
 * @returns {boolean}
 */
export function isCp437String(str) {
  if (typeof str !== 'string') return false;
  for (const ch of str) {
    const cp = ch.codePointAt(0);
    if (cp < 0x80) continue;
    if (!CP437_HIGH_SET.has(cp)) return false;
  }
  return true;
}

function validateMediaPath(relPath) {
  need(typeof relPath === 'string' && relPath.length > 0, 'unsafe path');
  const maxLen =
    relPath.startsWith('common/') || relPath.startsWith('alfatreze.SpectrumDeck/')
      ? ROOT_REL_MAX_BYTES
      : COMMON_REL_MAX_BYTES;
  utf8Bytes(relPath, 'path', maxLen);
  need(!relPath.includes('\\') && !relPath.includes(':'), 'unsafe path');
  for (const ch of relPath) {
    const cp = ch.codePointAt(0);
    need(cp >= 32 && cp !== 127, 'control character in path');
  }
  const parts = relPath.split('/');
  for (const part of parts) {
    need(part !== '' && part !== '.' && part !== '..', 'unsafe path');
  }
  need(isCp437String(relPath), 'non-CP437 path');
  return relPath;
}

function commonRelative(relPath) {
  return relPath.startsWith('common/') ? relPath.slice('common/'.length) : relPath;
}

/**
 * Normalizes a title for catalog sort order (`sort_alias` in `library.rs` / `tools/catalog.py`).
 * @param {string} title
 * @returns {string}
 */
export function sortAlias(title) {
  return String(title || '')
    .normalize('NFKD')
    .replace(/\p{M}/gu, '')
    .toLowerCase();
}

const SUFFIX_PARENS_RE = /(?:\s*[(\[][^)\]]*[)\]])+\s*$/;
const SUFFIX_SIDE_PART_RE = /\s*[-–:]?\s*\b(?:side\s+[a-z0-9]+|part\s+\d+)\s*$/i;

/**
 * Deterministic title normalization matching `tools/catalog.py::normalize_title`.
 * @param {string} title
 * @returns {string}
 */
export function normalizeTitle(title) {
  let s = String(title || '')
    .normalize('NFKD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .trim();
  while (true) {
    const prev = s;
    s = s.replace(SUFFIX_PARENS_RE, '').trim();
    s = s.replace(SUFFIX_SIDE_PART_RE, '').trim();
    if (s === prev) break;
  }
  if (s.startsWith('the ')) {
    s = s.slice(4).trim();
  } else if (s.startsWith('a ')) {
    s = s.slice(2).trim();
  }
  return s.replace(/[^a-z0-9]/g, '');
}

function azBucket(title) {
  const alias = sortAlias(title);
  if (alias.length === 0) return 0;
  const code = alias.charCodeAt(0);
  return code >= 97 && code <= 122 ? code - 97 + 1 : 0;
}

const BIND_KIND_MAP = {
  none: 0,
  zx: 1,
  zx_key: 1,
  kempston: 2,
  layer: 3,
  radial: 4,
  macro: 5,
  vkb: 6,
};

const BIND_BEHAVIOR_MAP = {
  hold: 0,
  pulse: 1,
  toggle: 2,
};

function packBinding(b) {
  if (Array.isArray(b) || b instanceof Uint8Array) {
    need(b.length === 4, 'binding must have 4 bytes');
    return [
      checkInt(b[0], 'bind[0]', 0, 255),
      checkInt(b[1], 'bind[1]', 0, 255),
      checkInt(b[2], 'bind[2]', 0, 255),
      checkInt(b[3], 'bind[3]', 0, 255),
    ];
  }
  need(b && typeof b === 'object', 'binding must be object or 4-tuple');
  const k =
    typeof b.kind === 'string'
      ? BIND_KIND_MAP[b.kind]
      : checkInt(b.kind, 'bind.kind', 0, 6);
  need(k !== undefined, `unknown bind.kind: ${b.kind}`);
  const bvRaw = b.behavior ?? 0;
  const bv =
    typeof bvRaw === 'string'
      ? BIND_BEHAVIOR_MAP[bvRaw]
      : checkInt(bvRaw, 'bind.behavior', 0, 2);
  need(bv !== undefined, `unknown bind.behavior: ${bvRaw}`);
  const code = checkInt(b.code ?? 0, 'bind.code', 0, 255);
  const fl = checkInt(b.flags ?? 0, 'bind.flags', 0, 3);
  if (k === 1) {
    need(code < 40, 'bind.code: ZX key >= 40');
  } else if (k === 2) {
    need(code < 6, 'bind.code: Kempston >= 6');
  }
  return [k, bv, code, fl];
}

function writeFixedText(out, at, size, value, field) {
  const raw = utf8Bytes(value, field, size - 1);
  out.fill(0, at, at + size);
  out.set(raw, at);
}

/**
 * Encodes a 256-byte `CTL1` v1.2 entry matching `curated-overrides.json` / `tools/catalog.py`.
 * @param {number} gameIndex
 * @param {object | Uint8Array} controlsSpec
 * @returns {Uint8Array}
 */
export function encodeCtlRecord(gameIndex, controlsSpec) {
  checkInt(gameIndex, 'gameIndex', 0, 0xffffffff);
  if (controlsSpec instanceof Uint8Array) {
    need(controlsSpec.length === CTL_ENTRY_BYTES, 'raw CTL1 record must be 256 bytes');
    const scCnt = controlsSpec[4];
    const defSc = controlsSpec[5];
    const radCnt = controlsSpec[6];
    const macLen = controlsSpec[7];
    need(
      scCnt >= 1 &&
        scCnt <= 2 &&
        defSc < scCnt &&
        radCnt <= 8 &&
        macLen <= 4 &&
        bytesAllZero(controlsSpec, 240, 256),
      'invalid raw CTL1 entry'
    );
    const out = new Uint8Array(controlsSpec);
    put32le(out, 0, gameIndex);
    return out;
  }

  need(controlsSpec && typeof controlsSpec === 'object', 'controlsSpec must be an object');
  const schemes = controlsSpec.schemes;
  need(
    Array.isArray(schemes) && schemes.length >= 1 && schemes.length <= 2,
    'ctl.schemes must have 1..2 items'
  );
  const defScheme = checkInt(
    controlsSpec.defaultScheme ?? 0,
    'ctl.defaultScheme',
    0,
    schemes.length - 1
  );
  const radial = controlsSpec.radial ?? [];
  need(Array.isArray(radial) && radial.length <= 8, 'ctl.radial must have 0..8 items');
  const macro = controlsSpec.macro ?? [];
  need(Array.isArray(macro) && macro.length <= 4, 'ctl.macro must have 0..4 steps');
  const layerBinds = controlsSpec.layerBinds ?? [];
  need(Array.isArray(layerBinds) && layerBinds.length <= 4, 'ctl.layerBinds must have 0..4 items');

  const out = new Uint8Array(CTL_ENTRY_BYTES);
  put32le(out, 0, gameIndex);
  out[4] = schemes.length;
  out[5] = defScheme;
  out[6] = radial.length;
  out[7] = macro.length;

  for (let si = 0; si < schemes.length; si++) {
    const sc = schemes[si];
    need(sc && typeof sc === 'object', 'invalid scheme entry');
    need(
      Array.isArray(sc.bindings) && sc.bindings.length === 10,
      'scheme.bindings must have 10 items'
    );
    const base = 8 + si * 52;
    writeFixedText(out, base, 12, sc.name, 'scheme.name');
    for (let bi = 0; bi < 10; bi++) {
      const [k, bv, code, fl] = packBinding(sc.bindings[bi]);
      const boff = base + 12 + bi * 4;
      out[boff] = k;
      out[boff + 1] = bv;
      out[boff + 2] = code;
      out[boff + 3] = fl;
    }
  }

  for (let li = 0; li < layerBinds.length; li++) {
    const [k, bv, code, fl] = packBinding(layerBinds[li]);
    const loff = 112 + li * 4;
    out[loff] = k;
    out[loff + 1] = bv;
    out[loff + 2] = code;
    out[loff + 3] = fl;
  }

  for (let mi = 0; mi < macro.length; mi++) {
    const st = macro[mi];
    need(st && typeof st === 'object', 'invalid macro step');
    const code = checkInt(st.code, 'macro.code', 0, 39);
    const fl = checkInt(st.flags ?? 0, 'macro.flags', 0, 3);
    const holdMs = checkInt(st.holdMs ?? 100, 'macro.holdMs', 0, 2550);
    const gapMs = checkInt(st.gapMs ?? 80, 'macro.gapMs', 0, 2550);
    const hold = Math.max(1, Math.min(255, Math.floor(holdMs / 10)));
    const gap = Math.min(255, Math.floor(gapMs / 10));
    const moff = 128 + mi * 4;
    out[moff] = code;
    out[moff + 1] = fl;
    out[moff + 2] = hold;
    out[moff + 3] = gap;
  }

  for (let ri = 0; ri < radial.length; ri++) {
    const sl = radial[ri];
    need(sl && typeof sl === 'object', 'invalid radial slot');
    const [k, bv, code, fl] = packBinding(sl.bind);
    const roff = 144 + ri * 12;
    out[roff] = k;
    out[roff + 1] = bv;
    out[roff + 2] = code;
    out[roff + 3] = fl;
    writeFixedText(out, roff + 4, 8, sl.label, 'radial.label');
  }

  return out;
}

/**
 * Decodes and validates a `SDEKIDX1` v1.0, v1.1, or v1.2 binary catalog.
 * @param {Uint8Array | ArrayBuffer} uint8Array
 */
export function decodeIndex(uint8Array) {
  const data = asUint8Array(uint8Array, 'index');
  need(
    data.length >= HEADER_BYTES && data.length <= MAX_CATALOG_BYTES,
    'index length out of bounds'
  );
  need(asciiBytesEqual(data, 0, 'SDEKIDX1'), 'bad index magic');

  const major = u16le(data, 8);
  const minor = u16le(data, 10);
  const hb = u32le(data, 12);
  const total = u32le(data, 16);
  const generation = u32le(data, 20);
  const ng = u32le(data, 24);
  const nr = u32le(data, 28);
  const go = u32le(data, 32);
  const ro = u32le(data, 36);
  const so = u32le(data, 40);
  const ns = u32le(data, 44);
  const gs = u16le(data, 48);
  const rs = u16le(data, 50);
  const payloadCrc = u32le(data, 52);
  const headerCrc = u32le(data, 56);
  const flags = u32le(data, 60);

  need(major === 1 && hb === HEADER_BYTES && total === data.length, 'invalid index header');
  const validFlags =
    flags === 0 ||
    (minor === 1 && flags === FLAG_V11_NAV) ||
    (minor >= 2 && (flags & ~(FLAG_V11_NAV | FLAG_V12_CTL)) === 0);
  need(validFlags, 'unknown index flags');

  const headerCopy = new Uint8Array(data.subarray(0, HEADER_BYTES));
  headerCopy.fill(0, 56, 60);
  need(
    crc32(headerCopy) === headerCrc && crc32(data.subarray(HEADER_BYTES)) === payloadCrc,
    'index CRC mismatch'
  );

  need(
    ng <= MAX_GAMES &&
      nr <= MAX_RELEASES &&
      gs >= GAME_STRIDE &&
      rs >= RELEASE_STRIDE &&
      go === HEADER_BYTES &&
      ro === go + ng * gs &&
      so === ro + nr * rs,
    'invalid index section layout'
  );

  const hasNav = (flags & FLAG_V11_NAV) !== 0;
  const hasCtl = (flags & FLAG_V12_CTL) !== 0;
  const navBytes = hasNav ? NAV_TRAILER_BYTES : 0;
  const ctlOff = so + ns + navBytes;
  if (hasCtl) {
    need(ctlOff + CTL_HEADER_BYTES <= total, 'truncated CTL1 header');
  } else {
    need(ctlOff === total, 'invalid trailing bytes');
  }

  const readStr = (offset) => {
    need(offset < ns, 'string offset out of range');
    need(offset === 0 || data[so + offset - 1] === 0, 'string boundary violation');
    const limit = Math.min(so + ns, so + offset + MAX_TEXT_BYTES + 1);
    const end = data.indexOf(0, so + offset);
    need(end !== -1 && end < limit, 'unterminated or overlong string');
    return textDecoderFatal.decode(data.subarray(so + offset, end));
  };

  const flatReleases = new Array(nr);
  const seenHashes = new Set();
  for (let i = 0; i < nr; i++) {
    const at = ro + i * rs;
    let sha = '';
    for (let b = 0; b < 32; b++) {
      sha += data[at + b].toString(16).padStart(2, '0');
    }
    need(!seenHashes.has(sha), 'duplicate release hash');
    seenHashes.add(sha);

    const path = readStr(u32le(data, at + 32));
    validateMediaPath(path);
    const bytes = u32le(data, at + 36);
    need(bytes > 0, 'zero-byte release');
    const fmtId = u16le(data, at + 40);
    const mdlId = u16le(data, at + 42);
    const format = FORMAT_NAMES[fmtId];
    const model = MODEL_NAMES[mdlId];
    need(format !== undefined && model !== undefined, 'unknown format or model ID');
    need(
      bytesAllZero(data, at + 44, at + 68) && bytesAllZero(data, at + 72, at + 80),
      'unsupported release fields'
    );
    const label = readStr(u32le(data, at + 68));
    flatReleases[i] = { sha256: sha, path, bytes, format, model, label };
  }

  const games = new Array(ng);
  const seenIds = new Set();
  let nextRelease = 0;
  for (let i = 0; i < ng; i++) {
    const at = go + i * gs;
    const idBytes = new Uint8Array(data.subarray(at, at + 16));
    const id = uuidBytesToString(idBytes);
    need(!seenIds.has(id), 'duplicate game ID');
    seenIds.add(id);

    const title = readStr(u32le(data, at + 16));
    const titleBytes = textEncoder.encode(title);
    need(titleBytes.length > 0 && titleBytes.length <= 255, 'invalid title');
    const sort = readStr(u32le(data, at + 20));
    const details = readStr(u32le(data, at + 24));
    const first = u32le(data, at + 28);
    const count = u16le(data, at + 32);
    const gf = u16le(data, at + 34);
    const artOffset = u32le(data, at + 36);
    const artLength = u32le(data, at + 40);
    const defaultRelease = u16le(data, at + 44);
    const reserved16 = u16le(data, at + 46);
    const collectionMask = u32le(data, at + 48);
    const detailsLen = u32le(data, at + 52);

    need(
      gf === 0 && reserved16 === 0 && bytesAllZero(data, at + 56, at + 64),
      'unsupported game reserved fields'
    );
    need(
      first === nextRelease &&
        count > 0 &&
        first + count <= nr &&
        defaultRelease < count &&
        textEncoder.encode(details).length === detailsLen,
      'invalid game ownership or details length'
    );
    nextRelease += count;

    const artBase = ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES;
    const validArt =
      (artOffset === 0 && artLength === 0) ||
      (artOffset >= artBase &&
        (artLength === TILE_V10_BYTES || artLength === TILE_V11_BYTES) &&
        (artOffset - artBase) % artLength === 0);
    need(validArt, 'invalid artwork reference');

    games[i] = {
      id,
      idBytes,
      title,
      sort,
      details,
      releases: flatReleases.slice(first, first + count),
      defaultRelease,
      collectionMask,
      artOffset,
      artLength,
      ctlRaw: null,
    };
  }
  need(nextRelease === nr, 'orphan releases');

  let azJump = null;
  const collections = {};
  if (hasNav) {
    const navAt = so + ns;
    need(asciiBytesEqual(data, navAt, 'NAV1'), 'invalid NAV1 magic');
    need(bytesAllZero(data, navAt + 240, navAt + 248), 'non-zero NAV1 reserved bytes');
    azJump = new Array(27);
    for (let i = 0; i < 27; i++) {
      const jmp = u32le(data, navAt + 4 + i * 4);
      need(jmp === INVALID_U32 || jmp < ng, 'azJump out of bounds');
      azJump[i] = jmp;
    }
    for (let bit = 0; bit < 32; bit++) {
      const off = u32le(data, navAt + 112 + bit * 4);
      if (off !== INVALID_U32) {
        collections[bit] = readStr(off);
      }
    }
  }

  if (hasCtl) {
    need(asciiBytesEqual(data, ctlOff, 'CTL1'), 'invalid CTL1 magic');
    const ccount = u32le(data, ctlOff + 4);
    const cstride = u16le(data, ctlOff + 8);
    const cver = u16le(data, ctlOff + 10);
    const cres = u32le(data, ctlOff + 12);
    need(
      cver === 1 && cres === 0 && cstride >= CTL_ENTRY_BYTES && ccount <= ng,
      'invalid CTL1 header'
    );
    need(total === ctlOff + CTL_HEADER_BYTES + ccount * cstride, 'CTL1 length mismatch');

    let prevIdx = -1;
    for (let ci = 0; ci < ccount; ci++) {
      const eoff = ctlOff + CTL_HEADER_BYTES + ci * cstride;
      const gidx = u32le(data, eoff);
      need(gidx < ng && gidx > prevIdx, 'invalid or unsorted CTL1 gameIndex');
      prevIdx = gidx;
      const scCnt = data[eoff + 4];
      const defSc = data[eoff + 5];
      const radCnt = data[eoff + 6];
      const macLen = data[eoff + 7];
      need(
        scCnt >= 1 &&
          scCnt <= 2 &&
          defSc < scCnt &&
          radCnt <= 8 &&
          macLen <= 4 &&
          bytesAllZero(data, eoff + 240, eoff + 256),
        'invalid CTL1 entry'
      );
      games[gidx].ctlRaw = new Uint8Array(data.subarray(eoff, eoff + CTL_ENTRY_BYTES));
    }
  }

  return {
    major: 1,
    minor,
    flags,
    generation,
    collections,
    azJump,
    hasCtl,
    games,
  };
}

function normalizeCollectionEntries(collections) {
  const entries = [];
  if (!collections) return entries;
  if (Array.isArray(collections)) {
    need(collections.length <= 32, 'too many collections');
    for (let bit = 0; bit < collections.length; bit++) {
      const name = collections[bit];
      if (name === undefined || name === null || name === '') continue;
      utf8Bytes(name, 'collection', 64);
      entries.push([bit, name]);
    }
  } else if (collections instanceof Map) {
    for (const [bit, name] of collections.entries()) {
      const b = checkInt(Number(bit), 'collection bit', 0, 31);
      need(typeof name === 'string' && name.length > 0, 'empty collection name');
      utf8Bytes(name, 'collection', 64);
      entries.push([b, name]);
    }
  } else if (typeof collections === 'object') {
    for (const [bitKey, name] of Object.entries(collections)) {
      const b = checkInt(Number(bitKey), 'collection bit', 0, 31);
      need(typeof name === 'string' && name.length > 0, 'empty collection name');
      utf8Bytes(name, 'collection', 64);
      entries.push([b, name]);
    }
  } else {
    throw new TypeError('collections must be an array, object, or Map');
  }
  entries.sort((a, b) => a[0] - b[0]);
  return entries;
}

function resolveGameIdBytes(game) {
  if (game.idBytes !== undefined && game.idBytes !== null) {
    const b = asUint8Array(game.idBytes, 'game.idBytes');
    need(b.length === 16, 'game.idBytes must be 16 bytes');
    return new Uint8Array(b);
  }
  if (typeof game.id === 'string') {
    return uuidStringToBytes(game.id);
  }
  throw new Error('game requires idBytes or id');
}

function resolveFormatId(fmt) {
  if (typeof fmt === 'number') {
    checkInt(fmt, 'release.format', 0, FORMAT_NAMES.length - 1);
    return fmt;
  }
  const id = FORMAT_IDS[String(fmt || '').toLowerCase()];
  need(id !== undefined, `unknown format: ${fmt}`);
  return id;
}

function resolveModelId(mdl) {
  if (mdl === undefined || mdl === null) return MODEL_IDS['48k'];
  if (typeof mdl === 'number') {
    need(MODEL_NAMES[mdl] !== undefined, `unknown modelId: ${mdl}`);
    return mdl;
  }
  const id = MODEL_IDS[String(mdl).toLowerCase()];
  need(id !== undefined, `unknown model: ${mdl}`);
  return id;
}

function resolveSha256Bytes(sha) {
  if (sha instanceof Uint8Array) {
    need(sha.length === 32, 'sha256 bytes must be 32 bytes');
    let hex = '';
    for (let i = 0; i < 32; i++) hex += sha[i].toString(16).padStart(2, '0');
    return { bytes: new Uint8Array(sha), hex };
  }
  need(typeof sha === 'string' && /^[0-9a-fA-F]{64}$/.test(sha), 'invalid release sha256');
  const hex = sha.toLowerCase();
  const bytes = new Uint8Array(32);
  for (let i = 0; i < 32; i++) {
    bytes[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return { bytes, hex };
}

/**
 * Encodes a `SDEKIDX1` v1.2 (or v1.0/v1.1) binary catalog.
 * Games are canonically sorted by `(sortAlias(title), idBytes)`.
 * @param {{ generation?: number, collections?: string[] | Record<number, string>, games: object[], minor?: number }} opts
 * @returns {Uint8Array}
 */
export function encodeIndex({ generation = 1, collections = [], games = [], minor = 2 } = {}) {
  checkInt(generation, 'generation', 1, 0xffffffff);
  checkInt(minor, 'minor', 0, 2);
  need(Array.isArray(games) && games.length <= MAX_GAMES, 'invalid games array');

  const collectionEntries = normalizeCollectionEntries(collections);

  // Canonical sort: (UTF-8 sortAlias(title), raw 16-byte UUID).
  const prepared = games.map((g) => {
    const idBytes = resolveGameIdBytes(g);
    const sortKey = g.sort ? String(g.sort) : sortAlias(g.title);
    const sortKeyBytes = textEncoder.encode(sortAlias(g.title));
    return { game: g, idBytes, sortKey, sortKeyBytes };
  });
  prepared.sort((a, b) => {
    const c = compareBytes(a.sortKeyBytes, b.sortKeyBytes);
    return c !== 0 ? c : compareBytes(a.idBytes, b.idBytes);
  });

  // String table builder (UTF-8, NUL-terminated, deduplicated).
  const stringChunks = [];
  let stringByteLen = 0;
  const interned = new Map();
  const intern = (str, field = 'string', maxBytes = MAX_TEXT_BYTES) => {
    const raw = utf8Bytes(str, field, maxBytes);
    const existing = interned.get(str);
    if (existing !== undefined) return existing;
    const off = stringByteLen;
    need(off + raw.length + 1 <= 0xffffffff, 'string table overflow');
    stringChunks.push(raw, new Uint8Array([0]));
    stringByteLen += raw.length + 1;
    interned.set(str, off);
    return off;
  };

  const gameRecords = new Uint8Array(prepared.length * GAME_STRIDE);
  const releaseChunks = [];
  const seenIds = new Set();
  const seenHashes = new Set();
  const azJump = new Array(27).fill(INVALID_U32);
  const ctlEntries = [];
  let nextRel = 0;

  for (let idx = 0; idx < prepared.length; idx++) {
    const { game, idBytes, sortKey } = prepared[idx];
    const idStr = uuidBytesToString(idBytes);
    need(!seenIds.has(idStr), 'duplicate game ID');
    seenIds.add(idStr);

    need(typeof game.title === 'string' && game.title.length > 0, 'invalid game title');
    utf8Bytes(game.title, 'title', 255);
    need(
      Array.isArray(game.releases) && game.releases.length > 0 && game.releases.length <= 65535,
      'invalid game releases'
    );
    const defaultRelease = checkInt(
      game.defaultRelease ?? 0,
      'defaultRelease',
      0,
      game.releases.length - 1
    );
    const collectionMask = checkInt(game.collectionMask ?? 0, 'collectionMask', 0, 0xffffffff);
    const artOffset = checkInt(game.artOffset ?? 0, 'artOffset', 0, 0xffffffff);
    const artLength = checkInt(game.artLength ?? 0, 'artLength', 0, 0xffffffff);

    const artBase = ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES;
    const validArt =
      (artOffset === 0 && artLength === 0) ||
      (artOffset >= artBase &&
        (artLength === TILE_V10_BYTES || artLength === TILE_V11_BYTES) &&
        (artOffset - artBase) % artLength === 0);
    need(validArt, 'invalid artwork reference');

    if (game.ctlRaw) {
      need(minor >= 2, 'CTL1 controls metadata requires minor >= 2');
      ctlEntries.push(encodeCtlRecord(idx, game.ctlRaw));
    } else if (game.controls) {
      need(minor >= 2, 'CTL1 controls metadata requires minor >= 2');
      ctlEntries.push(encodeCtlRecord(idx, game.controls));
    }

    const bucket = azBucket(game.title);
    if (azJump[bucket] === INVALID_U32) {
      azJump[bucket] = idx;
    }

    for (const rel of game.releases) {
      validateMediaPath(rel.path);
      const { bytes: shaBytes, hex: shaHex } = resolveSha256Bytes(rel.sha256);
      need(!seenHashes.has(shaHex), 'duplicate release hash');
      seenHashes.add(shaHex);
      const relSize = checkInt(rel.bytes, 'release.bytes', 1, 0xffffffff);
      const fmtId = resolveFormatId(rel.format);
      const mdlId = resolveModelId(rel.model);
      const labelStr = rel.label ?? rel.path;

      const r = new Uint8Array(RELEASE_STRIDE);
      r.set(shaBytes, 0);
      put32le(r, 32, intern(rel.path, 'release.path'));
      put32le(r, 36, relSize);
      put16le(r, 40, fmtId);
      put16le(r, 42, mdlId);
      put32le(r, 68, intern(labelStr, 'release.label'));
      releaseChunks.push(r);
    }

    const detailsStr = game.details ?? '';
    const detailsByteLen = utf8Bytes(detailsStr, 'details').length;
    const gOff = idx * GAME_STRIDE;
    gameRecords.set(idBytes, gOff);
    put32le(gameRecords, gOff + 16, intern(game.title, 'title', 255));
    put32le(gameRecords, gOff + 20, intern(sortKey, 'sort'));
    put32le(gameRecords, gOff + 24, intern(detailsStr, 'details'));
    put32le(gameRecords, gOff + 28, nextRel);
    put16le(gameRecords, gOff + 32, game.releases.length);
    put16le(gameRecords, gOff + 34, 0);
    put32le(gameRecords, gOff + 36, artOffset);
    put32le(gameRecords, gOff + 40, artLength);
    put16le(gameRecords, gOff + 44, defaultRelease);
    put16le(gameRecords, gOff + 46, 0);
    put32le(gameRecords, gOff + 48, collectionMask);
    put32le(gameRecords, gOff + 52, detailsByteLen);

    nextRel += game.releases.length;
    need(nextRel <= MAX_RELEASES, 'too many releases');
  }

  let flags = 0;
  let navBlob = new Uint8Array(0);
  if (minor >= 1) {
    const colOffsets = new Array(32).fill(INVALID_U32);
    for (const [bit, name] of collectionEntries) {
      colOffsets[bit] = intern(name, 'collection', 64);
    }
    navBlob = new Uint8Array(NAV_TRAILER_BYTES);
    writeAscii(navBlob, 0, 'NAV1');
    for (let i = 0; i < 27; i++) {
      put32le(navBlob, 4 + i * 4, azJump[i]);
    }
    for (let i = 0; i < 32; i++) {
      put32le(navBlob, 112 + i * 4, colOffsets[i]);
    }
    flags |= FLAG_V11_NAV;
  }

  let ctlBlob = new Uint8Array(0);
  if (minor >= 2) {
    ctlBlob = new Uint8Array(CTL_HEADER_BYTES + ctlEntries.length * CTL_ENTRY_BYTES);
    writeAscii(ctlBlob, 0, 'CTL1');
    put32le(ctlBlob, 4, ctlEntries.length);
    put16le(ctlBlob, 8, CTL_ENTRY_BYTES);
    put16le(ctlBlob, 10, 1);
    put32le(ctlBlob, 12, 0);
    for (let i = 0; i < ctlEntries.length; i++) {
      ctlBlob.set(ctlEntries[i], CTL_HEADER_BYTES + i * CTL_ENTRY_BYTES);
    }
    flags |= FLAG_V12_CTL;
  }

  const releaseByteLen = releaseChunks.length * RELEASE_STRIDE;
  const go = HEADER_BYTES;
  const ro = go + gameRecords.length;
  const so = ro + releaseByteLen;
  const ns = stringByteLen;
  const total = HEADER_BYTES + gameRecords.length + releaseByteLen + ns + navBlob.length + ctlBlob.length;
  need(total <= MAX_CATALOG_BYTES, 'catalog exceeds 64 MiB');

  const out = new Uint8Array(total);
  writeAscii(out, 0, 'SDEKIDX1');
  put16le(out, 8, 1);
  put16le(out, 10, minor);
  put32le(out, 12, HEADER_BYTES);
  put32le(out, 16, total);
  put32le(out, 20, generation);
  put32le(out, 24, prepared.length);
  put32le(out, 28, nextRel);
  put32le(out, 32, go);
  put32le(out, 36, ro);
  put32le(out, 40, so);
  put32le(out, 44, ns);
  put16le(out, 48, GAME_STRIDE);
  put16le(out, 50, RELEASE_STRIDE);
  put32le(out, 60, flags);

  out.set(gameRecords, go);
  for (let i = 0; i < releaseChunks.length; i++) {
    out.set(releaseChunks[i], ro + i * RELEASE_STRIDE);
  }
  let sCursor = so;
  for (const chunk of stringChunks) {
    out.set(chunk, sCursor);
    sCursor += chunk.length;
  }
  out.set(navBlob, so + ns);
  out.set(ctlBlob, so + ns + navBlob.length);

  put32le(out, 52, crc32(out.subarray(HEADER_BYTES)));
  put32le(out, 56, crc32(out.subarray(0, HEADER_BYTES)));
  return out;
}

/**
 * Builds the default 768-byte UI palette using `UI_COLORS_RGB` (entries 0..11).
 * @returns {Uint8Array}
 */
export function buildUiPalette768() {
  const pal = new Uint8Array(ART_GLOBAL_PAL_BYTES);
  for (let i = 0; i < UI_COLORS_RGB.length; i++) {
    const [r, g, b] = UI_COLORS_RGB[i];
    pal[i * 3] = r;
    pal[i * 3 + 1] = g;
    pal[i * 3 + 2] = b;
  }
  return pal;
}

/**
 * Decodes and validates a `SDEKART1` v1.0 or v1.1 container.
 * Returns normalized 9,008-byte v1.1 `tileBytes` entries for every tile.
 * @param {Uint8Array | ArrayBuffer} uint8Array
 * @returns {{ major: number, minor: number, paletteVersion: number, uiPalette768: Uint8Array, tiles: Uint8Array[] }}
 */
export function decodeArtwork(uint8Array) {
  const data = asUint8Array(uint8Array, 'artwork');
  need(
    data.length >= ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES && data.length <= MAX_CATALOG_BYTES,
    'artwork length out of bounds'
  );
  need(asciiBytesEqual(data, 0, 'SDEKART1'), 'bad artwork magic');

  const major = u16le(data, 8);
  const minor = u16le(data, 10);
  const w = u16le(data, 12);
  const h = u16le(data, 14);
  const stride = u16le(data, 16);
  const colors = u16le(data, 18);
  const paletteVersion = u32le(data, 20);
  const count = u32le(data, 24);
  const total = u32le(data, 28);
  const payloadCrc = u32le(data, 32);
  const headerCrc = u32le(data, 36);

  need(
    major === 1 && w === 80 && h === 104 && stride === 80 && colors === 256,
    'unsupported artwork geometry'
  );
  need(
    (minor === 0 && paletteVersion === 1) || (minor === 1 && paletteVersion === 2),
    'unsupported artwork version'
  );

  const tileStride = minor === 1 ? TILE_V11_BYTES : TILE_V10_BYTES;
  need(
    total === data.length &&
      count <= MAX_GAMES &&
      total === ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES + count * tileStride,
    'artwork bounds mismatch'
  );

  const headerCopy = new Uint8Array(data.subarray(0, ART_HEADER_BYTES));
  headerCopy.fill(0, 36, 40);
  need(
    crc32(headerCopy) === headerCrc && crc32(data.subarray(ART_HEADER_BYTES)) === payloadCrc,
    'artwork CRC mismatch'
  );

  const uiPalette768 = new Uint8Array(
    data.subarray(ART_HEADER_BYTES, ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES)
  );
  const v10Pal672 = uiPalette768.subarray(32 * 3, 256 * 3);
  const tiles = new Array(count);

  for (let i = 0; i < count; i++) {
    const offset = ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES + i * tileStride;
    need(asciiBytesEqual(data, offset, 'TILE'), 'bad tile magic');
    const tw = u16le(data, offset + 4);
    const th = u16le(data, offset + 6);
    const ts = u16le(data, offset + 8);
    const flags = u16le(data, offset + 10);
    const tileCrc = u32le(data, offset + 12);
    const body = data.subarray(offset + TILE_HEADER_BYTES, offset + tileStride);
    need(crc32(body) === tileCrc, 'tile CRC mismatch');

    if (minor === 0) {
      need(tw === 80 && th === 104 && ts === 80 && flags === 0, 'invalid v1.0 tile header');
      const normalized = new Uint8Array(TILE_V11_BYTES);
      writeAscii(normalized, 0, 'TILE');
      put16le(normalized, 4, 80);
      put16le(normalized, 6, 104);
      put16le(normalized, 8, 80);
      put16le(normalized, 10, 1);
      normalized.set(v10Pal672, TILE_HEADER_BYTES);
      const pixOut = normalized.subarray(TILE_HEADER_BYTES + COVER_PALETTE_BYTES);
      for (let p = 0; p < TILE_PIXEL_AREA; p++) {
        const idx = body[p];
        pixOut[p] = idx < 32 ? 32 : idx;
      }
      put32le(normalized, 12, crc32(normalized.subarray(TILE_HEADER_BYTES)));
      tiles[i] = normalized;
    } else {
      need(
        tw >= 1 && tw <= 80 && th >= 1 && th <= 104 && ts === tw && flags === 1,
        'invalid v1.1 tile header'
      );
      const pixLen = tw * th;
      const pixStart = COVER_PALETTE_BYTES;
      const pixEnd = pixStart + pixLen;
      for (let p = pixStart; p < pixEnd; p++) {
        need(body[p] >= 32, 'reserved UI palette index in cover');
      }
      need(bytesAllZero(body, pixEnd, body.length), 'nonzero tile padding');
      tiles[i] = new Uint8Array(data.subarray(offset, offset + TILE_V11_BYTES));
    }
  }

  return {
    major: 1,
    minor,
    paletteVersion,
    uiPalette768,
    tiles,
  };
}

function normalizeV11Tile(tileInput) {
  if (tileInput instanceof Uint8Array || tileInput instanceof ArrayBuffer) {
    const raw = asUint8Array(tileInput, 'tileBytes');
    need(raw.length === TILE_V11_BYTES, 'v1.1 tile must be 9,008 bytes');
    need(asciiBytesEqual(raw, 0, 'TILE'), 'bad tile magic');
    const tw = u16le(raw, 4);
    const th = u16le(raw, 6);
    const ts = u16le(raw, 8);
    const flags = u16le(raw, 10);
    need(
      tw >= 1 && tw <= 80 && th >= 1 && th <= 104 && ts === tw && flags === 1,
      'invalid v1.1 tile header'
    );
    const pixLen = tw * th;
    const body = raw.subarray(TILE_HEADER_BYTES);
    for (let p = COVER_PALETTE_BYTES; p < COVER_PALETTE_BYTES + pixLen; p++) {
      need(body[p] >= 32, 'reserved UI palette index in cover');
    }
    need(bytesAllZero(body, COVER_PALETTE_BYTES + pixLen, body.length), 'nonzero tile padding');
    const tileCrc = u32le(raw, 12);
    need(crc32(body) === tileCrc, 'tile CRC mismatch');
    return new Uint8Array(raw);
  }

  need(tileInput && typeof tileInput === 'object', 'invalid tile entry');
  if (tileInput.tileBytes) {
    return normalizeV11Tile(tileInput.tileBytes);
  }
  const tw = checkInt(tileInput.width, 'tile.width', 1, 80);
  const th = checkInt(tileInput.height, 'tile.height', 1, 104);
  const pal672 = asUint8Array(tileInput.pal672, 'tile.pal672');
  const pixels = asUint8Array(tileInput.pixels, 'tile.pixels');
  need(pal672.length === COVER_PALETTE_BYTES, 'tile.pal672 must be 672 bytes');
  need(pixels.length === tw * th, 'tile.pixels length mismatch');
  for (let i = 0; i < pixels.length; i++) {
    need(pixels[i] >= 32, 'cover pixel uses reserved UI index (<32)');
  }

  const out = new Uint8Array(TILE_V11_BYTES);
  writeAscii(out, 0, 'TILE');
  put16le(out, 4, tw);
  put16le(out, 6, th);
  put16le(out, 8, tw);
  put16le(out, 10, 1);
  out.set(pal672, TILE_HEADER_BYTES);
  out.set(pixels, TILE_HEADER_BYTES + COVER_PALETTE_BYTES);
  put32le(out, 12, crc32(out.subarray(TILE_HEADER_BYTES)));
  return out;
}

/**
 * Encodes a `SDEKART1` v1.1 artwork container from normalized 9,008-byte tiles (or `{ width, height, pal672, pixels }`).
 * @param {{ tiles?: Array<Uint8Array | object>, uiPalette768?: Uint8Array }} opts
 * @returns {Uint8Array}
 */
export function encodeArtwork({ tiles = [], uiPalette768 } = {}) {
  need(Array.isArray(tiles) && tiles.length <= MAX_GAMES, 'invalid tiles list');
  const pal = uiPalette768 ? asUint8Array(uiPalette768, 'uiPalette768') : buildUiPalette768();
  need(pal.length === ART_GLOBAL_PAL_BYTES, 'uiPalette768 must be 768 bytes');

  const total = ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES + tiles.length * TILE_V11_BYTES;
  need(total <= MAX_CATALOG_BYTES, 'artwork exceeds 64 MiB');

  const out = new Uint8Array(total);
  writeAscii(out, 0, 'SDEKART1');
  put16le(out, 8, 1);
  put16le(out, 10, 1);
  put16le(out, 12, 80);
  put16le(out, 14, 104);
  put16le(out, 16, 80);
  put16le(out, 18, 256);
  put32le(out, 20, 2);
  put32le(out, 24, tiles.length);
  put32le(out, 28, total);

  out.set(pal, ART_HEADER_BYTES);
  for (let i = 0; i < tiles.length; i++) {
    const tileBytes = normalizeV11Tile(tiles[i]);
    out.set(tileBytes, ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES + i * TILE_V11_BYTES);
  }

  put32le(out, 32, crc32(out.subarray(ART_HEADER_BYTES)));
  put32le(out, 36, crc32(out.subarray(0, ART_HEADER_BYTES)));
  return out;
}

function deriveUniqueGameId(canonicalKey, mediaPath, usedIds) {
  let candidate = uuid5Bytes(canonicalKey);
  let hex = uuidBytesToString(candidate);
  if (!usedIds.has(hex)) {
    usedIds.add(hex);
    return candidate;
  }
  candidate = uuid5Bytes(`${canonicalKey}::${mediaPath}`);
  hex = uuidBytesToString(candidate);
  if (!usedIds.has(hex)) {
    usedIds.add(hex);
    return candidate;
  }
  for (let n = 1; ; n++) {
    candidate = uuid5Bytes(`${canonicalKey}::${mediaPath}#${n}`);
    hex = uuidBytesToString(candidate);
    if (!usedIds.has(hex)) {
      usedIds.add(hex);
      return candidate;
    }
  }
}

/**
 * Merges incoming games into an existing `index.bin` + `artwork.bin` while preserving
 * every existing game's immutable 16-byte `game_id`, metadata, `CTL1` controls, and artwork tiles.
 * @param {{
 *   existingIndexBytes?: Uint8Array | null,
 *   existingArtworkBytes?: Uint8Array | null,
 *   incomingGames: Array<{
 *     slug?: string,
 *     title: string,
 *     details?: string,
 *     mediaPath: string,
 *     mediaSha256Hex: string,
 *     mediaBytes: number,
 *     format: string | number,
 *     model?: string | number,
 *     releaseLabel?: string,
 *     controls?: object | Uint8Array | null,
 *     ctlRaw?: Uint8Array | null,
 *     tileBytes?: Uint8Array | object | null,
 *     collectionMask?: number,
 *   }>
 * }} opts
 */
export function mergeLibraryEntries({
  existingIndexBytes = null,
  existingArtworkBytes = null,
  incomingGames = [],
} = {}) {
  need(Array.isArray(incomingGames), 'incomingGames must be an array');

  const existingIndex =
    existingIndexBytes && existingIndexBytes.length > 0 ? decodeIndex(existingIndexBytes) : null;
  const existingArtwork =
    existingArtworkBytes && existingArtworkBytes.length > 0
      ? decodeArtwork(existingArtworkBytes)
      : null;

  const collections = existingIndex ? { ...existingIndex.collections } : {};
  const priorGeneration = existingIndex ? existingIndex.generation : 0;
  const nextGeneration = priorGeneration + 1;

  const entries = [];
  const usedIds = new Set();
  const bySha = new Map();
  const byPath = new Map();
  const byNormTitle = new Map();

  if (existingIndex) {
    for (const g of existingIndex.games) {
      let existingTile = null;
      if (g.artLength > 0 && existingArtwork) {
        const base = ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES;
        if (g.artOffset >= base && (g.artOffset - base) % g.artLength === 0) {
          const tileIdx = (g.artOffset - base) / g.artLength;
          if (tileIdx >= 0 && tileIdx < existingArtwork.tiles.length) {
            existingTile = existingArtwork.tiles[tileIdx];
          }
        }
      }

      const entryIdx = entries.length;
      usedIds.add(g.id);
      entries.push({
        id: g.id,
        idBytes: new Uint8Array(g.idBytes),
        title: g.title,
        sort: g.sort,
        details: g.details,
        releases: g.releases.map((r) => ({ ...r })),
        defaultRelease: g.defaultRelease,
        collectionMask: g.collectionMask,
        artOffset: 0,
        artLength: 0,
        ctlRaw: g.ctlRaw ? new Uint8Array(g.ctlRaw) : null,
        controls: null,
        tileBytes: existingTile ? new Uint8Array(existingTile) : null,
      });

      for (const rel of g.releases) {
        bySha.set(rel.sha256.toLowerCase(), entryIdx);
        byPath.set(commonRelative(rel.path).toLowerCase(), entryIdx);
      }
      const norm = normalizeTitle(g.title) || sortAlias(g.title);
      if (norm && !byNormTitle.has(norm)) {
        byNormTitle.set(norm, entryIdx);
      }
    }
  }

  let addedCount = 0;
  const updatedIndices = new Set();

  for (const inc of incomingGames) {
    need(inc && typeof inc === 'object', 'incoming game must be an object');
    need(typeof inc.title === 'string' && inc.title.length > 0, 'incoming game missing title');
    validateMediaPath(inc.mediaPath);
    const { hex: shaHex } = resolveSha256Bytes(inc.mediaSha256Hex);
    const relBytes = checkInt(inc.mediaBytes, 'mediaBytes', 1, 0xffffffff);
    const normPath = commonRelative(inc.mediaPath).toLowerCase();
    const normTitle = normalizeTitle(inc.title) || sortAlias(inc.title);

    const releaseObj = {
      sha256: shaHex,
      path: inc.mediaPath,
      bytes: relBytes,
      format: inc.format,
      model: inc.model ?? '48k',
      label: inc.releaseLabel ?? inc.mediaPath,
    };

    let matchIdx = bySha.get(shaHex);
    if (matchIdx === undefined) matchIdx = byPath.get(normPath);
    if (matchIdx === undefined && normTitle) matchIdx = byNormTitle.get(normTitle);

    if (matchIdx !== undefined) {
      const target = entries[matchIdx];
      updatedIndices.add(matchIdx);

      // Update release in-place by sha256 or path, or append if genuinely new release.
      const existingRelIdx = target.releases.findIndex(
        (r) =>
          r.sha256.toLowerCase() === shaHex ||
          commonRelative(r.path).toLowerCase() === normPath
      );
      if (existingRelIdx >= 0) {
        const oldSha = target.releases[existingRelIdx].sha256.toLowerCase();
        const oldPath = commonRelative(target.releases[existingRelIdx].path).toLowerCase();
        if (oldSha !== shaHex) bySha.delete(oldSha);
        if (oldPath !== normPath) byPath.delete(oldPath);
        target.releases[existingRelIdx] = releaseObj;
      } else {
        target.releases.push(releaseObj);
      }
      bySha.set(shaHex, matchIdx);
      byPath.set(normPath, matchIdx);

      if (inc.title) {
        target.title = inc.title;
        target.sort = sortAlias(inc.title);
      }
      if (inc.details !== undefined && inc.details !== null && inc.details !== '') {
        target.details = inc.details;
      }
      if (inc.collectionMask !== undefined) {
        target.collectionMask = checkInt(inc.collectionMask, 'collectionMask', 0, 0xffffffff);
      }
      if (inc.ctlRaw) {
        target.ctlRaw = new Uint8Array(inc.ctlRaw);
        target.controls = null;
      } else if (inc.controls) {
        target.controls = inc.controls;
        target.ctlRaw = null;
      }
      if (inc.tileBytes) {
        target.tileBytes = normalizeV11Tile(inc.tileBytes);
      }
    } else {
      const canonicalKey = inc.slug || normTitle || inc.title;
      const idBytes = deriveUniqueGameId(canonicalKey, inc.mediaPath, usedIds);
      const id = uuidBytesToString(idBytes);
      const entryIdx = entries.length;
      entries.push({
        id,
        idBytes,
        title: inc.title,
        sort: sortAlias(inc.title),
        details: inc.details ?? '',
        releases: [releaseObj],
        defaultRelease: 0,
        collectionMask: checkInt(inc.collectionMask ?? 0, 'collectionMask', 0, 0xffffffff),
        artOffset: 0,
        artLength: 0,
        ctlRaw: inc.ctlRaw ? new Uint8Array(inc.ctlRaw) : null,
        controls: inc.controls ?? null,
        tileBytes: inc.tileBytes ? normalizeV11Tile(inc.tileBytes) : null,
      });
      bySha.set(shaHex, entryIdx);
      byPath.set(normPath, entryIdx);
      if (normTitle && !byNormTitle.has(normTitle)) {
        byNormTitle.set(normTitle, entryIdx);
      }
      addedCount += 1;
    }
  }

  // Sort canonically first so artwork tile offsets align cleanly with sorted game order.
  entries.sort((a, b) => {
    const c = compareBytes(
      textEncoder.encode(sortAlias(a.title)),
      textEncoder.encode(sortAlias(b.title))
    );
    return c !== 0 ? c : compareBytes(a.idBytes, b.idBytes);
  });

  const tiles = [];
  for (const entry of entries) {
    if (entry.tileBytes) {
      const tileIdx = tiles.length;
      entry.artOffset = ART_HEADER_BYTES + ART_GLOBAL_PAL_BYTES + tileIdx * TILE_V11_BYTES;
      entry.artLength = TILE_V11_BYTES;
      tiles.push(entry.tileBytes);
    } else {
      entry.artOffset = 0;
      entry.artLength = 0;
    }
  }

  const artworkBytes =
    tiles.length > 0
      ? encodeArtwork({
          tiles,
          uiPalette768: existingArtwork ? existingArtwork.uiPalette768 : undefined,
        })
      : null;

  const indexBytes = encodeIndex({
    generation: nextGeneration,
    collections,
    games: entries,
    minor: 2,
  });

  return {
    indexBytes,
    artworkBytes,
    addedCount,
    updatedCount: updatedIndices.size,
    totalGames: entries.length,
    generation: nextGeneration,
  };
}
