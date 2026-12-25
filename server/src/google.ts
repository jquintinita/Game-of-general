import { createPublicKey, verify as verifySignature, type JsonWebKey } from 'node:crypto';

/** Turns the ID token from Google's sign-in button into that person's permanent Google id, or null if it is not genuine. */
export type VerifyCredential = (credential: string) => Promise<string | null>;

const CERTS_URL = 'https://www.googleapis.com/oauth2/v3/certs';
const CERTS_MS = 60 * 60 * 1000;
const ISSUERS = ['https://accounts.google.com', 'accounts.google.com'];

type Key = JsonWebKey & { kid?: string };
type LoadKeys = () => Promise<Key[]>;

async function fetchKeys(): Promise<Key[]> {
  const res = await fetch(CERTS_URL);
  if (!res.ok) throw new Error(`Google keys: HTTP ${res.status}`);
  return ((await res.json()) as { keys: Key[] }).keys;
}

export function googleVerifier(clientId: string, load: LoadKeys = fetchKeys, now = Date.now): VerifyCredential {
  let keys: Key[] = [];
  let loaded = 0;
  return async (credential) => {
    const [head, body, signature, extra] = credential.split('.');
    if (!head || !body || !signature || extra !== undefined) return null;
    let header: any;
    let claims: any;
    try {
      header = JSON.parse(Buffer.from(head, 'base64url').toString());
      claims = JSON.parse(Buffer.from(body, 'base64url').toString());
    } catch {
      return null;
    }
    if (header?.alg !== 'RS256' || !claims) return null;
    if (now() - loaded > CERTS_MS || !keys.some((k) => k.kid === header.kid)) {
      // Google changes its keys now and then. A made-up key id must not make us ask every time.
      if (now() - loaded > 60_000) {
        keys = await load();
        loaded = now();
      }
    }
    const jwk = keys.find((k) => k.kid === header.kid);
    if (!jwk) return null;
    const key = createPublicKey({ key: jwk, format: 'jwk' });
    if (!verifySignature('RSA-SHA256', Buffer.from(`${head}.${body}`), key, Buffer.from(signature, 'base64url'))) {
      return null;
    }
    const seconds = now() / 1000;
    const good =
      claims.aud === clientId && ISSUERS.includes(claims.iss) && claims.exp > seconds && claims.iat < seconds + 300;
    return good && typeof claims.sub === 'string' && claims.sub ? claims.sub : null;
  };
}
