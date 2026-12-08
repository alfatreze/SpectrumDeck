// SpectrumDeck custom game validator, ZXDB + curated CTL1 controls lookup,
// and Omega-style Libretro online metadata & cover art enrichment.
// Zero external dependencies; runs in modern browsers and Node.

import {
  COMMON_REL_MAX_BYTES,
  crc32,
  isCp437String,
  normalizeTitle,
} from './catalog.js';

export const LAUNCHABLE_EXTS = new Set(['tap', 'tzx', 'z80', 'sna']);
export const UNSUPPORTED_EXTS = new Set([
  'dsk',
  'trd',
  'vhd',
  'szx',
  'zip',
  '7z',
  'rar',
  'rom',
  'bin',
  'scr',
]);

const STRIP_MEDIA_EXT_RE =
  /\.(?:tap|tzx|z80|sna|dsk|trd|vhd|szx|zip|7z|rar|rom|bin|scr|slt|sp|mdr|fdi|scl|td0|udi|png|jpe?g|webp|bmp|gif)$/i;

const textEncoder = new TextEncoder();

// ---------------------------------------------------------------------------
// Pure-JS synchronous SHA-256 (FIPS 180-4) for release identities
// ---------------------------------------------------------------------------
const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function sha256Hex(bytes) {
  const bitLen = BigInt(bytes.length) * 8n;
  const paddedLen = Math.ceil((bytes.length + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(bytes, 0);
  padded[bytes.length] = 0x80;
  const view = new DataView(padded.buffer);
  view.setBigUint64(paddedLen - 8, bitLen, false);

  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;

  const w = new Uint32Array(64);
  const rotr = (x, n) => ((x >>> n) | (x << (32 - n))) >>> 0;

  for (let off = 0; off < paddedLen; off += 64) {
    for (let i = 0; i < 16; i++) {
      w[i] = view.getUint32(off + i * 4, false);
    }
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }

    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;

    for (let i = 0; i < 64; i++) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;

      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }

    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }

  const out = [h0, h1, h2, h3, h4, h5, h6, h7];
  return out.map((n) => n.toString(16).padStart(8, '0')).join('');
}

function asUint8Array(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError('Expected Uint8Array or ArrayBuffer.');
}

function u16le(data, at) {
  return data[at] | (data[at + 1] << 8);
}

function u24le(data, at) {
  return data[at] | (data[at + 1] << 8) | (data[at + 2] << 16);
}

function u32le(data, at) {
  return (
    (data[at] | (data[at + 1] << 8) | (data[at + 2] << 16) | (data[at + 3] << 24)) >>> 0
  );
}

function basenameOf(name) {
  return String(name || '').split(/[\\/]/).pop() || '';
}

function stripMediaExtension(name) {
  return basenameOf(name).replace(STRIP_MEDIA_EXT_RE, '');
}

/**
 * Normalizes a game title or filename into a canonical lookup key matching
 * `tools/catalog.py::normalize_title` and `integrations/pocketsync/src/controls_db.rs`.
 * @param {string} titleOrFilename
 * @returns {string}
 */
export function normalizeGameKey(titleOrFilename) {
  return normalizeTitle(stripMediaExtension(titleOrFilename));
}

/**
 * Cleans a filename for Analogue Pocket APF CP437 path rules and enforces that
 * `Games/<filename>` remains strictly within the 227-byte `SD_CATALOG_CONTRACT.md` limit.
 * @param {string} filename
 * @returns {string}
 */
export function sanitizeCp437Filename(filename) {
  const base = basenameOf(filename).trim();
  const dotIdx = base.lastIndexOf('.');
  let rawStem = base;
  let ext = '';
  if (dotIdx > 0 && base.length - dotIdx <= 12) {
    const candidateExt = base.slice(dotIdx).toLowerCase();
    if (/^\.[a-z0-9]+$/.test(candidateExt)) {
      rawStem = base.slice(0, dotIdx);
      ext = candidateExt;
    }
  }

  let cleaned = '';
  for (const ch of rawStem) {
    const cp = ch.codePointAt(0);
    if (cp < 32 || cp === 127 || '\\/:*?"<>|'.includes(ch)) {
      cleaned += '_';
      continue;
    }
    if (isCp437String(ch)) {
      cleaned += ch;
      continue;
    }
    const folded = ch
      .normalize('NFKD')
      .replace(/\p{M}/gu, '');
    for (const fch of folded) {
      cleaned += isCp437String(fch) && !'\\/:*?"<>|'.includes(fch) ? fch : '_';
    }
  }

  cleaned = cleaned.replace(/^\.+/, '').replace(/\s+/g, ' ').trim();
  if (!cleaned || cleaned === '.' || cleaned === '..') {
    cleaned = 'game';
  }

  const maxFilenameBytes = COMMON_REL_MAX_BYTES - 'Games/'.length; // 221 bytes
  const extBytes = textEncoder.encode(ext).length;
  const maxStemBytes = Math.max(1, maxFilenameBytes - extBytes);

  let stemOut = '';
  let stemBytes = 0;
  for (const ch of cleaned) {
    const chBytes = textEncoder.encode(ch).length;
    if (stemBytes + chBytes > maxStemBytes) break;
    stemOut += ch;
    stemBytes += chBytes;
  }
  stemOut = stemOut.trim() || 'game';
  return `${stemOut}${ext}`;
}

function cleanDisplayTitle(filename) {
  const stem = stripMediaExtension(filename);
  let cleaned = stem
    .replace(/\s*[(\[][^)\]]*[)\]]/g, '')
    .replace(/_/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();

  if (!cleaned) {
    cleaned = stem.replace(/_/g, ' ').replace(/\s+/g, ' ').trim() || 'Untitled';
  }

  // SDEKIDX1 caps game title at 255 UTF-8 bytes.
  let out = '';
  let byteLen = 0;
  for (const ch of cleaned) {
    const b = textEncoder.encode(ch).length;
    if (byteLen + b > 255) break;
    out += ch;
    byteLen += b;
  }
  return out.trim() || 'Untitled';
}

function validateTap(bytes, errors) {
  if (bytes.length <= 20) {
    errors.push(`TAP file is too small (${bytes.length} bytes; minimum > 20 bytes).`);
    return;
  }
  let pos = 0;
  let blocks = 0;
  while (pos < bytes.length) {
    if (pos + 2 > bytes.length) {
      errors.push(`Truncated TAP block length header at offset ${pos}.`);
      return;
    }
    const blockLen = u16le(bytes, pos);
    pos += 2;
    if (blockLen === 0) {
      errors.push(`Invalid zero-length TAP block at offset ${pos - 2}.`);
      return;
    }
    if (pos + blockLen > bytes.length) {
      errors.push(
        `Truncated TAP block #${blocks + 1} at offset ${pos - 2}: expected ${blockLen} bytes, only ${bytes.length - pos} available.`
      );
      return;
    }
    pos += blockLen;
    blocks += 1;
  }
  if (blocks === 0) {
    errors.push('TAP file contains no blocks.');
  }
}

const TZX_UNHANDLED_DESYNC = new Map([
  [0x18, 'CSW Recording'],
  [0x19, 'Generalized Data'],
  [0x23, 'Jump to Block'],
  [0x26, 'Call Sequence'],
  [0x28, 'Select Block'],
  [0x2b, 'Set Signal Level'],
]);

function validateTzx(bytes, errors, warnings) {
  const magic = 'ZXTape!\x1a';
  if (bytes.length < 10) {
    errors.push('TZX file is shorter than the 10-byte ZXTape header.');
    return;
  }
  for (let i = 0; i < magic.length; i++) {
    if (bytes[i] !== magic.charCodeAt(i)) {
      errors.push('Invalid TZX header magic (expected "ZXTape!\\x1a").');
      return;
    }
  }

  let pos = 10;
  let blocks = 0;
  const warnedUnhandled = new Set();
  const warnedZeroLen = new Set();

  while (pos < bytes.length) {
    const id = bytes[pos++];
    blocks += 1;

    if (TZX_UNHANDLED_DESYNC.has(id) && !warnedUnhandled.has(id)) {
      warnedUnhandled.add(id);
      warnings.push(
        `TZX block 0x${id.toString(16).toUpperCase().padStart(2, '0')} (${TZX_UNHANDLED_DESYNC.get(id)}) is flagged under SD_CATALOG_CONTRACT.md §7 (tzxplayer.vhd unhandled block caveat).`
      );
    }

    let payloadLen = -1;
    switch (id) {
      case 0x10:
        if (pos + 4 > bytes.length) {
          errors.push(`Truncated TZX 0x10 block header at offset ${pos - 1}.`);
          return;
        }
        payloadLen = 4 + u16le(bytes, pos + 2);
        break;
      case 0x11:
        if (pos + 18 > bytes.length) {
          errors.push(`Truncated TZX 0x11 block header at offset ${pos - 1}.`);
          return;
        }
        payloadLen = 18 + u24le(bytes, pos + 15);
        break;
      case 0x12:
        payloadLen = 4;
        break;
      case 0x13: {
        if (pos + 1 > bytes.length) {
          errors.push(`Truncated TZX 0x13 block header at offset ${pos - 1}.`);
          return;
        }
        const n = bytes[pos];
        if (n === 0 && !warnedZeroLen.has(id)) {
          warnedZeroLen.add(id);
          warnings.push('TZX block 0x13 has N=0 pulses (SD_CATALOG_CONTRACT.md §7 zero-length block caveat).');
        }
        payloadLen = 1 + n * 2;
        break;
      }
      case 0x14:
        if (pos + 10 > bytes.length) {
          errors.push(`Truncated TZX 0x14 block header at offset ${pos - 1}.`);
          return;
        }
        payloadLen = 10 + u24le(bytes, pos + 7);
        break;
      case 0x15:
        if (pos + 8 > bytes.length) {
          errors.push(`Truncated TZX 0x15 block header at offset ${pos - 1}.`);
          return;
        }
        payloadLen = 8 + u24le(bytes, pos + 5);
        break;
      case 0x18:
      case 0x19:
      case 0x2b:
        if (pos + 4 > bytes.length) {
          errors.push(`Truncated TZX 0x${id.toString(16)} block header at offset ${pos - 1}.`);
          return;
        }
        payloadLen = 4 + u32le(bytes, pos);
        break;
      case 0x20:
      case 0x23:
      case 0x24:
        payloadLen = 2;
        break;
      case 0x21:
      case 0x30: {
        if (pos + 1 > bytes.length) {
          errors.push(`Truncated TZX 0x${id.toString(16)} block header at offset ${pos - 1}.`);
          return;
        }
        const n = bytes[pos];
        if (n === 0 && !warnedZeroLen.has(id)) {
          warnedZeroLen.add(id);
          warnings.push(
            `TZX block 0x${id.toString(16)} has N=0 length (SD_CATALOG_CONTRACT.md §7 zero-length block caveat).`
          );
        }
        payloadLen = 1 + n;
        break;
      }
      case 0x22:
      case 0x25:
      case 0x27:
        payloadLen = 0;
        break;
      case 0x26:
        if (pos + 2 > bytes.length) {
          errors.push(`Truncated TZX 0x26 block header at offset ${pos - 1}.`);
          return;
        }
        payloadLen = 2 + u16le(bytes, pos) * 2;
        break;
      case 0x28:
        if (pos + 2 > bytes.length) {
          errors.push(`Truncated TZX 0x28 block header at offset ${pos - 1}.`);
          return;
        }
        payloadLen = 2 + u16le(bytes, pos);
        break;
      case 0x2a:
        payloadLen = 4;
        break;
      case 0x31: {
        if (pos + 2 > bytes.length) {
          errors.push(`Truncated TZX 0x31 block header at offset ${pos - 1}.`);
          return;
        }
        const n = bytes[pos + 1];
        if (n === 0 && !warnedZeroLen.has(id)) {
          warnedZeroLen.add(id);
          warnings.push('TZX block 0x31 has N=0 length (SD_CATALOG_CONTRACT.md §7 zero-length block caveat).');
        }
        payloadLen = 2 + n;
        break;
      }
      case 0x32: {
        if (pos + 2 > bytes.length) {
          errors.push(`Truncated TZX 0x32 block header at offset ${pos - 1}.`);
          return;
        }
        const len = u16le(bytes, pos);
        if ((len === 0 || (pos + 2 < bytes.length && bytes[pos + 2] === 0)) && !warnedZeroLen.has(id)) {
          warnedZeroLen.add(id);
          warnings.push('TZX block 0x32 has N=0 entries (SD_CATALOG_CONTRACT.md §7 zero-length block caveat).');
        }
        payloadLen = 2 + len;
        break;
      }
      case 0x33: {
        if (pos + 1 > bytes.length) {
          errors.push(`Truncated TZX 0x33 block header at offset ${pos - 1}.`);
          return;
        }
        const n = bytes[pos];
        if (n === 0 && !warnedZeroLen.has(id)) {
          warnedZeroLen.add(id);
          warnings.push('TZX block 0x33 has N=0 entries (SD_CATALOG_CONTRACT.md §7 zero-length block caveat).');
        }
        payloadLen = 1 + n * 3;
        break;
      }
      case 0x35: {
        if (pos + 20 > bytes.length) {
          errors.push(`Truncated TZX 0x35 block header at offset ${pos - 1}.`);
          return;
        }
        const len = u32le(bytes, pos + 16);
        if (len === 0 && !warnedZeroLen.has(id)) {
          warnedZeroLen.add(id);
          warnings.push('TZX block 0x35 has N=0 length (SD_CATALOG_CONTRACT.md §7 zero-length block caveat).');
        }
        payloadLen = 20 + len;
        break;
      }
      case 0x5a:
        payloadLen = 9;
        break;
      default:
        warnings.push(
          `Encountered unrecognized TZX block ID 0x${id.toString(16).toUpperCase().padStart(2, '0')} at offset ${pos - 1}; remaining stream unverified.`
        );
        return;
    }

    if (pos + payloadLen > bytes.length) {
      errors.push(
        `Truncated TZX block 0x${id.toString(16).toUpperCase().padStart(2, '0')} at offset ${pos - 1}.`
      );
      return;
    }
    pos += payloadLen;
  }

  if (blocks === 0) {
    errors.push('TZX file contains no tape blocks after header.');
  }
}

function validateZ80(bytes, errors) {
  if (bytes.length < 30) {
    errors.push(`Z80 snapshot too small (${bytes.length} bytes; minimum 30 bytes).`);
    return '48k';
  }
  const pc = u16le(bytes, 6);
  if (pc !== 0) {
    return '48k';
  }
  if (bytes.length < 35) {
    errors.push('Truncated Z80 v2/v3 extended header.');
    return '48k';
  }
  const extLen = u16le(bytes, 30);
  if (extLen < 23 || 32 + extLen > bytes.length) {
    errors.push(`Invalid Z80 extended header length (${extLen} bytes).`);
    return '48k';
  }
  const hwMode = bytes[34];
  if (extLen === 23) {
    return hwMode === 3 || hwMode === 4 ? '128k' : '48k';
  }
  // v3+: modes 0..3 are 48K variants; 4..13 (128K, +2, +2A, +3, Pentagon, Scorpion) are 128K.
  return hwMode >= 4 && hwMode <= 13 ? '128k' : '48k';
}

function validateSna(bytes, errors) {
  if (bytes.length === 49179) {
    return '48k';
  }
  if (bytes.length === 131103 || bytes.length === 147487) {
    return '128k';
  }
  errors.push(
    `Invalid .sna file size (${bytes.length} bytes); expected 49179 B (48K) or 131103/147487 B (128K).`
  );
  return '48k';
}

/**
 * Validates a user-supplied ZX Spectrum tape or snapshot against `SD_CATALOG_CONTRACT.md`.
 * @param {string} filename
 * @param {Uint8Array | ArrayBuffer} bytesInput
 */
export function validateSpectrumMediaFile(filename, bytesInput) {
  const bytes = asUint8Array(bytesInput);
  const base = basenameOf(filename);
  const dotIdx = base.lastIndexOf('.');
  const ext = dotIdx >= 0 ? base.slice(dotIdx + 1).toLowerCase() : '';

  const errors = [];
  const warnings = [];
  const safeFilename = sanitizeCp437Filename(base || 'game');
  const relPath = `Games/${safeFilename}`;
  const suggestedTitle = cleanDisplayTitle(base);

  if (bytes.length === 0) {
    errors.push('File is empty (0 bytes).');
  }

  let inferredModel = /\b128k?\b/i.test(base) ? '128k' : '48k';

  if (UNSUPPORTED_EXTS.has(ext)) {
    if (ext === 'dsk' || ext === 'trd' || ext === 'vhd' || ext === 'szx') {
      errors.push(
        `.${ext} is not launchable in index.bin per SD_CATALOG_CONTRACT.md §4 (only .tap, .tzx, .z80, and .sna are launchable).`
      );
    } else if (ext === 'zip' || ext === '7z' || ext === 'rar') {
      errors.push(
        `Compressed .${ext} archives are not directly launchable; please provide the unwrapped .tap, .tzx, .z80, or .sna file.`
      );
    } else if (ext === 'scr') {
      errors.push(
        '.scr files are ZX Spectrum screen dumps — drop them onto the Cover Art slot instead of the game media slot.'
      );
    } else {
      errors.push(`.${ext} files are not launchable SpectrumDeck game media.`);
    }
  } else if (!LAUNCHABLE_EXTS.has(ext)) {
    errors.push(
      `Unsupported file extension ".${ext || '(none)'}". Supported launchable formats: .tap, .tzx, .z80, .sna.`
    );
  } else if (bytes.length > 0) {
    if (ext === 'tap') {
      validateTap(bytes, errors);
    } else if (ext === 'tzx') {
      validateTzx(bytes, errors, warnings);
    } else if (ext === 'z80') {
      inferredModel = validateZ80(bytes, errors);
    } else if (ext === 'sna') {
      inferredModel = validateSna(bytes, errors);
    }
  }

  const sha256 = sha256Hex(bytes);
  const crc32Hex = crc32(bytes).toString(16).padStart(8, '0');

  return {
    valid: errors.length === 0,
    errors,
    warnings,
    format: ext,
    inferredModel,
    suggestedTitle,
    safeFilename,
    relPath,
    bytes,
    sha256Hex: sha256,
    crc32Hex,
  };
}

// ---------------------------------------------------------------------------
// Tier 1 / 2 / 3 Spectrum Controls Database & Preset Builder (`CTL1` v1.2)
// ---------------------------------------------------------------------------

// Exact bindings matching `tools/catalog.py::PRESET_SCHEMES` and `controls_db.rs::PRESET_BINDS`.
// Scheme names must stay <= 11 UTF-8 bytes to fit CTL1's 12-byte NUL-terminated slot.
export const CONTROL_PRESETS = Object.freeze([
  {
    id: 0,
    name: 'Kempston',
    displayName: 'Kempston',
    bindings: [
      { kind: 'kempston', code: 3 },
      { kind: 'kempston', code: 2 },
      { kind: 'kempston', code: 1 },
      { kind: 'kempston', code: 0 },
      { kind: 'kempston', code: 4 },
      { kind: 'kempston', code: 5 },
      { kind: 'zx', code: 20 },
      { kind: 'zx', code: 36 },
      { kind: 'radial' },
      { kind: 'zx', code: 35 },
    ],
  },
  {
    id: 1,
    name: 'Sinclair 1',
    displayName: 'Sinclair 1',
    bindings: [
      { kind: 'zx', code: 21 },
      { kind: 'zx', code: 22 },
      { kind: 'zx', code: 24 },
      { kind: 'zx', code: 23 },
      { kind: 'zx', code: 20 },
      { kind: 'zx', code: 30 },
      { kind: 'zx', code: 15 },
      { kind: 'zx', code: 16 },
      { kind: 'radial' },
      { kind: 'zx', code: 35 },
    ],
  },
  {
    id: 2,
    name: 'Sinclair 2',
    displayName: 'Sinclair 2',
    bindings: [
      { kind: 'zx', code: 18 },
      { kind: 'zx', code: 17 },
      { kind: 'zx', code: 15 },
      { kind: 'zx', code: 16 },
      { kind: 'zx', code: 19 },
      { kind: 'zx', code: 30 },
      { kind: 'zx', code: 24 },
      { kind: 'zx', code: 23 },
      { kind: 'radial' },
      { kind: 'zx', code: 35 },
    ],
  },
  {
    id: 3,
    name: 'Cursor',
    displayName: 'Cursor',
    bindings: [
      { kind: 'zx', code: 23 },
      { kind: 'zx', code: 24 },
      { kind: 'zx', code: 19 },
      { kind: 'zx', code: 22 },
      { kind: 'zx', code: 20 },
      { kind: 'zx', code: 30 },
      { kind: 'zx', code: 15 },
      { kind: 'zx', code: 16 },
      { kind: 'radial' },
      { kind: 'zx', code: 35 },
    ],
  },
  {
    id: 4,
    name: 'QAOP+Space',
    displayName: 'QAOP + Space',
    bindings: [
      { kind: 'zx', code: 10 },
      { kind: 'zx', code: 5 },
      { kind: 'zx', code: 26 },
      { kind: 'zx', code: 25 },
      { kind: 'zx', code: 35 },
      { kind: 'zx', code: 30 },
      { kind: 'zx', code: 20 },
      { kind: 'zx', code: 37 },
      { kind: 'radial' },
      { kind: 'zx', code: 35 },
    ],
  },
]);

const DEFAULT_RADIAL_SLOTS = Object.freeze([
  { label: 'START', bind: { kind: 'zx', behavior: 'pulse', code: 35 } },
  { label: 'PAUSE', bind: { kind: 'zx', behavior: 'pulse', code: 34 } },
  { label: '1', bind: { kind: 'zx', behavior: 'pulse', code: 15 } },
  { label: '2', bind: { kind: 'zx', behavior: 'pulse', code: 16 } },
  { label: 'ENTER', bind: { kind: 'zx', behavior: 'pulse', code: 30 } },
]);

function cloneBindings(list) {
  return list.map((b) => ({ ...b }));
}

function cloneRadial(list) {
  return list.map((slot) => ({ label: slot.label, bind: { ...slot.bind } }));
}

/**
 * Synthesizes a valid `CTL1` v1.2 control specification from preset IDs (`0..4`).
 * @param {number} presetId
 * @param {number} [secondaryPresetId=255]
 */
export function buildControlsFromPresetId(presetId, secondaryPresetId = 255) {
  const p1 = Number.isInteger(presetId) && presetId >= 0 && presetId < CONTROL_PRESETS.length ? presetId : 0;
  const primary = CONTROL_PRESETS[p1];
  const schemes = [
    {
      name: primary.name,
      bindings: cloneBindings(primary.bindings),
    },
  ];

  if (
    Number.isInteger(secondaryPresetId) &&
    secondaryPresetId !== 255 &&
    secondaryPresetId !== p1 &&
    secondaryPresetId >= 0 &&
    secondaryPresetId < CONTROL_PRESETS.length
  ) {
    const sec = CONTROL_PRESETS[secondaryPresetId];
    schemes.push({
      name: sec.name,
      bindings: cloneBindings(sec.bindings),
    });
  }

  return {
    defaultScheme: 0,
    schemes,
    radial: cloneRadial(DEFAULT_RADIAL_SLOTS),
  };
}

let controlsDbPromise = null;

async function readAssetText(relFromJs) {
  const url = new URL(relFromJs, import.meta.url);
  if (url.protocol === 'file:' && typeof process !== 'undefined' && process.versions?.node) {
    const fs = await import('node:fs/promises');
    return fs.readFile(url, 'utf8');
  }
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch ${url.pathname}: HTTP ${res.status}`);
  }
  return res.text();
}

function parseControlsDb(curatedText, tsvText) {
  const curated = new Map();
  const parsedCurated = JSON.parse(curatedText);
  const gamesObj = parsedCurated?.games || {};

  for (const [key, entry] of Object.entries(gamesObj)) {
    if (!entry?.controls) continue;
    const record = {
      title: entry.title || key,
      zxdbId: entry.zxdbId ?? null,
      primaryPreset: entry.primaryPreset ?? 0,
      notes: entry.notes || '',
      controls: entry.controls,
    };
    const candidates = [key, entry.title, ...(entry.aliases || [])].filter(Boolean);
    for (const candidate of candidates) {
      const norm = normalizeGameKey(candidate);
      if (norm && !curated.has(norm)) {
        curated.set(norm, record);
      }
    }
  }

  const zxdb = new Map();
  for (const rawLine of tsvText.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#') || line.startsWith('norm_title\t')) continue;
    const parts = line.split('\t');
    if (parts.length < 3) continue;
    const norm = parts[0];
    const primaryPreset = Number.parseInt(parts[1], 10);
    const secondaryPreset = Number.parseInt(parts[2], 10);
    const zxdbId = parts[3] ? Number.parseInt(parts[3], 10) : null;
    if (!norm || !Number.isInteger(primaryPreset)) continue;
    if (!zxdb.has(norm)) {
      zxdb.set(norm, {
        primaryPreset,
        secondaryPreset: Number.isInteger(secondaryPreset) ? secondaryPreset : 255,
        zxdbId: Number.isInteger(zxdbId) ? zxdbId : null,
      });
    }
  }

  return { curated, zxdb };
}

/**
 * Fetches and caches `curated-overrides.json` and `zxdb-controls.v1.tsv`.
 * @returns {Promise<{ curated: Map, zxdb: Map }>}
 */
export async function loadControlsDatabase() {
  if (!controlsDbPromise) {
    controlsDbPromise = Promise.all([
      readAssetText('../data/curated-overrides.json'),
      readAssetText('../data/zxdb-controls.v1.tsv'),
    ]).then(([curatedText, tsvText]) => parseControlsDb(curatedText, tsvText));
  }
  return controlsDbPromise;
}

function summarizeSchemes(controls) {
  return (controls?.schemes || []).map((s) => s.name).filter(Boolean).join(' + ');
}

function cloneCtlSpec(controls) {
  return JSON.parse(JSON.stringify(controls));
}

/**
 * Resolves per-game `CTL1` v1.2 controls across Tier 1 (`curated-overrides.json`),
 * Tier 2 (`zxdb-controls.v1.tsv`), or Tier 3 fallback (`Kempston`).
 * @param {string} titleOrFilename
 */
export async function lookupSpectrumControls(titleOrFilename) {
  const db = await loadControlsDatabase();
  const baseStem = stripMediaExtension(titleOrFilename);
  const candidates = [];
  const primaryKey = normalizeGameKey(baseStem);
  if (primaryKey) candidates.push(primaryKey);

  const subSplit = baseStem.split(/\s*(?::|\s-\s)\s*/);
  if (subSplit.length > 1) {
    const subKey = normalizeGameKey(subSplit[0]);
    if (subKey && !candidates.includes(subKey)) candidates.push(subKey);
  }

  for (const key of candidates) {
    const hit = db.curated.get(key);
    if (hit) {
      const controls = cloneCtlSpec(hit.controls);
      return {
        matched: true,
        source: 'Curated CTL1 Profile',
        zxdbId: hit.zxdbId,
        primaryPreset: hit.primaryPreset,
        secondaryPreset: controls.schemes.length > 1 ? null : 255,
        notes: hit.notes,
        controls,
        summary: `${summarizeSchemes(controls)}${hit.zxdbId ? ` · ZXDB #${hit.zxdbId}` : ''}`,
      };
    }
  }

  for (const key of candidates) {
    const row = db.zxdb.get(key);
    if (row) {
      const controls = buildControlsFromPresetId(row.primaryPreset, row.secondaryPreset);
      return {
        matched: true,
        source: 'ZXDB Prebuilt Controls (4,813 library)',
        zxdbId: row.zxdbId,
        primaryPreset: row.primaryPreset,
        secondaryPreset: row.secondaryPreset,
        notes: '',
        controls,
        summary: `${summarizeSchemes(controls)}${row.zxdbId ? ` · ZXDB #${row.zxdbId}` : ''}`,
      };
    }
  }

  const fallback = buildControlsFromPresetId(0);
  return {
    matched: false,
    source: 'Default Preset (Kempston)',
    zxdbId: null,
    primaryPreset: 0,
    secondaryPreset: 255,
    notes: '',
    controls: fallback,
    summary: 'Kempston (Default)',
  };
}

// ---------------------------------------------------------------------------
// Omega-style Libretro Online Metadata & Cover Art Enrichment
// ---------------------------------------------------------------------------

const LIBRETRO_RAW = 'https://raw.githubusercontent.com';
const LIBRETRO_SYSTEM = 'Sinclair - ZX Spectrum';
const LIBRETRO_REPO = 'Sinclair_-_ZX_Spectrum';
const OMEGA_TIMEOUT_MS = 4500;

const datTextCache = new Map();
const datTableCache = new Map();

function libretroThumbFile(name) {
  return encodeURIComponent(name.replace(/[&*/:`<>?\\|"]/g, '_')) + '.png';
}

function libretroArtUrl(kind, name) {
  return `${LIBRETRO_RAW}/libretro-thumbnails/${LIBRETRO_REPO}/master/${kind}/${libretroThumbFile(name)}`;
}

async function fetchTextWithTimeout(url, timeoutMs = OMEGA_TIMEOUT_MS) {
  if (typeof fetch !== 'function') return '';
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  try {
    const res = await fetch(url, controller ? { signal: controller.signal } : undefined);
    return res.ok ? await res.text() : '';
  } catch {
    return '';
  } finally {
    if (timer) clearTimeout(timer);
  }
}

async function loadLibretroDat(dir) {
  if (!datTextCache.has(dir)) {
    const url = `${LIBRETRO_RAW}/libretro/libretro-database/master/metadat/${dir}/${encodeURIComponent(LIBRETRO_SYSTEM)}.dat`;
    datTextCache.set(dir, fetchTextWithTimeout(url));
  }
  return datTextCache.get(dir);
}

async function getLibretroTable(dir, field) {
  const cacheKey = `${dir}/${field}`;
  if (datTableCache.has(cacheKey)) return datTableCache.get(cacheKey);

  const byCrc = new Map();
  const byName = new Map();
  const byNorm = new Map();
  const text = await loadLibretroDat(dir);

  if (text) {
    const blocks = text.split(/\n\s*game \(/).slice(1);
    const valRe = new RegExp(`\\n\\s*${field} "?([^"\\n]*?)"?\\s*\\n`);
    for (const block of blocks) {
      const crc = /crc ([0-9A-Fa-f]{8})/.exec(block)?.[1]?.toLowerCase() || '';
      const name = (/(?:comment|name) "([^"]*)"/.exec(block) || [])[1] || '';
      const val = (valRe.exec(block) || [])[1]?.trim() || '';
      if (!val) continue;
      if (crc && !byCrc.has(crc)) byCrc.set(crc, { name, val });
      if (name && !byName.has(name)) byName.set(name, val);
      const norm = normalizeGameKey(name);
      if (norm && !byNorm.has(norm)) byNorm.set(norm, { name, val });
    }
  }

  const table = { byCrc, byName, byNorm };
  datTableCache.set(cacheKey, table);
  return table;
}

function probeImageUrl(url, timeoutMs = OMEGA_TIMEOUT_MS) {
  if (typeof Image !== 'undefined') {
    return new Promise((resolve) => {
      const img = new Image();
      let settled = false;
      const done = (ok) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        resolve(ok);
      };
      const timer = setTimeout(() => done(false), timeoutMs);
      img.onload = () => done(true);
      img.onerror = () => done(false);
      img.src = url;
    });
  }
  if (typeof fetch === 'function') {
    const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
    return fetch(url, {
      method: 'HEAD',
      ...(controller ? { signal: controller.signal } : {}),
    })
      .then((res) => res.ok)
      .catch(() => false)
      .finally(() => {
        if (timer) clearTimeout(timer);
      });
  }
  return Promise.resolve(false);
}

/**
 * Omega-style non-blocking Libretro metadata & thumbnail enrichment for `Sinclair - ZX Spectrum`.
 * Never throws if offline, rate-limited, or unindexed.
 * @param {string} titleOrStem
 * @param {string} [crc32Hex]
 */
export async function lookupOmegaMetadata(titleOrStem, crc32Hex = '') {
  const empty = {
    found: false,
    matchedName: '',
    developer: '',
    publisher: '',
    year: '',
    genre: '',
    detailsString: '',
    coverUrl: '',
  };

  try {
    const rawStem = stripMediaExtension(titleOrStem).trim();
    const cleanedTitle = cleanDisplayTitle(rawStem);
    const normKey = normalizeGameKey(rawStem);
    const normCrc = String(crc32Hex || '').trim().toLowerCase();

    const fieldSpecs = [
      ['developer', 'developer'],
      ['publisher', 'publisher'],
      ['releaseyear', 'year'],
      ['genre', 'genre'],
    ];

    const tables = await Promise.all(fieldSpecs.map(([dir, field]) => getLibretroTable(dir, dir)));
    const meta = { developer: '', publisher: '', year: '', genre: '' };
    let matchedName = '';

    for (let i = 0; i < fieldSpecs.length; i++) {
      const [, outKey] = fieldSpecs[i];
      const t = tables[i];
      if (normCrc && t.byCrc.has(normCrc)) {
        const hit = t.byCrc.get(normCrc);
        meta[outKey] = hit.val;
        if (!matchedName && hit.name) matchedName = hit.name;
      } else if (rawStem && t.byName.has(rawStem)) {
        meta[outKey] = t.byName.get(rawStem);
        if (!matchedName) matchedName = rawStem;
      } else if (cleanedTitle && t.byName.has(cleanedTitle)) {
        meta[outKey] = t.byName.get(cleanedTitle);
        if (!matchedName) matchedName = cleanedTitle;
      } else if (normKey && t.byNorm.has(normKey)) {
        const hit = t.byNorm.get(normKey);
        meta[outKey] = hit.val;
        if (!matchedName && hit.name) matchedName = hit.name;
      }
    }

    const nameCandidates = Array.from(
      new Set(
        [
          matchedName,
          rawStem,
          cleanedTitle,
          cleanedTitle ? `${cleanedTitle} (Europe)` : '',
          cleanedTitle ? `${cleanedTitle} (UK)` : '',
          cleanedTitle ? `${cleanedTitle} (World)` : '',
        ].filter(Boolean)
      )
    );

    let coverUrl = '';
    let coverMatchedName = matchedName;
    const kinds = ['Named_Boxarts', 'Named_Titles', 'Named_Snaps'];
    for (const kind of kinds) {
      for (const candidate of nameCandidates) {
        const url = libretroArtUrl(kind, candidate);
        if (await probeImageUrl(url)) {
          coverUrl = url;
          if (!coverMatchedName) coverMatchedName = candidate;
          break;
        }
      }
      if (coverUrl) break;
    }

    const detailsParts = [meta.year, meta.publisher || meta.developer, meta.genre].filter(Boolean);
    const detailsString = detailsParts.join(' · ');
    const found = Boolean(coverUrl || meta.developer || meta.publisher || meta.year || meta.genre);

    return {
      found,
      matchedName: coverMatchedName,
      developer: meta.developer,
      publisher: meta.publisher,
      year: meta.year,
      genre: meta.genre,
      detailsString,
      coverUrl,
    };
  } catch {
    return empty;
  }
}
