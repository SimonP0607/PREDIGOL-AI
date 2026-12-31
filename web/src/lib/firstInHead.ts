/**
 * A page with a script written first of all in its head (UX-609). The framework puts the style sheet before anything else, and a script that
 * comes after a style sheet waits for it: half a second on an ordinary phone, the whole of what asking ahead was for. The page is
 * passed on as it comes, piece by piece; only the piece with the head is touched.
 */
const HEAD = new TextEncoder().encode("<head>");
/** The head opens with the page: what is this long without one has none. */
const SOON = 2048;

function endOfHeadTag(bytes: Uint8Array): number {
  for (let at = 0; at + HEAD.length <= bytes.length; at++)
    if (HEAD.every((byte, i) => bytes[at + i] === byte)) return at + HEAD.length;
  return -1;
}

export function firstInHead(page: Response, script: string, nonce: string): Response {
  if (!page.body) return page;
  let held = new Uint8Array(0);
  let written = false;
  const body = page.body.pipeThrough(
    new TransformStream<Uint8Array, Uint8Array>({
      transform(piece, out) {
        if (written) return out.enqueue(piece);
        const both = new Uint8Array(held.length + piece.length);
        both.set(held);
        both.set(piece, held.length);
        held = both;
        const at = endOfHeadTag(held);
        if (at < 0 && held.length < SOON) return;
        written = true;
        if (at < 0) return out.enqueue(held);
        out.enqueue(held.slice(0, at));
        out.enqueue(new TextEncoder().encode(`<script nonce="${nonce}">${script}</script>`));
        if (at < held.length) out.enqueue(held.slice(at));
      },
      flush(out) {
        if (!written && held.length) out.enqueue(held);
      },
    }),
  );
  const headers = new Headers(page.headers);
  headers.delete("content-length");
  return new Response(body, { status: page.status, statusText: page.statusText, headers });
}
