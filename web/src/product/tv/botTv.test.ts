/** The bot's copy of who shows each competition (UX-605) says what «Dónde verlo» says. */
import { expect, test } from "bun:test";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { RIGHTS } from "./rights";

const COPY = join(import.meta.dir, "../../../../backend/src/fbi/api/bot/tv.json");

test("the server's copy is this list, line by line", () => {
  if (!existsSync(join(COPY, ".."))) return; // the web without its backend beside it
  const now = `${JSON.stringify({ rights: RIGHTS }, null, 1)}\n`;
  if (process.env["WRITE_TV"]) writeFileSync(COPY, now);
  expect(
    readFileSync(COPY, "utf8"),
    "who shows a league changed: WRITE_TV=1 bun test src/product/tv/botTv.test.ts",
  ).toBe(now);
});
