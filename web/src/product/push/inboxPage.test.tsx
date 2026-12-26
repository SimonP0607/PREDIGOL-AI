/// <reference types="bun" />
/** A notice in «Avisos» (UX-517): the mark of how what it tells ended, its words, the dot while it is new, and the page it opens. */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { InboxItem } from "@/lib/api/v1/types_inbox";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { Notice } from "./InboxPage";

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => setTimeZone("UTC"));

async function draw(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <ul>{node}</ul> }),
    history: createMemoryHistory({ initialEntries: ["/inbox"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const item = (patch: Partial<InboxItem> = {}): InboxItem => ({
  id: 1,
  category: "result",
  title: "Ganado · Más de 2,5 goles",
  body: "Nacional 3–1 Junior.",
  outcome: "WIN",
  url: "/my-picks#parlay-12",
  at: new Date(Date.now() - 2 * 3_600_000).toISOString(),
  read: false,
  ...patch,
});
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/[\s\u00a0]+/g, " ")
    .trim();

describe("a notice in the list", () => {
  test("a result wears its mark and opens its own parlay; new, a dot that says so", async () => {
    const html = await draw(<Notice item={item()} isNew />);
    expect(html).toContain('data-outcome="WIN"');
    expect(html).toContain('href="/my-picks#parlay-12"');
    expect(html).toContain("bg-positive");
    // when it came, by the hour of the day this test runs at: «hace 2 h», or its hour
    expect(words(html)).toMatch(/^Ganado · Más de 2,5 goles .+ nuevo Nacional 3–1 Junior\.$/);
    // what kind of notice it is, said by its drawing and its title: never a line more
    expect(words(html)).not.toContain("Resultado");
  });

  test("a loss is not drawn as a win, and a read one has no dot", async () => {
    const html = await draw(
      <Notice
        item={item({ title: "Perdido · Tu parlay «Domingo»", outcome: "LOSS" })}
        isNew={false}
      />,
    );
    expect(html).toContain('data-new="false"');
    expect(html).not.toContain("bg-positive");
    expect(html).toContain("text-negative");
    expect(words(html)).not.toContain("nuevo");
  });

  test("the other kinds, and a result from an API of before, wear the icon of their kind", async () => {
    const { outcome: _, ...old } = item();
    for (const n of [old, item({ category: "digest", outcome: null })]) {
      const html = await draw(<Notice item={n} isNew={false} />);
      expect(html).not.toContain("data-outcome");
      expect(html).toContain("bg-elevated");
    }
  });
});
