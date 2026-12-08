// Pure-JS ZX Spectrum cover processor & SDEKART1 v1.1 TILE encoder.
// Zero external dependencies; binary codecs run identically in browser and Node.

import {
  COVER_PALETTE_BYTES,
  TILE_HEADER_BYTES,
  TILE_PIXEL_AREA,
  TILE_V10_BYTES,
  TILE_V11_BYTES,
  UI_COLORS_RGB,
  crc32,
} from './catalog.js';

export const MAX_COVER_W = 80;
export const MAX_COVER_H = 104;
export const SCR_BYTES = 6912;

const ZX_NORMAL = [
  [0x00, 0x00, 0x00],
  [0x00, 0x00, 0xd7],
  [0xd7, 0x00, 0x00],
  [0xd7, 0x00, 0xd7],
  [0x00, 0xd7, 0x00],
  [0x00, 0xd7, 0xd7],
  [0xd7, 0xd7, 0x00],
  [0xd7, 0xd7, 0xd7],
];

const ZX_BRIGHT = [
  [0x00, 0x00, 0x00],
  [0x00, 0x00, 0xff],
  [0xff, 0x00, 0x00],
  [0xff, 0x00, 0xff],
  [0x00, 0xff, 0x00],
  [0x00, 0xff, 0xff],
  [0xff, 0xff, 0x00],
  [0xff, 0xff, 0xff],
];

function asBytes(input) {
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  if (ArrayBuffer.isView(input)) {
    return new Uint8Array(input.buffer, input.byteOffset, input.byteLength);
  }
  throw new TypeError('Expected Uint8Array or ArrayBuffer');
}

function u16le(data, at) {
  return data[at] | (data[at + 1] << 8);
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

/**
 * Decodes a 6,912-byte ZX Spectrum `.scr` screen dump (`256x192`) into RGBA pixels.
 * @param {Uint8Array | ArrayBuffer} scrBytes
 * @returns {{ width: number, height: number, rgba: Uint8ClampedArray }}
 */
export function decodeScrToRgba(scrBytes) {
  const bytes = asBytes(scrBytes);
  if (bytes.length !== SCR_BYTES) {
    throw new Error(`Invalid .scr size (${bytes.length} B); expected ${SCR_BYTES} bytes.`);
  }

  const rgba = new Uint8ClampedArray(256 * 192 * 4);
  for (let y = 0; y < 192; y++) {
    const rowOff = ((y & 0xc0) << 5) | ((y & 0x07) << 8) | ((y & 0x38) << 2);
    const attrRow = 6144 + (y >> 3) * 32;
    for (let xByte = 0; xByte < 32; xByte++) {
      const pixByte = bytes[rowOff + xByte];
      const attr = bytes[attrRow + xByte];
      const pal = (attr & 0x40) !== 0 ? ZX_BRIGHT : ZX_NORMAL;
      const ink = pal[attr & 0x07];
      const paper = pal[(attr >> 3) & 0x07];
      const x0 = xByte * 8;

      for (let bit = 0; bit < 8; bit++) {
        const col = (pixByte & (0x80 >> bit)) !== 0 ? ink : paper;
        const idx = (y * 256 + x0 + bit) * 4;
        rgba[idx] = col[0];
        rgba[idx + 1] = col[1];
        rgba[idx + 2] = col[2];
        rgba[idx + 3] = 255;
      }
    }
  }

  return { width: 256, height: 192, rgba };
}

/**
 * Composites RGBA over SpectrumDeck's dark background (`UI_COLORS_RGB[0]`) and resizes
 * aspect-preserved to `tw x th` using separable area-box downsampling / bilinear upsampling.
 */
function resizeRgbaToRgb(srcW, srcH, rgba, dstW, dstH) {
  const bg = UI_COLORS_RGB[0];
  const srcRgb = new Float32Array(srcW * srcH * 3);
  for (let i = 0, p = 0; i < srcW * srcH; i++, p += 4) {
    const a = rgba[p + 3];
    if (a === 255) {
      srcRgb[i * 3] = rgba[p];
      srcRgb[i * 3 + 1] = rgba[p + 1];
      srcRgb[i * 3 + 2] = rgba[p + 2];
    } else if (a === 0) {
      srcRgb[i * 3] = bg[0];
      srcRgb[i * 3 + 1] = bg[1];
      srcRgb[i * 3 + 2] = bg[2];
    } else {
      const fa = a / 255;
      const inv = 1 - fa;
      srcRgb[i * 3] = rgba[p] * fa + bg[0] * inv;
      srcRgb[i * 3 + 1] = rgba[p + 1] * fa + bg[1] * inv;
      srcRgb[i * 3 + 2] = rgba[p + 2] * fa + bg[2] * inv;
    }
  }

  if (srcW === dstW && srcH === dstH) {
    const out = new Uint8Array(dstW * dstH * 3);
    for (let i = 0; i < out.length; i++) {
      out[i] = Math.max(0, Math.min(255, Math.round(srcRgb[i])));
    }
    return out;
  }

  // Horizontal pass: srcW x srcH -> dstW x srcH
  const tmp = new Float32Array(dstW * srcH * 3);
  if (srcW >= dstW) {
    const scaleX = srcW / dstW;
    for (let dx = 0; dx < dstW; dx++) {
      const x0 = dx * scaleX;
      const x1 = (dx + 1) * scaleX;
      const sxStart = Math.floor(x0);
      const sxEnd = Math.min(srcW - 1, Math.floor(x1 - 1e-9));
      for (let y = 0; y < srcH; y++) {
        let r = 0;
        let g = 0;
        let b = 0;
        let wSum = 0;
        for (let sx = sxStart; sx <= sxEnd; sx++) {
          const w = Math.min(x1, sx + 1) - Math.max(x0, sx);
          const off = (y * srcW + sx) * 3;
          r += srcRgb[off] * w;
          g += srcRgb[off + 1] * w;
          b += srcRgb[off + 2] * w;
          wSum += w;
        }
        const outOff = (y * dstW + dx) * 3;
        const invW = wSum > 0 ? 1 / wSum : 1;
        tmp[outOff] = r * invW;
        tmp[outOff + 1] = g * invW;
        tmp[outOff + 2] = b * invW;
      }
    }
  } else {
    for (let dx = 0; dx < dstW; dx++) {
      const fx = dstW > 1 ? ((dx + 0.5) * srcW) / dstW - 0.5 : 0;
      const clamped = Math.max(0, Math.min(srcW - 1, fx));
      const x0 = Math.floor(clamped);
      const x1 = Math.min(srcW - 1, x0 + 1);
      const t = clamped - x0;
      const it = 1 - t;
      for (let y = 0; y < srcH; y++) {
        const off0 = (y * srcW + x0) * 3;
        const off1 = (y * srcW + x1) * 3;
        const outOff = (y * dstW + dx) * 3;
        tmp[outOff] = srcRgb[off0] * it + srcRgb[off1] * t;
        tmp[outOff + 1] = srcRgb[off0 + 1] * it + srcRgb[off1 + 1] * t;
        tmp[outOff + 2] = srcRgb[off0 + 2] * it + srcRgb[off1 + 2] * t;
      }
    }
  }

  // Vertical pass: dstW x srcH -> dstW x dstH
  const out = new Uint8Array(dstW * dstH * 3);
  if (srcH >= dstH) {
    const scaleY = srcH / dstH;
    for (let dy = 0; dy < dstH; dy++) {
      const y0 = dy * scaleY;
      const y1 = (dy + 1) * scaleY;
      const syStart = Math.floor(y0);
      const syEnd = Math.min(srcH - 1, Math.floor(y1 - 1e-9));
      for (let dx = 0; dx < dstW; dx++) {
        let r = 0;
        let g = 0;
        let b = 0;
        let wSum = 0;
        for (let sy = syStart; sy <= syEnd; sy++) {
          const w = Math.min(y1, sy + 1) - Math.max(y0, sy);
          const off = (sy * dstW + dx) * 3;
          r += tmp[off] * w;
          g += tmp[off + 1] * w;
          b += tmp[off + 2] * w;
          wSum += w;
        }
        const outOff = (dy * dstW + dx) * 3;
        const invW = wSum > 0 ? 1 / wSum : 1;
        out[outOff] = Math.max(0, Math.min(255, Math.round(r * invW)));
        out[outOff + 1] = Math.max(0, Math.min(255, Math.round(g * invW)));
        out[outOff + 2] = Math.max(0, Math.min(255, Math.round(b * invW)));
      }
    }
  } else {
    for (let dy = 0; dy < dstH; dy++) {
      const fy = dstH > 1 ? ((dy + 0.5) * srcH) / dstH - 0.5 : 0;
      const clamped = Math.max(0, Math.min(srcH - 1, fy));
      const y0 = Math.floor(clamped);
      const y1 = Math.min(srcH - 1, y0 + 1);
      const t = clamped - y0;
      const it = 1 - t;
      for (let dx = 0; dx < dstW; dx++) {
        const off0 = (y0 * dstW + dx) * 3;
        const off1 = (y1 * dstW + dx) * 3;
        const outOff = (dy * dstW + dx) * 3;
        out[outOff] = Math.max(0, Math.min(255, Math.round(tmp[off0] * it + tmp[off1] * t)));
        out[outOff + 1] = Math.max(
          0,
          Math.min(255, Math.round(tmp[off0 + 1] * it + tmp[off1 + 1] * t))
        );
        out[outOff + 2] = Math.max(
          0,
          Math.min(255, Math.round(tmp[off0 + 2] * it + tmp[off1 + 2] * t))
        );
      }
    }
  }

  return out;
}

function makeMedianCutBox(items) {
  let minR = 255;
  let minG = 255;
  let minB = 255;
  let maxR = 0;
  let maxG = 0;
  let maxB = 0;
  let totalCount = 0;

  for (let i = 0; i < items.length; i++) {
    const it = items[i];
    if (it.r < minR) minR = it.r;
    if (it.g < minG) minG = it.g;
    if (it.b < minB) minB = it.b;
    if (it.r > maxR) maxR = it.r;
    if (it.g > maxG) maxG = it.g;
    if (it.b > maxB) maxB = it.b;
    totalCount += it.count;
  }

  const rRange = maxR - minR;
  const gRange = maxG - minG;
  const bRange = maxB - minB;
  let axis = 0;
  let maxRange = rRange;
  if (gRange > maxRange) {
    axis = 1;
    maxRange = gRange;
  }
  if (bRange > maxRange) {
    axis = 2;
    maxRange = bRange;
  }

  const score = items.length > 1 ? maxRange * totalCount : 0;
  return { items, totalCount, axis, score };
}

/**
 * 224-color Median-Cut quantization matching `integrations/pocketsync/src/covers.rs::median_cut_224`.
 */
function medianCut224(rgb) {
  const hist = new Map();
  for (let i = 0; i < rgb.length; i += 3) {
    const key = (rgb[i] << 16) | (rgb[i + 1] << 8) | rgb[i + 2];
    hist.set(key, (hist.get(key) || 0) + 1);
  }

  if (hist.size <= 224) {
    const out = [];
    for (const key of hist.keys()) {
      out.push([(key >>> 16) & 0xff, (key >>> 8) & 0xff, key & 0xff]);
    }
    return out;
  }

  const bins = new Array(hist.size);
  let bi = 0;
  for (const [key, count] of hist.entries()) {
    bins[bi++] = {
      r: (key >>> 16) & 0xff,
      g: (key >>> 8) & 0xff,
      b: key & 0xff,
      count,
    };
  }

  const boxes = [makeMedianCutBox(bins)];
  while (boxes.length < 224) {
    let bestIdx = -1;
    let bestScore = 0;
    for (let i = 0; i < boxes.length; i++) {
      const box = boxes[i];
      if (box.items.length > 1 && box.score > bestScore) {
        bestScore = box.score;
        bestIdx = i;
      }
    }
    if (bestIdx === -1) break;

    const chosen = boxes[bestIdx];
    boxes[bestIdx] = boxes[boxes.length - 1];
    boxes.pop();

    const axis = chosen.axis;
    chosen.items.sort((a, b) => {
      if (axis === 0) return a.r - b.r || a.g - b.g || a.b - b.b;
      if (axis === 1) return a.g - b.g || a.r - b.r || a.b - b.b;
      return a.b - b.b || a.r - b.r || a.g - b.g;
    });

    const half = Math.floor(chosen.totalCount / 2);
    let acc = 0;
    let splitAt = 1;
    for (let i = 0; i < chosen.items.length; i++) {
      acc += chosen.items[i].count;
      if (acc >= half && i + 1 < chosen.items.length) {
        splitAt = Math.max(1, i + 1);
        break;
      }
    }

    const leftItems = chosen.items.slice(0, splitAt);
    const rightItems = chosen.items.slice(splitAt);
    boxes.push(makeMedianCutBox(leftItems), makeMedianCutBox(rightItems));
  }

  return boxes.map((box) => {
    let sr = 0;
    let sg = 0;
    let sb = 0;
    let n = 0;
    for (let i = 0; i < box.items.length; i++) {
      const item = box.items[i];
      sr += item.r * item.count;
      sg += item.g * item.count;
      sb += item.b * item.count;
      n += item.count;
    }
    if (n === 0) return [0, 0, 0];
    return [
      Math.floor((sr + Math.floor(n / 2)) / n),
      Math.floor((sg + Math.floor(n / 2)) / n),
      Math.floor((sb + Math.floor(n / 2)) / n),
    ];
  });
}

/**
 * Resizes RGBA pixels aspect-preserved to fit inside `80x104`, performs 224-color Median-Cut
 * quantization + Floyd-Steinberg dithering into palette indices `32..255`, and builds the
 * canonical 9,008-byte `SDEKART1` v1.1 `TILE` buffer.
 * @param {number} width
 * @param {number} height
 * @param {Uint8ClampedArray | Uint8Array} rgba
 * @returns {{ width: number, height: number, pal672: Uint8Array, pixels: Uint8Array, tileBytes: Uint8Array }}
 */
export function quantizeRgbaToTile(width, height, rgba) {
  if (!Number.isInteger(width) || !Number.isInteger(height) || width <= 0 || height <= 0) {
    throw new Error(`Invalid cover dimensions (${width}x${height}).`);
  }
  if (!rgba || rgba.length < width * height * 4) {
    throw new Error('RGBA buffer is smaller than width * height * 4.');
  }

  const scale = Math.min(MAX_COVER_W / width, MAX_COVER_H / height);
  const targetW = Math.max(1, Math.min(MAX_COVER_W, Math.floor(width * scale + 0.5)));
  const targetH = Math.max(1, Math.min(MAX_COVER_H, Math.floor(height * scale + 0.5)));

  const rgb = resizeRgbaToRgb(width, height, rgba, targetW, targetH);
  const palette = medianCut224(rgb);

  const pal672 = new Uint8Array(COVER_PALETTE_BYTES);
  const palLen = Math.min(224, palette.length);
  const palR = new Uint8Array(palLen);
  const palG = new Uint8Array(palLen);
  const palB = new Uint8Array(palLen);
  for (let i = 0; i < palLen; i++) {
    const [r, g, b] = palette[i];
    pal672[i * 3] = r;
    pal672[i * 3 + 1] = g;
    pal672[i * 3 + 2] = b;
    palR[i] = r;
    palG[i] = g;
    palB[i] = b;
  }

  const buf = new Float32Array(targetW * targetH * 3);
  for (let i = 0; i < rgb.length; i++) {
    buf[i] = rgb[i];
  }

  const pixels = new Uint8Array(targetW * targetH);
  for (let y = 0; y < targetH; y++) {
    for (let x = 0; x < targetW; x++) {
      const pixIdx = y * targetW + x;
      const off = pixIdx * 3;
      const r = Math.max(0, Math.min(255, buf[off]));
      const g = Math.max(0, Math.min(255, buf[off + 1]));
      const b = Math.max(0, Math.min(255, buf[off + 2]));

      let bestI = 0;
      let bestD = Infinity;
      for (let pi = 0; pi < palLen; pi++) {
        const dr = r - palR[pi];
        const dg = g - palG[pi];
        const db = b - palB[pi];
        const d = dr * dr + dg * dg + db * db;
        if (d < bestD) {
          bestD = d;
          bestI = pi;
          if (d === 0) break;
        }
      }

      pixels[pixIdx] = 32 + bestI;
      const er = r - palR[bestI];
      const eg = g - palG[bestI];
      const eb = b - palB[bestI];

      if (x + 1 < targetW) {
        const nOff = (pixIdx + 1) * 3;
        buf[nOff] += er * (7 / 16);
        buf[nOff + 1] += eg * (7 / 16);
        buf[nOff + 2] += eb * (7 / 16);
      }
      if (y + 1 < targetH) {
        if (x > 0) {
          const nOff = (pixIdx + targetW - 1) * 3;
          buf[nOff] += er * (3 / 16);
          buf[nOff + 1] += eg * (3 / 16);
          buf[nOff + 2] += eb * (3 / 16);
        }
        {
          const nOff = (pixIdx + targetW) * 3;
          buf[nOff] += er * (5 / 16);
          buf[nOff + 1] += eg * (5 / 16);
          buf[nOff + 2] += eb * (5 / 16);
        }
        if (x + 1 < targetW) {
          const nOff = (pixIdx + targetW + 1) * 3;
          buf[nOff] += er * (1 / 16);
          buf[nOff + 1] += eg * (1 / 16);
          buf[nOff + 2] += eb * (1 / 16);
        }
      }
    }
  }

  // Exact 9,008-byte SDEKART1 v1.1 TILE layout matching `catalog.js`, `covers.rs`, and `sd_font_art.c`.
  const tileBytes = new Uint8Array(TILE_V11_BYTES);
  tileBytes[0] = 0x54; // 'T'
  tileBytes[1] = 0x49; // 'I'
  tileBytes[2] = 0x4c; // 'L'
  tileBytes[3] = 0x45; // 'E'
  put16le(tileBytes, 4, targetW);
  put16le(tileBytes, 6, targetH);
  put16le(tileBytes, 8, targetW); // v1.1 stride == tw
  put16le(tileBytes, 10, 1); // v1.1 per-cover palette flag
  tileBytes.set(pal672, TILE_HEADER_BYTES);
  tileBytes.set(pixels, TILE_HEADER_BYTES + COVER_PALETTE_BYTES);
  put32le(tileBytes, 12, crc32(tileBytes.subarray(TILE_HEADER_BYTES)));

  return { width: targetW, height: targetH, pal672, pixels, tileBytes };
}

function looksLikeRasterImage(bytes) {
  if (bytes.length < 4) return false;
  // PNG
  if (bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47) return true;
  // JPEG
  if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return true;
  // GIF
  if (bytes[0] === 0x47 && bytes[1] === 0x49 && bytes[2] === 0x46) return true;
  // BMP
  if (bytes[0] === 0x42 && bytes[1] === 0x4d) return true;
  // RIFF/WEBP
  if (bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46) return true;
  return false;
}

function createCanvas2d(width, height) {
  if (typeof document !== 'undefined' && typeof document.createElement === 'function') {
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) throw new Error('Could not initialize 2D canvas context.');
    return { canvas, ctx };
  }
  if (typeof OffscreenCanvas !== 'undefined') {
    const canvas = new OffscreenCanvas(width, height);
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) throw new Error('Could not initialize OffscreenCanvas 2D context.');
    return { canvas, ctx };
  }
  throw new Error('Browser Canvas API is unavailable in this environment.');
}

async function decodeBlobToImageData(blob) {
  if (typeof createImageBitmap === 'function') {
    const bitmap = await createImageBitmap(blob);
    try {
      const { ctx } = createCanvas2d(bitmap.width, bitmap.height);
      ctx.drawImage(bitmap, 0, 0);
      return ctx.getImageData(0, 0, bitmap.width, bitmap.height);
    } finally {
      if (typeof bitmap.close === 'function') bitmap.close();
    }
  }
  if (typeof Image !== 'undefined' && typeof URL !== 'undefined') {
    const objUrl = URL.createObjectURL(blob);
    try {
      const img = await new Promise((resolve, reject) => {
        const el = new Image();
        el.onload = () => resolve(el);
        el.onerror = () => reject(new Error('Failed to decode cover image.'));
        el.src = objUrl;
      });
      const w = img.naturalWidth || img.width;
      const h = img.naturalHeight || img.height;
      const { ctx } = createCanvas2d(w, h);
      ctx.drawImage(img, 0, 0);
      return ctx.getImageData(0, 0, w, h);
    } finally {
      URL.revokeObjectURL(objUrl);
    }
  }
  throw new Error('Image decoding requires a browser environment.');
}

async function loadImageUrlToImageData(url) {
  if (typeof Image !== 'undefined') {
    try {
      const img = await new Promise((resolve, reject) => {
        const el = new Image();
        el.crossOrigin = 'anonymous';
        const timer = setTimeout(() => reject(new Error('Cover image fetch timed out.')), 10000);
        el.onload = () => {
          clearTimeout(timer);
          resolve(el);
        };
        el.onerror = () => {
          clearTimeout(timer);
          reject(new Error(`Could not load cover image: ${url}`));
        };
        el.src = url;
      });
      const w = img.naturalWidth || img.width;
      const h = img.naturalHeight || img.height;
      const { ctx } = createCanvas2d(w, h);
      ctx.drawImage(img, 0, 0);
      return ctx.getImageData(0, 0, w, h);
    } catch (err) {
      if (typeof fetch !== 'function') throw err;
    }
  }

  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} loading cover image.`);
  }
  const blob = await res.blob();
  return decodeBlobToImageData(blob);
}

/**
 * Loads a cover from `File`, `Blob`, `Uint8Array`, `ArrayBuffer`, or image URL (`.scr` or raster)
 * and converts it into a hardware-ready `9,008`-byte `SDEKART1` v1.1 `TILE`.
 * @param {File | Blob | Uint8Array | ArrayBuffer | string} input
 * @returns {Promise<{ width: number, height: number, pal672: Uint8Array, pixels: Uint8Array, tileBytes: Uint8Array }>}
 */
export async function processCoverToTile(input) {
  if (typeof input === 'string') {
    const cleanUrl = input.split('?')[0].split('#')[0].toLowerCase();
    if (cleanUrl.endsWith('.scr')) {
      const res = await fetch(input);
      if (!res.ok) throw new Error(`HTTP ${res.status} loading .scr cover.`);
      const bytes = new Uint8Array(await res.arrayBuffer());
      const scr = decodeScrToRgba(bytes);
      return quantizeRgbaToTile(scr.width, scr.height, scr.rgba);
    }
    const imgData = await loadImageUrlToImageData(input);
    return quantizeRgbaToTile(imgData.width, imgData.height, imgData.data);
  }

  if (input instanceof Uint8Array || input instanceof ArrayBuffer || ArrayBuffer.isView(input)) {
    const bytes = asBytes(input);
    if (bytes.length === SCR_BYTES && !looksLikeRasterImage(bytes)) {
      const scr = decodeScrToRgba(bytes);
      return quantizeRgbaToTile(scr.width, scr.height, scr.rgba);
    }
    const imgData = await decodeBlobToImageData(new Blob([bytes]));
    return quantizeRgbaToTile(imgData.width, imgData.height, imgData.data);
  }

  if (typeof Blob !== 'undefined' && input instanceof Blob) {
    const name = typeof input.name === 'string' ? input.name.toLowerCase() : '';
    if (name.endsWith('.scr') || input.size === SCR_BYTES) {
      const bytes = new Uint8Array(await input.arrayBuffer());
      if (name.endsWith('.scr') || !looksLikeRasterImage(bytes)) {
        const scr = decodeScrToRgba(bytes);
        return quantizeRgbaToTile(scr.width, scr.height, scr.rgba);
      }
    }
    const imgData = await decodeBlobToImageData(input);
    return quantizeRgbaToTile(imgData.width, imgData.height, imgData.data);
  }

  throw new TypeError('Unsupported cover input; expected File, Blob, Uint8Array, or URL.');
}

/**
 * Renders a decoded `SDEKART1` `TILE` onto an `80x104` offscreen canvas matching Pocket placement
 * and returns a PNG data URL for instant UI preview.
 * @param {Uint8Array | ArrayBuffer} tileBytes
 * @returns {string}
 */
export function renderTilePreviewDataUrl(tileBytes) {
  const bytes = asBytes(tileBytes);
  const isV11 = bytes.length === TILE_V11_BYTES;
  const isV10 = bytes.length === TILE_V10_BYTES;
  if (!isV11 && !isV10) {
    throw new Error(`Invalid TILE byte length (${bytes.length}).`);
  }
  if (bytes[0] !== 0x54 || bytes[1] !== 0x49 || bytes[2] !== 0x4c || bytes[3] !== 0x45) {
    throw new Error('Invalid TILE header magic.');
  }

  const w = u16le(bytes, 4);
  const h = u16le(bytes, 6);
  const flags = u16le(bytes, 10);
  if (w < 1 || w > MAX_COVER_W || h < 1 || h > MAX_COVER_H) {
    throw new Error(`Invalid TILE dimensions (${w}x${h}).`);
  }

  const palOffset = TILE_HEADER_BYTES;
  const pixOffset = isV11 ? TILE_HEADER_BYTES + COVER_PALETTE_BYTES : TILE_HEADER_BYTES;
  if (isV11 && flags !== 1) {
    throw new Error(`Unsupported v1.1 TILE flags (${flags}).`);
  }

  const { canvas, ctx } = createCanvas2d(MAX_COVER_W, MAX_COVER_H);
  const imgData = ctx.createImageData(MAX_COVER_W, MAX_COVER_H);
  const out = imgData.data;
  const cardBg = UI_COLORS_RGB[8];

  for (let i = 0; i < out.length; i += 4) {
    out[i] = cardBg[0];
    out[i + 1] = cardBg[1];
    out[i + 2] = cardBg[2];
    out[i + 3] = 255;
  }

  const ox = Math.floor((MAX_COVER_W - w) / 2);
  const oy = Math.floor((MAX_COVER_H - h) / 2);

  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const idx = bytes[pixOffset + y * w + x];
      let r = cardBg[0];
      let g = cardBg[1];
      let b = cardBg[2];

      if (idx >= 32 && isV11) {
        const pOff = palOffset + (idx - 32) * 3;
        r = bytes[pOff];
        g = bytes[pOff + 1];
        b = bytes[pOff + 2];
      } else if (idx < UI_COLORS_RGB.length) {
        [r, g, b] = UI_COLORS_RGB[idx];
      }

      const dst = ((oy + y) * MAX_COVER_W + (ox + x)) * 4;
      out[dst] = r;
      out[dst + 1] = g;
      out[dst + 2] = b;
      out[dst + 3] = 255;
    }
  }

  ctx.putImageData(imgData, 0, 0);
  if (typeof canvas.toDataURL !== 'function') {
    throw new Error('canvas.toDataURL is unavailable in this environment.');
  }
  return canvas.toDataURL('image/png');
}
