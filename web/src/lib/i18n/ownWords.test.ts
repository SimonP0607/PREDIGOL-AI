/// <reference types="bun" />
/** UX-433: what the API sends reaches a screen without the name of who we get it from. */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { ownWords } from "./ownWords";

afterEach(() => setLocale("es"));
setLocale("es");
const read = (value: unknown, path = "/admin/monitoring/health") =>
  JSON.parse(ownWords(JSON.stringify(value), path)) as unknown;

const NAMES =
  /api-?\s?football|api-sports|football-data|odds api|anthropic|claude|haiku|sonnet|opus|openai|gpt|\bexa\b|cloudflare|sentry/i;

/** As the console showed them on 23-dic-2026. */
const SEEN = [
  "topassists season:81:2026: /players/topassists: provider reported errors: {'bug': 'This is on our side, please report us this bug on https://dashboard.api-football.com', 'error': '5xEr'}",
  "unreadable RAW payload 67be90b80bb1 (api-football/2026/10/04/fixtures__67be90b80bb1.json.gz): JSONDecodeError",
  "football-data.co.uk",
  "precios: football-data.co.uk:pinnacle/closing/1X2",
  "API-Football /players/teams",
  "claude-haiku-5-5",
  "claude-opus-5-20260801",
  "Multiagente + Council Haiku (sombra)",
  "escalation · council-opus-v1 · claude-opus-5-5",
  "Presupuesto de IA · Claude del LAB: 50 % del mes",
  "Gastado US$27.59 de US$55.00 en 2026-12 (Claude del LAB). Es un aviso: no se recorta nada por él.",
  "anthropic",
  "openai",
  "exa",
  "Exa: 429",
  "The Odds API: the key was refused (401)",
];

describe("the console's answers", () => {
  test("no provider by its name, in either language, and nothing else is lost", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      const out = read(SEEN) as string[];
      expect(out.filter((t) => NAMES.test(t))).toEqual([]);
      expect(out).toHaveLength(SEEN.length);
    }
    setLocale("es");
    expect(read(SEEN)).toEqual([
      "topassists season:81:2026: /players/topassists: provider reported errors: {'bug': 'This is on our side, please report us this bug on https://…', 'error': '5xEr'}",
      "unreadable RAW payload 67be90b80bb1 (fuente principal/2026/10/04/fixtures__67be90b80bb1.json.gz): JSONDecodeError",
      "archivo histórico",
      "precios: archivo histórico:pinnacle/closing/1X2",
      "fuente principal /players/teams",
      "modelo rápido 5.5",
      "modelo de alta calidad 5",
      "Multiagente + Council modelo rápido (sombra)",
      "escalation · council-alta-calidad-v1 · modelo de alta calidad 5.5",
      "Presupuesto de IA · IA del LAB: 50 % del mes",
      "Gastado US$27.59 de US$55.00 en 2026-12 (IA del LAB). Es un aviso: no se recorta nada por él.",
      "IA",
      "IA alternativa",
      "búsquedas web",
      "búsquedas web: 429",
      "referencia de cuotas: the key was refused (401)",
    ]);
  });

  test("a sentence keeps its full stops and its figures", () => {
    const note = "El modelo acertó 3. El mercado, 5. Con claude-sonnet-5, 7.";
    expect(read([note])).toEqual([
      "El modelo acertó 3. El mercado, 5. Con modelo equilibrado 5, 7.",
    ]);
  });

  test("a field keeps its name and a code its shape: the screens find them as before", () => {
    const same = {
      exa: { spent_usd: 1.5 },
      claude: { share: 0.4 },
      openai: 1,
      anthropic: 2,
      kind: "exa_cut_check",
      code: "exa_spent",
      key: "api_football",
      where: "vps+r2",
      env: "FBI_APIFOOTBALL_LANES",
      agent: "Chrome/156.0.8078.159 Claude/19.56994.1",
    };
    expect(read(same)).toEqual(same);
  });
});

describe("a reader's answers", () => {
  test("the data's names go; a footballer keeps his", () => {
    const player = { name: "Claude Makelele", club: "Opus FC", note: "Exa" };
    expect(read(player, "/players/1")).toEqual(player);
    expect(read(player, "/admin/users/7")).toEqual(player);
    expect(read({ source: "API-Football (parte de bajas)" }, "/teams/5/profile")).toEqual({
      source: "fuente principal (parte de bajas)",
    });
  });

  test("the model that wrote a text goes in any answer: the owner reads it inside a match", () => {
    expect(
      read({ model: "claude-haiku-5-5", player: "Claude" }, "/matches/1/analysis?preview=shadow"),
    ).toEqual({ model: "modelo rápido 5.5", player: "Claude" });
  });

  test("a link still opens: a name inside it is not a text", () => {
    const story = {
      url: "https://www.example.com/football-data-2026/claude-puel-2026?by=exa",
      note: "API-Football: https://www.example.com/api-football-review",
    };
    const told = {
      url: story.url,
      note: "fuente principal: https://www.example.com/api-football-review",
    };
    expect(read(story, "/news")).toEqual(told);
    expect(read(story, "/admin/news")).toEqual(told);
  });

  test("the address of a picture is not a text: it is not touched", () => {
    const logo = { logo_url: "https://media.api-sports.io/football/teams/5.png" };
    expect(read(logo, "/matches/1")).toEqual(logo);
    expect(read(logo, "/admin/data/teams")).toEqual(logo);
  });
});
