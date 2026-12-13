/** Tier-1 process-local bounded RAM LRU cache for TTS MP3 clips (256 clips / 16 MB max). */

export type TtsCacheItem = {
  bytes: Uint8Array;
  mimeType: string;
  model: string;
  expiresAt: number | null;
};

export const DEFAULT_MAX_TTS_LRU_ENTRIES = 256;
export const DEFAULT_MAX_TTS_LRU_BYTES = 16 * 1024 * 1024; // 16 MB
export const EPHEMERAL_TURN_TTL_MS = 15 * 60 * 1000; // 15 minutes

export class TtsLruCache {
  private readonly maxEntries: number;
  private readonly maxBytes: number;
  private readonly map = new Map<string, TtsCacheItem>();
  private totalBytes = 0;

  constructor(maxEntries = DEFAULT_MAX_TTS_LRU_ENTRIES, maxBytes = DEFAULT_MAX_TTS_LRU_BYTES) {
    this.maxEntries = Math.max(1, maxEntries);
    this.maxBytes = Math.max(1024, maxBytes);
  }

  get(key: string, now = Date.now()): TtsCacheItem | null {
    const entry = this.map.get(key);
    if (!entry) return null;
    if (entry.expiresAt !== null && entry.expiresAt <= now) {
      this.delete(key);
      return null;
    }
    // Refresh recency
    this.map.delete(key);
    this.map.set(key, entry);
    return entry;
  }

  set(key: string, item: Omit<TtsCacheItem, "expiresAt"> & { ttlMs?: number | null }, now = Date.now()): void {
    if (item.bytes.byteLength === 0 || item.bytes.byteLength > this.maxBytes) return;
    if (this.map.has(key)) this.delete(key);

    const stored: TtsCacheItem = {
      bytes: item.bytes,
      mimeType: item.mimeType || "audio/mpeg",
      model: item.model,
      expiresAt: item.ttlMs ? now + item.ttlMs : null,
    };

    while (
      this.map.size >= this.maxEntries ||
      this.totalBytes + stored.bytes.byteLength > this.maxBytes
    ) {
      const oldestKey = this.map.keys().next().value;
      if (oldestKey === undefined) break;
      this.delete(oldestKey);
    }

    this.map.set(key, stored);
    this.totalBytes += stored.bytes.byteLength;
  }

  delete(key: string): void {
    const existing = this.map.get(key);
    if (!existing) return;
    this.map.delete(key);
    this.totalBytes = Math.max(0, this.totalBytes - existing.bytes.byteLength);
  }

  get size(): number {
    return this.map.size;
  }

  get byteSize(): number {
    return this.totalBytes;
  }
}

const globalForLru = globalThis as typeof globalThis & { __kinderTtsLru?: TtsLruCache };
export const sharedTtsLruCache: TtsLruCache =
  globalForLru.__kinderTtsLru ?? (globalForLru.__kinderTtsLru = new TtsLruCache());
