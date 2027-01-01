/// <reference types="bun" />
/** The codes the console used to print as they came (UX-601): each has its words, in both languages, and the engine's own words leave its sentences. */
import { afterAll, afterEach, describe, expect, test } from "bun:test";
import { setLocale, translateOr, type Locale } from "@/lib/i18n";
import "@/admin/words";
import {
  agentName,
  callStatus,
  entityText,
  evidenceStatus,
  familyName,
  purposeName,
  signalName,
  sourceTier,
  taskName,
} from "./aiModel";
import { checkpointText, codeText, plainWords } from "./intelText";
import { baselineLabel, beforeText, devigLabel, matchStatus, pickEventText } from "./labels";

afterEach(() => setLocale("es"));
afterAll(() => setLocale("es"));

/** The vocabularies of the server, as its own lists hold them. */
const CODES: Record<string, [(code: string) => string, string[]]> = {
  agent: [
    agentName,
    "brief reviewer extractor claim_extractor quarantine_extractor news_extractor spanish_extractor postmortem post_match_reviewer learning_analyst match stats player council pmr la".split(
      " ",
    ),
  ],
  task: [
    taskName,
    "context evaluation extraction narrative council analyst loss_review escalation owner_research review_analysis review_final".split(
      " ",
    ),
  ],
  family: [familyName, "1X2 DC AH OU BTTS CORNERS CARDS".split(" ")],
  purpose: [
    purposeName,
    "evidence_extraction pick_review match_analysis match_brief postmortem pattern_review web_search daily_report ask learning other".split(
      " ",
    ),
  ],
  call: [callStatus, "ok rejected failed timeout refused over_budget invalid_output".split(" ")],
  signal: [
    signalName,
    "ABSENCES LINEUP SCHEDULE STAKES FORM H2H TACTICS VENUE REFEREE MARKET_MOVE MODEL_MARKET_GAP NEWS RATE DATA_QUALITY VERDICT LINEUP_UNCONFIRMED KEY_ABSENCE_OPEN CONTRADICTORY_NEWS RUMOUR_ONLY STALE_PRICE THIN_MARKET MODEL_UNCALIBRATED WIDE_INTERVAL LOW_STAKES ROTATION LATE_CHANGE DATA_GAP".split(
      " ",
    ),
  ],
  evidence: [evidenceStatus, "CONFIRMED PROBABLE RUMOR CONTRADICTORY OUTDATED".split(" ")],
  tier: [
    sourceTier,
    "official competition club provider journalist media aggregator social unknown".split(" "),
  ],
  origin: [(c) => codeText("origin", c), "provider owner own_calc".split(" ")],
  part: [
    (c) => codeText("part", c),
    "ev edge calibration model_history data_quality price_freshness market_quality context_depth consensus uncertainty context_risk clv_type".split(
      " ",
    ),
  ],
  job: [
    (c) => codeText("job", c),
    "decide nightly weekly calibrate select backfill manual".split(" "),
  ],
  entity: [
    (c) => codeText("entity", c),
    "agent ai_gate calibrator goal_spec market_edge model neutral_rule selection_rule".split(" "),
  ],
  rule: [
    (c) => codeText("rule", c),
    "known_before_kickoff price_known pick_known calibrator_known review_known evidence_known consensus_known family_forecast_known family_price_known tie_legs_known referee_known national_known absences_known forecast_known calendar_known h2h_known scenarios_known tactics_known factors_known slice_known agent_known shadow_review_known scenarios_rank_explained tactics_reread_explained tactics_half_time_explained forecast_pass_open_explained h2h_reread_explained slice_moved_explained".split(
      " ",
    ),
  ],
  run: [(c) => codeText("run", c), "running ok partial failed skipped".split(" ")],
  status: [
    matchStatus,
    "TBD NS 1H HT 2H ET BT P SUSP INT LIVE FT AET PEN PST CANC ABD AWD WO".split(" "),
  ],
};

describe("every code has its words", () => {
  for (const [name, [say, codes]] of Object.entries(CODES))
    for (const locale of ["es", "en"] as Locale[])
      test(`${name}, ${locale}`, () => {
        setLocale(locale);
        for (const code of codes) {
          const words = say(code);
          // in English some words are the code itself («rejected»)
          if (locale === "es") expect(words).not.toBe(code);
          expect(words).not.toMatch(/_|\b(?:shadow|champion|challenger)\b/i);
        }
      });

  test("a code nobody has named yet is shown as it comes, and nothing at all is a dash", () => {
    expect(agentName("new_agent")).toBe("new_agent");
    expect(codeText("rule", "new_rule")).toBe("new_rule");
    expect(codeText("origin", null)).toBe("—");
    expect(entityText("team", 529)).toBe("Equipo 529");
  });
});

describe("when, in words", () => {
  test("a checkpoint and the minutes left before kick-off", () => {
    expect(checkpointText("T-36h")).toBe("36 h antes");
    expect(checkpointText("T-90m")).toBe("90 min antes");
    expect(checkpointText("lineups")).toBe("con la alineación");
    expect(checkpointText("other")).toBe("other");
    expect(beforeText(45)).toBe("45 min antes");
    expect(beforeText(1440)).toBe("24 h antes");
  });
});

describe("the sentences of the server", () => {
  test("say it with the console's words, and without the name of a version", () => {
    expect(
      plainWords("el mercado no tiene edge validado fuera de muestra (edge-gate-v1): se mide"),
    ).toBe("el mercado no tiene ventaja validada fuera de muestra: se mide");
    expect(plainWords("EV calibrado 3,2 %")).toBe("valor esperado 3,2 %");
    expect(plainWords("contexto FULL")).toBe("contexto completo");
    expect(plainWords("revisión APPROVE, 0 señales duras")).toBe(
      "revisión aprobada, 0 señales duras",
    );
    expect(plainWords("otra selección del mismo partido tiene mejor score (")).toBe(
      "otra selección del mismo partido tiene mejor puntaje (",
    );
  });

  test("leave alone the name of a thing, a setting and a sentence in English", () => {
    expect(plainWords("lo dice stake-v1 en la regla")).toBe("lo dice stake-v1 en la regla");
    expect(plainWords("FBI_X=shadow de la prueba")).toBe("FBI_X=shadow de la prueba");
    expect(plainWords("passed gate D with 312 selections")).toBe(
      "passed gate D with 312 selections",
    );
  });

  test("the life of a pick", () => {
    expect(pickEventText("selected by value-v3")).toBe("lo eligió la regla value-v3");
    expect(pickEventText("win on regulation_90")).toBe("resultado: ganado");
    expect(pickEventText("the model version beat the market in its backtest")).toBe(
      "esa versión del modelo superó al mercado en su prueba",
    );
    expect(pickEventText("something else")).toBe("something else");
  });

  test("a reference of the market names its method", () => {
    expect(devigLabel("proportional")).toBe("proporcional");
    expect(baselineLabel("pinnacle/closing/proportional")).toBe("Pinnacle · cierre · proporcional");
    expect(translateOr("admin.labels.historicalPrices", "")).toBe("Cuotas históricas");
  });
});
