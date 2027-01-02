/// <reference types="bun" />
/**
 * The public page (UX-624): whole in both languages, true to its figures, and closed - it asks the API nothing, brings nothing from outside,
 * and leads only to the ways in and the legal texts.
 */
import { describe, expect, test } from "bun:test";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { READER_KEY } from "@/lib/early";
import { LANG_KEY } from "@/lib/i18n/negotiate";
import { hasSession, landingDocument, landingLocale } from "./document";
import { dip, FIRST_SAID, LIGHTS, SAID, thousands } from "./figures";
import { PICTURES } from "./LandingPage";
import { WORDS, type Words } from "./words";

const WEB = join(import.meta.dir, "..", "..", "..");
const sheet = readFileSync(join(import.meta.dir, "landing.css"), "utf8");
const program = readFileSync(join(import.meta.dir, "program.js"), "utf8");
const page = (locale: "es" | "en") =>
  landingDocument(locale, "NUMBER", { sheet, program, titles: "/assets/titles.woff2" });
/** The parts of a text between two marks. */
const between = (text: string, from: string, to: string) =>
  text
    .split(from)
    .slice(1)
    .map((part) => part.slice(0, part.indexOf(to)));
/** What the page says, without its style sheet, its programs and its marks. */
function words(html: string): string {
  let said = "";
  new HTMLRewriter()
    .on("body *", {
      text(t) {
        said += t.text;
        if (t.lastInTextNode) said += " ";
      },
    })
    .on("script, style", { element: (e) => void e.remove() })
    .transform(html);
  return said.replaceAll("&nbsp;", " ").replace(/\s+/g, " ").trim();
}
const request = (address: string, headers: Record<string, string> = {}) =>
  new Request(`https://predigolai.com${address}`, { headers });

/** Every sentence of a language, whatever its place. */
function sentences(of: unknown): string[] {
  if (typeof of === "string") return [of];
  if (typeof of === "function") return [String((of as (...n: number[]) => string)(60, 70))];
  if (of && typeof of === "object") return Object.values(of).flatMap(sentences);
  return [];
}
/** The shape of a language: which sentences it has, not what they say. */
function shape(of: unknown): unknown {
  if (Array.isArray(of)) return of.map(shape);
  if (of && typeof of === "object")
    return Object.fromEntries(Object.entries(of).map(([k, v]) => [k, shape(v)]));
  return typeof of;
}

describe("its words", () => {
  test("promise the free days a new account gets, and not others (UX-627)", () => {
    const code = readFileSync(
      join(WEB, "..", "backend", "src", "fbi", "customer", "membership.py"),
      "utf8",
    );
    const days = /TRIAL_DAYS_DEFAULT = \d+, \d+, (\d+)/.exec(code)?.[1];
    for (const [locale, said] of [
      ["es", `${days} días gratis`],
      ["en", `${days} days free`],
    ] as const) {
      expect(WORDS[locale].price.free).toBe(said);
      expect(WORDS[locale].ticks[0]).toBe(said);
      expect(WORDS[locale].meta.description).toContain(said);
    }
  });

  test("are the same in both languages, sentence by sentence, and none is empty", () => {
    expect(shape(WORDS.en)).toEqual(shape(WORDS.es));
    for (const w of Object.values(WORDS) as Words[])
      for (const s of sentences(w)) expect(s.trim().length).toBeGreaterThan(0);
  });

  test("promise nothing, and name neither who gives the data nor a bookmaker", () => {
    for (const w of Object.values(WORDS) as Words[]) {
      const all = sentences(w).join("\n");
      expect(all).not.toMatch(/api-?football|the odds api|sportmonks|provider|proveedor/i);
      expect(all).not.toMatch(/bet365|betano|1xbet|pinnacle|william hill|rushbet|wplay|codere/i);
      expect(all).not.toMatch(
        /apuesta segura|fij[oa]s? del día|garantizad[oa]s?\b|sure bet|guaranteed/i,
      );
      expect(all).not.toMatch(/inteligencia artificial|\bIA\b|\bAI\b/);
    }
  });

  test("say over 18, that it is no bookmaker and who helps, on the page itself", () => {
    const es = words(page("es"));
    expect(es).toContain("Solo mayores de 18");
    expect(es).toContain("no es una casa de apuestas ni recibe dinero de apuestas");
    expect(es).toContain("Línea 106");
    const en = words(page("en"));
    expect(en).toContain("Over 18 only");
    expect(en).toContain("it is not a bookmaker");
    expect(en).toContain("line 106");
  });

  test("the notice is the product's own, word for word", () => {
    for (const l of ["es", "en"] as const) {
      const common = JSON.parse(
        readFileSync(join(WEB, "src", "locales", l, "common.json"), "utf8"),
      ) as { disclaimer: string };
      expect(WORDS[l].foot.notice).toBe(common.disclaimer);
    }
  });
});

describe("its figures", () => {
  test("the page opens with 65 %: sixty-four lights of a hundred, and what they are", () => {
    expect(FIRST_SAID.said).toBe(65);
    const html = page("es");
    const lit = html.match(/<i data-n="\d+" class="on"/g)?.length;
    expect(lit).toBe(FIRST_SAID.happened);
    expect(html).toContain('aria-label="64 luces encendidas de 100"');
    const said = words(html);
    expect(said).toContain("Dijimos 65 %. Pasó 64 de cada 100 veces.");
    expect(said).toContain(
      "Las otras 36 , no pasó: eso es lo que significa un 65 %. Son las 892 veces que dijimos entre 60 y 70 %",
    );
  });

  test("every range has its choice, with all the program writes when it is chosen", () => {
    const html = page("es");
    for (const r of SAID) {
      const choice = html.match(new RegExp(`<input[^>]*value="${r.said}"[^>]*>`))?.[0] ?? "";
      expect(choice).toContain(`data-happened="${r.happened}"`);
      expect(choice).toContain(`data-times="${thousands(r.times, "es")}"`);
      expect(choice).toContain(`data-between="${r.low} y ${r.low + 10}"`);
      expect(r.said).toBeGreaterThanOrEqual(r.low);
      expect(r.said).toBeLessThan(r.low + 10);
    }
  });

  test("a hundred lights, each once, in a stand that curves", () => {
    expect([...LIGHTS].sort((a, b) => a - b)).toEqual(Array.from({ length: 100 }, (_, i) => i));
    expect([dip(0), dip(19)]).toEqual([0, 0]);
    expect(dip(9)).toBe(dip(10));
    expect(dip(9)).toBeGreaterThan(dip(4));
  });

  test("a thousand is written as each language writes it", () => {
    expect([thousands(2405, "es"), thousands(2405, "en"), thousands(66, "es")]).toEqual([
      "2.405",
      "2,405",
      "66",
    ]);
  });
});

describe("what it brings and where it leads", () => {
  test("nothing from outside, and no question to the API", () => {
    for (const l of ["es", "en"] as const) {
      const html = page(l);
      const asked = [...html.matchAll(/\b(?:src|srcSet|srcset)="([^"]+)"/g)].map((m) => m[1]!);
      expect(asked.length).toBeGreaterThan(10);
      for (const a of asked) expect(a).toMatch(/^\/(landing-1|brand)\//);
      expect(html).not.toContain("/api/");
      expect(html).not.toMatch(/<form|<iframe|https?:\/\/(?!predigolai\.com)(?!www\.w3\.org)/);
    }
    // only the files of the page that follows, once they read this one (UX-647): nothing is asked of the API nor said of who reads
    expect(program).not.toMatch(/XMLHttpRequest|sendBeacon|cookie|\/api\b|method:|body:/);
    expect([...program.matchAll(/\bfile\(([^)]+)\)/g)].map((m) => m[1])).toEqual([
      "address",
      '"/register"',
      'l.getAttribute("href"',
    ]);
    expect(program.match(/fetch\(/g)).toHaveLength(1);
  });

  test("only to the ways in, the legal texts, its own parts and the other language", () => {
    for (const l of ["es", "en"] as const) {
      const html = page(l);
      const to = new Set([...html.matchAll(/<a [^>]*href="([^"]+)"/g)].map((m) => m[1]!));
      for (const t of to)
        expect(t).toMatch(/^(#[a-z]+|\/register|\/login|\/legal\/[a-z-]+|\/\?lang=(es|en))$/);
      for (const t of to) if (t.startsWith("#")) expect(html).toContain(`id="${t.slice(1)}"`);
    }
  });

  test("every picture is there, in its two forms", () => {
    const html = page("es");
    const files = new Set(
      [...html.matchAll(/"(\/landing-1\/[^"]+)"/g)].map((m) => m[1]!.slice(PICTURES.length + 1)),
    );
    for (const f of files) expect(existsSync(join(WEB, "public", "landing-1", f)), f).toBe(true);
    expect([...files].filter((f) => f.endsWith(".avif")).length).toBe(
      [...files].filter((f) => f.endsWith(".webp")).length,
    );
    expect(existsSync(join(WEB, "public", "landing-1", "compartir.jpg"))).toBe(true);
  });

  test("a picture says what it shows, or that it is only drawing", () => {
    for (const img of page("es").match(/<img [^>]*>/g) ?? []) expect(img).toContain('alt="');
  });
});

describe("the page as a document", () => {
  test("its programs carry the number of that answer, and nothing else runs", () => {
    const html = page("es");
    expect(html.startsWith('<!DOCTYPE html><html lang="es">')).toBe(true);
    const programs = between(html, "<script", ">");
    expect(programs).toEqual([' nonce="NUMBER"', ' nonce="NUMBER"']);
    expect(html).not.toMatch(/\son[a-z]+="/);
  });

  test("search engines keep it, in its two addresses, and it says how it is shown when shared", () => {
    const es = page("es");
    expect(es).toContain('<meta name="robots" content="index, follow"/>');
    expect(es).toContain('<link rel="canonical" href="https://predigolai.com/"/>');
    expect(page("en")).toContain('<link rel="canonical" href="https://predigolai.com/?lang=en"/>');
    expect(es).toContain('content="https://predigolai.com/landing-1/compartir.jpg"');
    for (const w of Object.values(WORDS) as Words[]) {
      expect(w.meta.title.length).toBeLessThanOrEqual(60);
      expect(w.meta.description.length).toBeLessThanOrEqual(160);
    }
  });

  test("one title, and the parts under it in order", () => {
    const heads = [...page("es").matchAll(/<h([1-6])/g)].map((m) => Number(m[1]));
    expect(heads.filter((h) => h === 1)).toHaveLength(1);
    expect(heads[0]).toBe(1);
    heads.forEach((h, i) => expect(h - (heads[i - 1] ?? 1)).toBeLessThanOrEqual(1));
  });

  test("its colours are the system's: the same names, the same values", () => {
    const system = readFileSync(join(WEB, "src", "styles.css"), "utf8");
    const value = (css: string, name: string) =>
      css
        .match(new RegExp(`--${name}:\\s*(oklch\\([^)]*\\))`))?.[1]
        ?.replace(/(^|[\s(])\./g, "$10.")
        .replace(/\s+/g, " ");
    const names = [...sheet.matchAll(/--([a-z-]+):\s*oklch\(/g)].map((m) => m[1]!);
    expect(names.length).toBeGreaterThanOrEqual(14);
    for (const n of names) expect(`${n} ${value(sheet, n)}`).toBe(`${n} ${value(system, n)}`);
  });
});

describe("who sees it", () => {
  test("a reader is known by the session's cookie, with or without the prefix, and by no other", () => {
    expect(hasSession("__Host-predigol_session=abc")).toBe(true);
    expect(hasSession("a=1; predigol_session=abc")).toBe(true);
    for (const c of [null, "", "other=predigol_session", "not_predigol=1"])
      expect(hasSession(c)).toBe(false);
  });

  test("in the language of the address, then the browser's, then Spanish", () => {
    expect(landingLocale(request("/?lang=en", { "accept-language": "es-CO" }))).toBe("en");
    expect(landingLocale(request("/", { "accept-language": "en-GB,en;q=0.5" }))).toBe("en");
    // a computer in English whose owner also has Spanish in it (UX-638)
    expect(landingLocale(request("/", { "accept-language": "en-US,en;q=0.9,es-CO;q=0.8" }))).toBe(
      "es",
    );
    expect(landingLocale(request("/?lang=fr"))).toBe("es");
    expect(landingLocale(request("/"))).toBe("es");
  });

  /** The program in the head, run with what a browser keeps, the address and the page's language: where it goes, and what it keeps then. */
  const opens = (kept: Record<string, string>, search: string, lang = "es") => {
    const first = between(page("es"), '<script nonce="NUMBER">', "</script>")[0] ?? "";
    const store = { ...kept };
    const to: string[] = [];
    new Function("localStorage", "location", "document", first)(
      {
        getItem: (key: string) => store[key] ?? null,
        setItem: (key: string, value: string) => (store[key] = value),
      },
      { search, replace: (address: string) => to.push(address) },
      { documentElement: { lang } },
    );
    return { to: to[0], lang: store[LANG_KEY] };
  };

  test("whoever has been signed in here goes on to Inicio, unless they ask to see it", () => {
    const reader = { [READER_KEY]: "1" };
    expect(opens(reader, "").to).toBe("/home");
    expect(opens(reader, "?lang=en").to).toBe("/home");
    expect(opens(reader, "?ver").to).toBeUndefined();
    expect(opens(reader, "?lang=en&ver=1").to).toBeUndefined();
    expect(opens({}, "").to).toBeUndefined();
  });

  test("the language touched here is the registration's, and the one chosen in the product is this page's (UX-638)", () => {
    expect(opens({}, "?lang=en", "en")).toEqual({ to: undefined, lang: "en" });
    expect(opens({ [LANG_KEY]: "en" }, "?lang=es", "es")).toEqual({ to: undefined, lang: "es" });
    expect(opens({ [LANG_KEY]: "en" }, "", "es")).toEqual({ to: "/?lang=en", lang: "en" });
    expect(opens({ [LANG_KEY]: "es" }, "?ver", "en").to).toBe("/?lang=es&ver");
    // the page is already in it, nothing was chosen, or what is kept is not one of ours
    expect(opens({ [LANG_KEY]: "es" }, "", "es").to).toBeUndefined();
    expect(opens({}, "", "en")).toEqual({ to: undefined, lang: undefined });
    expect(opens({ [LANG_KEY]: "fr" }, "", "es").to).toBeUndefined();
  });
});
