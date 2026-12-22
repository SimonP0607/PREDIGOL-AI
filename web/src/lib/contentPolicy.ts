/**
 * What a page may run and load (SEG-022): the Content-Security-Policy of every page the server writes. A script written inside the page
 * runs only if it carries the number made for that one answer, so one that somebody managed to slip into the page does not. The framework
 * puts it on its own (`ssr.nonce` in src/router.tsx); the page's one script of ours is in src/routes/__root.tsx.
 *
 * Everything that is not a page (the API, the files, the offline page) gets the policy of the proxy, the same but for this number:
 * backend/deploy/vps/Caddyfile. backend/tests/unit/test_vps_caddyfile.py fails when the two drift apart.
 */
const POLICY = [
  "default-src 'self'",
  "script-src 'self' {scripts}",
  "style-src 'self' 'unsafe-inline'",
  "font-src 'self' data:",
  "img-src 'self' data: blob: https://media.api-sports.io",
  "connect-src 'self'",
  "manifest-src 'self'",
  "worker-src 'self'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

/** 128 random bits: never the same twice, and never guessed. */
export function newNonce(): string {
  return btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(16))));
}

export function pagePolicy(nonce: string): string {
  return POLICY.replace("{scripts}", `'nonce-${nonce}'`);
}
