/// <reference types="bun" />
/**
 * A dialog fits what the screen shows (mobile UX plan, UX-096). Centred with no height limit, a tall dialog on a 320 px
 * phone or a phone held sideways (354 px) began 132 to 402 px above the screen's top: its title and close out of
 * reach. The bases of every dialog (Dialog and AlertDialog) now stop at the visible height, minus the safe areas of an
 * installed iPhone app, and scroll inside. Radix draws a dialog in a portal, which a server render leaves empty, so this
 * reads the class the base gives; the measured check is in the plan's record.
 *
 * And its veil closes in its own time (UX-485). Radix takes each out of the page when its own animation ends: while the veil
 * closed sooner, a dialog cancelled and asked for again at once came back under a new veil, with nothing left to tap.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const base = (file: string) => readFileSync(join(import.meta.dir, file), "utf8");

describe("dialog bases", () => {
  for (const file of ["dialog.tsx", "alert-dialog.tsx"]) {
    test(`${file}: never taller nor wider than the visible screen, and scrolls inside`, () => {
      const src = base(file);
      expect(src).toContain(
        "max-h-[calc(100dvh-2rem-env(safe-area-inset-top)-env(safe-area-inset-bottom))]",
      );
      expect(src).toContain(
        "w-[calc(100%-2rem-env(safe-area-inset-left)-env(safe-area-inset-right))]",
      );
      expect(src).toContain("overflow-y-auto");
      expect(src).not.toMatch(/grid w-full max-w-lg/);
    });
  }

  for (const [file, panel] of [
    ["dialog.tsx", /"fixed left-\[50%\][^"]* duration-(\d+) /],
    ["alert-dialog.tsx", /"fixed left-\[50%\][^"]* duration-(\d+) /],
    ["sheet.tsx", /"fixed z-50 gap-4[^"]* data-\[state=closed\]:duration-(\d+) /],
  ] as const) {
    test(`${file}: the veil and the panel close in the same time`, () => {
      const src = base(file);
      const veil = /"fixed inset-0 z-50 [^"]*data-\[state=closed\]:duration-(\d+) /.exec(src)?.[1];
      expect(veil).toBeDefined();
      expect(veil).toBe(panel.exec(src)?.[1]);
    });
  }
});
