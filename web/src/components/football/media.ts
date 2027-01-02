/**
 * The crests, the badges, the photos and the flags are PrediGol's own copies (UX-429; SEG-039): the server keeps them and the front door
 * serves them from its disk, so no reader's browser asks the provider for a picture.
 *
 * The API gives the address the provider published. Here it becomes the same path under /media, in five forms and no other: the crest of a
 * team, the badge of a competition, the photo of a player or of a coach, and a flag. Anything else is no picture of ours, and what stands
 * in for one is drawn instead. A picture the server does not hold - or one of the provider's own «no photo yet» - answers 404: the same.
 * The five are the front door's (backend/deploy/vps/Caddyfile, `handle /media/*`), number for number.
 */
import { useState } from "react";

const PICTURE =
  /^(?:https:\/\/media\.api-sports\.io|\/media)\/(football\/(?:teams|leagues|players|coachs)\/[1-9]\d{0,8}\.png|flags\/[a-z]{2}(?:-[a-z]{2,3})?\.svg)$/;

/** Where PrediGol keeps the picture the API names, or null when it is none of the five. */
export function mediaPath(url: string | null | undefined): string | null {
  const path = url ? PICTURE.exec(url)?.[1] : undefined;
  return path ? `/media/${path}` : null;
}

/**
 * A flag is drawn 9 to 13 points high, and the server's is the country's whole drawing, with every feather of its coat of arms: Serbia's
 * travelled as 185 KB and Bolivia's as 56, on pages with forty flags. These are the same ones at 64 × 48, 0.7 KB each, and come with the
 * page (`public/flags-1`, UX-610). A country that is not among them takes the server's.
 */
export function lightFlag(path: string): string {
  return path.replace(/^\/media\/flags\/(.+)\.svg$/, "/flags-1/$1.png");
}

/** Up to how many points a crest is the one of a list; a card or a header draws the whole one. */
const LISTED = 24;

/**
 * A crest comes at 150 × 150 and weighs 16 KB, and a list draws it at 12 to 24 points: a page with sixty of them brought almost one
 * megabyte to say who plays. Beside each crest of a club or of a competition the server keeps another at 64 pixels, a tenth of the
 * weight (backend `fbi/images/small.py`, UX-611).
 */
export function listed(size: number): ((path: string) => string) | undefined {
  return size <= LISTED
    ? (path) => path.replace(/^(\/media\/football\/(?:teams|leagues)\/\d+)\.png$/, "$1.s.png")
    : undefined;
}

/** A picture that did not come is not asked for again for a while: half the players have none, and a list is drawn many times. */
const FORGET_AFTER = 10 * 60_000;
const missing = new Map<string, number>();

function gone(path: string): boolean {
  const since = missing.get(path);
  return since !== undefined && Date.now() - since < FORGET_AFTER;
}

/** Which picture to draw: `lighter` names the copy to ask for first, and without it, or when it does not come, the one the API names. */
export function usePicture(
  url: string | null | undefined,
  lighter?: (path: string) => string,
): {
  src: string | null;
  onError: () => void;
} {
  const path = mediaPath(url);
  const [, redraw] = useState(0);
  const from = path === null ? [] : lighter ? [lighter(path), path] : [path];
  const src = from.find((p) => !gone(p)) ?? null;
  return {
    src,
    onError: () => {
      if (src) missing.set(src, Date.now());
      redraw((n) => n + 1);
    },
  };
}
