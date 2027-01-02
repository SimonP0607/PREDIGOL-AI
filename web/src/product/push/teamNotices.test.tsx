/// <reference types="bun" />
/**
 * «Avisos de Junior» (UX-594), without a browser: the three ways of a team and, with its own, a switch for each thing in the order of a match;
 * the line that says what is told of it; its bell, lit unless nothing is told, only for a team they follow and while there are notices to
 * choose; and the way in from the profile: the list with several teams, its own sheet with one.
 */
import { beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { QueryClient } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { PushState, TeamMode, TeamTopic } from "@/lib/api/v1/types_push";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { pushState } from "./pushFixtures";
import { TeamBell, teamLine, TeamNoticesForm, TeamsNotices } from "./TeamNotices";
import { usePush } from "./usePush";

beforeEach(() => setLocale("es"));

const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const form = (mode: TeamMode, topics: TeamTopic[] = ["goals", "end"]) =>
  renderToStaticMarkup(
    <TeamNoticesForm
      team="Junior"
      level="important"
      mode={mode}
      topics={new Set(topics)}
      onMode={() => {}}
      onTopic={() => {}}
    />,
  );
const team = (id: number, name: string) => ({ id, name, logo_url: null });
const seed = (state: PushState) => (client: QueryClient) =>
  client.setQueryData(live.push.queryKey, state);

describe("the sheet of a team", () => {
  test("as in the profile, what they choose for it, or nothing: one is chosen", () => {
    const html = form("profile");
    expect(words(html)).toBe(
      "Avisos de Junior Como en mi perfil Lo importante Elijo para Junior Nada de Junior Lo sigues, pero sin avisos",
    );
    expect(html.match(/type="radio"/g)?.length).toBe(3);
    expect(html.match(/checked=""/g)?.length).toBe(1);
    expect(html).toMatch(/value="profile"[^>]*checked=""|checked=""[^>]*value="profile"/);
    expect(html).not.toContain('role="switch"');
  });

  test("with its own, a switch for each thing, in the order of a match", () => {
    const html = form("own");
    const switches = [
      ...html.matchAll(
        /aria-checked="(true|false)"[^>]*data-testid="team-notices-topic-([a-z]+)"/g,
      ),
    ].map(([, on, topic]) => [topic, on]);
    expect(switches).toEqual([
      ["lineup", "false"],
      ["start", "false"],
      ["goals", "true"],
      ["reds", "false"],
      ["half", "false"],
      ["end", "true"],
      ["story", "false"],
    ]);
    expect(words(html)).toContain("Alineaciones y cambios de hora");
    expect(form("none")).not.toContain('role="switch"');
  });
});

describe("where a team's notices are chosen", () => {
  test("the line says what is told of it", () => {
    expect(teamLine({ team_id: 1, mode: "profile", topics: ["goals"] })).toBe("Como en tu perfil");
    expect(teamLine({ team_id: 1, mode: "own", topics: ["end", "goals"] })).toBe(
      "Los goles y el resultado",
    );
    expect(teamLine({ team_id: 1, mode: "none", topics: [] })).toBe("Sin avisos");
  });

  test("the bell beside a team: lit unless nothing is told of it, and it says so", async () => {
    const bell = (id: number, state = pushState()) =>
      renderPage(<TeamBell team={team(id, "Junior")} />, seed(state));
    const as = await bell(1);
    expect(as).toContain('data-mode="profile"');
    expect(as).toContain('aria-label="Avisos de Junior: encendidos"');
    expect(await bell(2)).toContain('data-mode="own"');
    const none = await bell(3);
    expect(none).toContain('aria-label="Avisos de Junior: apagados"');
    expect(none).toContain("text-subtle-foreground");
    // a team they do not follow, or while there are no notices: nothing is drawn
    expect(await bell(9)).not.toContain("team-bell");
    expect(await bell(1, pushState({ available: false }))).not.toContain("team-bell");
    expect(await bell(1, pushState({ public_key: null }))).not.toContain("team-bell");
  });

  test("from the profile: nothing without teams, and the way in with one or several", async () => {
    function Aside({ teams }: { teams: ReturnType<typeof team>[] }) {
      return (
        <TeamsNotices
          teams={teams}
          push={usePush()}
          trigger={() => <button type="button">Elegir</button>}
        />
      );
    }
    const draw = (teams: ReturnType<typeof team>[]) =>
      renderPage(<Aside teams={teams} />, seed(pushState()));
    expect(await draw([])).not.toContain("Elegir");
    expect(await draw([team(9, "Otro")])).not.toContain("Elegir"); // the server does not know it as theirs
    expect(await draw([team(1, "Junior")])).toContain("Elegir");
    expect(await draw([team(1, "Junior"), team(2, "Cúcuta")])).toContain("Elegir");
  });
});
