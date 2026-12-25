/// <reference types="bun" />
/**
 * A page that cannot be drawn is told in its own place (UX-472): the header and the menu stay around it. Only what breaks the
 * frame itself takes the whole window.
 */
import { afterEach, describe, expect, mock, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { Route as Root } from "@/routes/__root";
import { PageError, RootError } from "./PageError";

afterEach(() => setLocale("es"));

/** The app's frame with one page whose loader fails, as the reader would find it. */
async function broken(): Promise<string> {
  const quiet = mock(() => undefined);
  const said = console.error;
  console.error = quiet; // the error is written in the console on purpose
  try {
    const root = createRootRoute({
      component: () => (
        <>
          <nav>Partidos</nav>
          <Outlet />
        </>
      ),
      errorComponent: RootError,
    });
    const page = createRoute({
      getParentRoute: () => root,
      path: "/",
      loader: () => {
        throw new Error("broken");
      },
      component: () => <p>the page</p>,
    });
    const router = createRouter({
      routeTree: root.addChildren([page]),
      history: createMemoryHistory({ initialEntries: ["/"] }),
      defaultErrorComponent: PageError,
    });
    await router.load();
    return renderToStaticMarkup(<RouterProvider router={router} />);
  } finally {
    console.error = said;
  }
}

describe("a page that fails", () => {
  test("keeps the menu, says it and offers the two ways out", async () => {
    setLocale("es");
    const html = await broken();
    expect(html).toContain("<nav>Partidos</nav>");
    expect(html).toContain('data-where="page"');
    expect(html).toContain('role="alert"');
    expect(html).toContain("Esta página no se ha podido mostrar");
    expect(html).toContain("Reintentar");
    expect(html).toContain('href="/home"');
    expect(html).not.toContain("the page");
  });

  test("speaks English too", async () => {
    setLocale("en");
    expect(await broken()).toContain("This page could not be shown");
  });

  test("the app gives it to every page, and the whole window only to the frame", async () => {
    // the router is made inside a request (its scripts carry the request's number), so what it is given is read from the file
    expect(await Bun.file(new URL("../../router.tsx", import.meta.url)).text()).toContain(
      "defaultErrorComponent: PageError",
    );
    expect(Root.options.errorComponent).toBe(RootError);
  });
});
