/// <reference types="bun" />
/**
 * Who sees what (UX-396), without a page: the frame a page is drawn in, for every kind of reader, and the walk from one frame to
 * another. The router changes the address first and the page after; while the page asked for is on its way the one before it is still
 * on screen, and it is THAT page the frame belongs to. Framing with the address drew a page of the product without its frame on the
 * way to the welcome or to the sign-in («useSlip outside SlipProvider», and for a moment the page's own error screen), the page of
 * Picks for an account without a membership or with «Solo fútbol» on its way to another page, and the console's pages in the
 * product's frame. The browser half is e2e/onboarding.spec.ts.
 */
import { describe, expect, test } from "bun:test";
import { frameOf, inConsole, pageOnScreen, welcomeOwed, type Reader, type Travel } from "./gate";

const reader: Reader = {
  status: "signed-in",
  consentsDue: false,
  welcomeDue: false,
  limited: false,
  noPrices: false,
  console: false,
};
const nobody: Reader = { ...reader, status: "anonymous" };

/** The reader is at this address and its page is on screen. */
const at = (path: string): Travel => ({
  status: "idle",
  location: { pathname: path },
  matches: [{ pathname: "/" }, { pathname: path }],
});
/** The reader has asked for `to`; the router still holds the page of `from`. */
const leaving = (from: string, to: string): Travel => ({
  ...at(from),
  status: "pending",
  location: { pathname: to },
});
/** The page of `to` is in; the move is not over yet. */
const arriving = (to: string): Travel => ({ ...at(to), status: "pending" });

/** The frames a reader goes through from one address to another: before, on the way, once the page is in and after. */
const walk = (who: Reader, from: string, to: string): string[] =>
  [at(from), leaving(from, to), arriving(to), at(to)].map((s) => frameOf(who, pageOnScreen(s)));

describe("the page on screen", () => {
  test("is the address once the reader is there", () => {
    expect(pageOnScreen(at("/picks"))).toBe("/picks");
  });

  test("is still the page before while the one asked for is on its way", () => {
    expect(pageOnScreen(leaving("/picks", "/welcome"))).toBe("/picks");
    expect(pageOnScreen(arriving("/welcome"))).toBe("/welcome");
  });

  test("is the address when the router holds no page yet", () => {
    expect(pageOnScreen({ status: "pending", location: { pathname: "/home" }, matches: [] })).toBe(
      "/home",
    );
  });

  test("is written as an address is: without the slash an index page ends with", () => {
    expect(pageOnScreen(leaving("/picks/", "/welcome"))).toBe("/picks");
    expect(pageOnScreen(leaving("/", "/home"))).toBe("/");
  });

  test("is the address itself when no page answers to it: only the frame's own page is held", () => {
    const lost: Travel = {
      status: "idle",
      location: { pathname: "/legal/a/b" },
      matches: [{ pathname: "/" }],
    };
    expect(pageOnScreen(lost)).toBe("/legal/a/b");
    expect(frameOf(nobody, pageOnScreen(lost))).toBe("public");
  });
});

describe("the frame of a page", () => {
  test("nothing is drawn before the session has answered, and a failure says so", () => {
    expect(frameOf({ ...reader, status: "loading" }, "/picks")).toBe("splash");
    expect(frameOf({ ...reader, status: "loading" }, "/login")).toBe("splash");
    expect(frameOf({ ...reader, status: "error" }, "/picks")).toBe("problem");
  });

  test("the account's pages carry their own frame, whoever reads them", () => {
    for (const path of [
      "/activate",
      "/forgot-password",
      "/reset-password",
      "/unlock",
      "/unsubscribe",
      "/register",
      "/confirm-new-email",
      "/keep-my-email",
    ]) {
      for (const who of [
        nobody,
        reader,
        { ...reader, status: "staged" as const },
        { ...reader, consentsDue: true },
      ]) {
        expect(frameOf(who, path)).toBe("bare");
      }
    }
  });

  test("a step owed at sign-in takes the place of every other page", () => {
    const staged: Reader = { ...reader, status: "staged" };
    expect(frameOf(staged, "/picks")).toBe("step");
    expect(frameOf(staged, "/login")).toBe("step");
    expect(frameOf(staged, "/legal/terms")).toBe("step");
  });

  test("nobody signed in: the legal texts in the public frame, the sign-in alone, and nothing else", () => {
    expect(frameOf(nobody, "/legal/terms")).toBe("public");
    expect(frameOf(nobody, "/login")).toBe("bare");
    for (const path of [
      "/",
      "/home",
      "/picks",
      "/parlays",
      "/my-picks",
      "/profile",
      "/admin",
      "/welcome",
    ]) {
      expect(frameOf(nobody, path)).toBe("splash");
    }
  });

  test("a reader: the product's frame, and never the sign-in", () => {
    for (const path of [
      "/home",
      "/matches",
      "/picks",
      "/parlays",
      "/my-picks",
      "/profile",
      "/legal/terms",
      "/help",
    ]) {
      expect(frameOf(reader, path)).toBe("product");
    }
    expect(frameOf(reader, "/login")).toBe("splash");
  });

  test("consents owed: the boxes on every page but the texts themselves and the profile", () => {
    const owes: Reader = { ...reader, consentsDue: true, welcomeDue: true };
    for (const path of ["/home", "/picks", "/welcome", "/admin", "/my-picks"]) {
      expect(frameOf(owes, path)).toBe("consents");
    }
    expect(frameOf(owes, "/legal/privacy")).toBe("product");
    expect(frameOf(owes, "/profile")).toBe("product");
    expect(frameOf(owes, "/profile/data")).toBe("product");
  });

  test("the welcome: its own page, and nothing of the product until it is seen", () => {
    const fresh: Reader = { ...reader, welcomeDue: true };
    expect(frameOf(fresh, "/welcome")).toBe("welcome");
    for (const path of ["/home", "/picks", "/parlays", "/my-picks", "/matches/7878"]) {
      expect(welcomeOwed(fresh, path)).toBe(true);
      expect(frameOf(fresh, path)).toBe("splash");
    }
    // what a reader opens without it: the texts, their profile, the account's pages and the console
    for (const path of [
      "/welcome",
      "/legal/terms",
      "/profile",
      "/profile/security",
      "/register",
      "/admin",
    ]) {
      expect(welcomeOwed(fresh, path)).toBe(false);
    }
    expect(frameOf(fresh, "/profile")).toBe("product");
    // once seen, its address draws the page that sends the reader on
    expect(frameOf(reader, "/welcome")).toBe("welcome");
  });

  test("the welcome is not owed before the consents, nor to nobody", () => {
    expect(welcomeOwed({ ...reader, welcomeDue: true, consentsDue: true }, "/picks")).toBe(false);
    expect(welcomeOwed({ ...nobody, welcomeDue: true }, "/picks")).toBe(false);
    expect(welcomeOwed(reader, "/picks")).toBe(false);
  });

  test("no membership: what a limited account still opens, and the notice everywhere else", () => {
    const ended: Reader = { ...reader, limited: true };
    for (const path of ["/home", "/picks", "/parlays", "/matches", "/odds"]) {
      expect(frameOf(ended, path)).toBe("limited");
    }
    for (const path of [
      "/profile",
      "/profile/membership",
      "/my-picks",
      "/help",
      "/help/glossary",
      "/legal/terms",
    ]) {
      expect(frameOf(ended, path)).toBe("product");
    }
  });

  test("the link of a «polla»: anyone reads what it is, without an account or without its membership (UX-563)", () => {
    const link = "/polla/i/abcdefghjkmn";
    expect(frameOf(nobody, link)).toBe("public");
    expect(frameOf(reader, link)).toBe("product");
    expect(frameOf({ ...reader, limited: true }, link)).toBe("product");
    // the module itself is the product: for whoever has an active membership
    for (const path of ["/polla", "/polla/12", "/polla/12/7878", "/polla/crear"]) {
      expect(frameOf(nobody, path)).toBe("splash");
      expect(frameOf({ ...reader, limited: true }, path)).toBe("limited");
    }
    // and a step owed or the consents still go first
    expect(frameOf({ ...reader, status: "staged" }, link)).toBe("step");
    expect(frameOf({ ...reader, consentsDue: true }, link)).toBe("consents");
  });

  test("«Solo fútbol»: an address that is a price, a pick or a parlay says so instead of drawing it", () => {
    const football: Reader = { ...reader, noPrices: true };
    for (const path of [
      "/picks",
      "/picks/12",
      "/my-picks",
      "/parlays",
      "/parlays/history",
      "/odds",
      "/transparency",
    ]) {
      expect(frameOf(football, path)).toBe("noPrices");
    }
    for (const path of ["/home", "/matches", "/matches/7878", "/teams", "/profile"]) {
      expect(frameOf(football, path)).toBe("product");
    }
  });

  test("the console: its frame for who may open it, a refusal in the product's for who may not", () => {
    const owner: Reader = { ...reader, console: true };
    expect(inConsole("/admin")).toBe(true);
    expect(inConsole("/admin/overview")).toBe(true);
    expect(inConsole("/administrator")).toBe(false);
    expect(frameOf(owner, "/admin")).toBe("console");
    expect(frameOf(owner, "/admin/overview")).toBe("console");
    expect(frameOf(owner, "/picks")).toBe("product");
    expect(frameOf(reader, "/admin/overview")).toBe("forbidden");
    // the console is the owner's whatever the membership or the pause says
    expect(frameOf({ ...owner, limited: true, noPrices: true }, "/admin/picks")).toBe("console");
  });
});

describe("from one frame to another, the page before never changes its frame", () => {
  test("a link to Picks before the welcome: nothing of the product is drawn, then the welcome", () => {
    const fresh: Reader = { ...reader, welcomeDue: true };
    expect(walk(fresh, "/picks", "/welcome")).toEqual(["splash", "splash", "welcome", "welcome"]);
  });

  test("the welcome, once seen, stays alone until the page it leads to is in", () => {
    expect(walk(reader, "/welcome", "/home")).toEqual(["welcome", "welcome", "product", "product"]);
    expect(walk(reader, "/welcome", "/picks")).toEqual([
      "welcome",
      "welcome",
      "product",
      "product",
    ]);
  });

  test("inside the product the frame never changes", () => {
    expect(walk(reader, "/home", "/picks")).toEqual(["product", "product", "product", "product"]);
    expect(walk(reader, "/picks", "/matches/7878")).toEqual([
      "product",
      "product",
      "product",
      "product",
    ]);
  });

  test("a link to Picks once the session has ended: nothing is drawn, then the sign-in", () => {
    expect(walk(nobody, "/picks", "/login")).toEqual(["splash", "splash", "bare", "bare"]);
  });

  test("the sign-in, once signed in: never inside the product's frame", () => {
    expect(walk(reader, "/login", "/picks")).toEqual(["splash", "splash", "product", "product"]);
  });

  test("the terms and then the sign-in: the text keeps its frame until the sign-in is in", () => {
    expect(walk(nobody, "/legal/terms", "/login")).toEqual(["public", "public", "bare", "bare"]);
  });

  test("the owner, from Picks to the console and back: each page in its own frame", () => {
    const owner: Reader = { ...reader, console: true };
    expect(walk(owner, "/picks", "/admin/overview")).toEqual([
      "product",
      "product",
      "console",
      "console",
    ]);
    expect(walk(owner, "/admin/overview", "/picks")).toEqual([
      "console",
      "console",
      "product",
      "product",
    ]);
  });

  test("no membership, from Picks to the profile: the notice stays until the profile is in", () => {
    const ended: Reader = { ...reader, limited: true };
    expect(walk(ended, "/picks", "/profile")).toEqual(["limited", "limited", "product", "product"]);
    expect(walk(ended, "/profile", "/picks")).toEqual(["product", "product", "limited", "limited"]);
  });

  test("«Solo fútbol», from Picks to Inicio: the page of Picks is never drawn", () => {
    const football: Reader = { ...reader, noPrices: true };
    expect(walk(football, "/picks", "/home")).toEqual([
      "noPrices",
      "noPrices",
      "product",
      "product",
    ]);
  });

  test("consents owed, from Inicio to the terms: the boxes stay until the text is in", () => {
    const owes: Reader = { ...reader, consentsDue: true };
    expect(walk(owes, "/home", "/legal/terms")).toEqual([
      "consents",
      "consents",
      "product",
      "product",
    ]);
  });

  test("an account's page, signed in: Inicio keeps its frame until that page is in, and back", () => {
    expect(walk(reader, "/home", "/forgot-password")).toEqual([
      "product",
      "product",
      "bare",
      "bare",
    ]);
    expect(walk(reader, "/forgot-password", "/home")).toEqual([
      "bare",
      "bare",
      "product",
      "product",
    ]);
  });

  test("the address alone would have framed the page before with the frame of the next", () => {
    // what the gate did before UX-396: on the way to the welcome, the page of Picks alone in the welcome's frame
    const fresh: Reader = { ...reader, welcomeDue: true };
    const onTheWay = leaving("/picks", "/welcome");
    expect(frameOf(fresh, onTheWay.location.pathname)).toBe("welcome");
    expect(frameOf(fresh, pageOnScreen(onTheWay))).toBe("splash");
  });
});
