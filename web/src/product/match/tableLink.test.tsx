/// <reference types="bun" />
/** The link from a match to its competition's own page (plan PM, lámina I04; UX-243): it goes there and names it. */
import { expect, test } from "bun:test";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { CompetitionTableLinkTo } from "./ContextBlocks";

setLocale("es");

test("the link to the competition's page goes there and names it", async () => {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => <CompetitionTableLinkTo competitionId={271} name="NB I" />,
    }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  const html = renderToStaticMarkup(<RouterProvider router={router} />);
  expect(html).toContain("competition-table-link");
  expect(html).toContain('href="/competitions/271"');
  expect(html).toContain("Más de NB I");
});
