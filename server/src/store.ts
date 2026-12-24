/**
 * Minimal key-value storage the game needs. Production uses Upstash Redis over its REST API
 * (no client library, so the Vercel function stays small); local dev and tests use memory.
 */
export interface Store {
  mget(keys: string[]): Promise<(string | null)[]>;
  set(key: string, value: string, ttlSeconds: number): Promise<void>;
  /** Sets only if the key is absent. Returns true if it was set. */
  setNX(key: string, value: string, ttlMs: number): Promise<boolean>;
  del(key: string): Promise<void>;
  /** All fields of a hash; empty if it does not exist. */
  hgetall(key: string): Promise<Record<string, string>>;
  hset(key: string, fields: Record<string, string>): Promise<void>;
  hdel(key: string, fields: string[]): Promise<void>;
}

export class MemoryStore implements Store {
  private data = new Map<string, { value: string; expires: number }>();
  private hashes = new Map<string, Record<string, string>>();

  private live(key: string) {
    const e = this.data.get(key);
    if (e && e.expires <= Date.now()) {
      this.data.delete(key);
      return undefined;
    }
    return e;
  }

  async mget(keys: string[]) {
    return keys.map((k) => this.live(k)?.value ?? null);
  }
  async set(key: string, value: string, ttlSeconds: number) {
    this.data.set(key, { value, expires: Date.now() + ttlSeconds * 1000 });
  }
  async setNX(key: string, value: string, ttlMs: number) {
    if (this.live(key)) return false;
    this.data.set(key, { value, expires: Date.now() + ttlMs });
    return true;
  }
  async del(key: string) {
    this.data.delete(key);
  }
  async hgetall(key: string) {
    return { ...this.hashes.get(key) };
  }
  async hset(key: string, fields: Record<string, string>) {
    this.hashes.set(key, { ...this.hashes.get(key), ...fields });
  }
  async hdel(key: string, fields: string[]) {
    const hash = this.hashes.get(key);
    for (const f of fields) delete hash?.[f];
  }
}

export class UpstashStore implements Store {
  constructor(
    private readonly url: string,
    private readonly token: string,
  ) {}

  private async command(cmd: (string | number)[]): Promise<unknown> {
    const res = await fetch(this.url, {
      method: 'POST',
      headers: { authorization: `Bearer ${this.token}`, 'content-type': 'application/json' },
      body: JSON.stringify(cmd),
    });
    const body = (await res.json()) as { result?: unknown; error?: string };
    if (!res.ok || body.error) throw new Error(`Redis error: ${body.error ?? res.status}`);
    return body.result;
  }

  async mget(keys: string[]) {
    return (await this.command(['MGET', ...keys])) as (string | null)[];
  }
  async set(key: string, value: string, ttlSeconds: number) {
    await this.command(['SET', key, value, 'EX', ttlSeconds]);
  }
  async setNX(key: string, value: string, ttlMs: number) {
    return (await this.command(['SET', key, value, 'NX', 'PX', ttlMs])) === 'OK';
  }
  async del(key: string) {
    await this.command(['DEL', key]);
  }
  async hgetall(key: string) {
    // The REST API answers with a flat list: field, value, field, value.
    const flat = ((await this.command(['HGETALL', key])) ?? []) as string[];
    const hash: Record<string, string> = {};
    for (let i = 0; i + 1 < flat.length; i += 2) hash[flat[i]] = flat[i + 1];
    return hash;
  }
  async hset(key: string, fields: Record<string, string>) {
    await this.command(['HSET', key, ...Object.entries(fields).flat()]);
  }
  async hdel(key: string, fields: string[]) {
    if (fields.length) await this.command(['HDEL', key, ...fields]);
  }
}

/** Picks Upstash when its env vars exist (Vercel Marketplace names or Upstash's own), else memory. */
export function storeFromEnv(env: NodeJS.ProcessEnv = process.env): Store {
  const url = env.KV_REST_API_URL ?? env.UPSTASH_REDIS_REST_URL;
  const token = env.KV_REST_API_TOKEN ?? env.UPSTASH_REDIS_REST_TOKEN;
  if (url && token) return new UpstashStore(url, token);
  if (env.VERCEL) throw new Error('No Redis configured: add Upstash for Redis to this Vercel project');
  return new MemoryStore();
}
