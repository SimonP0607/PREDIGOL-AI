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

/** A picture that did not come is not asked for again for a while: half the players have none, and a list is drawn many times. */
const FORGET_AFTER = 10 * 60_000;
const missing = new Map<string, number>();

export function usePicture(url: string | null | undefined): {
  src: string | null;
  onError: () => void;
} {
  const path = mediaPath(url);
  const [, redraw] = useState(0);
  const since = path === null ? undefined : missing.get(path);
  const gone = since !== undefined && Date.now() - since < FORGET_AFTER;
  return {
    src: gone ? null : path,
    onError: () => {
      if (path) missing.set(path, Date.now());
      redraw((n) => n + 1);
    },
  };
}
