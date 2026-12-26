/**
 * «Ajustes» (UX-518; before, in ResearchLive.tsx): how PrediGol is set up, to be read - nothing is changed here. The rule a candidate has to
 * pass, whether the AI and the Telegram bot are connected and what the bot told the owner; and, folded, the competitions that are followed,
 * by country. The page listed two hundred leagues in a column with the number each has where the data comes from, and the names of the
 * server's own settings.
 */
import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { CountryFlag } from "@/components/football/Logos";
import { LimitedRows, TableSkeleton } from "@/components/primitives/DataTable";
import { KeyValue, Panel } from "@/components/primitives/Panel";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { ApiErrorNotice } from "@/components/system/LiveState";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { Input } from "@/components/ui/input";
import { live } from "@/lib/api/v1/queries";
import type { CompetitionSummary, NotificationsOverview } from "@/lib/api/v1/types";
import { holds } from "@/lib/fold";
import { t, translateOr } from "@/lib/i18n";
import { fmtInt, localFixed, localPct } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import { countryLabel } from "@/product/matches/country";
import { Fold } from "./Fold";

function Connected({ on }: { on: boolean }) {
  return (
    <StatusBadge tone={on ? "positive" : "neutral"}>
      {t(on ? "admin.settings.connected" : "admin.settings.notConnected")}
    </StatusBadge>
  );
}

function RulePanel() {
  const q = useLiveQuery(live.picks);
  const rule = q.data?.data.rule;
  const pct = (v: unknown): string => localPct(Number(v), 0);
  return (
    <Panel title={t("admin.settings.rule.title")} subtitle={t("admin.settings.rule.subtitle")}>
      {q.isError ? (
        <ApiErrorNotice error={q.error} />
      ) : rule ? (
        <>
          <KeyValue
            label={t("admin.settings.rule.odds")}
            value={(rule["odds"] as string[]).map((o) => localFixed(Number(o), 2)).join(" – ")}
          />
          <KeyValue
            label={t("admin.settings.rule.value")}
            value={t("admin.settings.rule.atLeast", { x: pct(rule["min_ev"]) })}
          />
          <KeyValue
            label={t("admin.settings.rule.edge")}
            value={t("admin.settings.rule.points", {
              x: localFixed(Number(rule["min_probability_edge"]) * 100, 0),
            })}
          />
          <KeyValue
            label={t("admin.settings.rule.markets")}
            value={(rule["markets"] as string[])
              .map((m) => translateOr(`admin.product.market.${m}`, m))
              .join(", ")}
          />
          <KeyValue label={t("admin.settings.rule.version")} value={String(rule["version"])} />
        </>
      ) : (
        <TableSkeleton rows={4} cols={2} />
      )}
    </Panel>
  );
}

function AiPanel() {
  const q = useLiveQuery(live.analyst);
  const ai = q.data?.data;
  return (
    <Panel title={t("admin.settings.ai.title")} subtitle={t("admin.settings.ai.subtitle")}>
      {q.isError ? (
        <ApiErrorNotice error={q.error} />
      ) : ai ? (
        <>
          <KeyValue label={t("admin.settings.ai.model")} value={<Connected on={ai.configured} />} />
          <KeyValue label={t("admin.settings.ai.tools")} value={fmtInt(ai.tools.length)} />
          {ai.missing.length > 0 ? (
            <p className="mt-2 text-caption text-warning" title={ai.missing.join(", ")}>
              {t("admin.settings.ai.missing")}
            </p>
          ) : null}
        </>
      ) : (
        <TableSkeleton rows={2} cols={2} />
      )}
    </Panel>
  );
}

function BotPanel({ bot }: { bot: NotificationsOverview }) {
  const count = (...states: string[]): number =>
    states.reduce((n, s) => n + (bot.by_status[s] ?? 0), 0);
  const kept = count("queued", "skipped");
  return (
    <Panel title={t("admin.settings.bot.title")} subtitle={t("admin.settings.bot.subtitle")}>
      <KeyValue
        label={t("admin.settings.bot.channel")}
        value={<Connected on={bot.channel_configured} />}
      />
      <KeyValue label={t("admin.settings.bot.sent")} value={fmtInt(count("sent"))} />
      <KeyValue label={t("admin.settings.bot.failed")} value={fmtInt(count("failed"))} />
      {kept > 0 ? <KeyValue label={t("admin.settings.bot.kept")} value={fmtInt(kept)} /> : null}
    </Panel>
  );
}

function BotMessages({ rows }: { rows: NotificationsOverview["recent"] }) {
  return (
    <Fold title={t("admin.settings.bot.recent")} count={rows.length} testId="bot-messages">
      <LimitedRows rows={rows} step={10}>
        {(shown) => (
          <ul className="divide-y divide-border">
            {shown.map((n) => (
              <li key={n.id} className="px-4 py-3">
                <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                  <span className="min-w-0 break-words text-sm font-medium">{n.title}</span>
                  <span className="numeric shrink-0 text-caption text-muted-foreground">
                    {formatDateTime(n.created_at)}
                  </span>
                </div>
                <p className="mt-0.5 whitespace-pre-line text-caption text-muted-foreground [overflow-wrap:anywhere]">
                  {n.body}
                </p>
                <p className="mt-0.5 text-caption text-subtle-foreground">
                  {translateOr(`admin.settings.bot.kinds.${n.kind}`, n.kind)}
                  {n.status === "sent" ? null : (
                    <span
                      className={n.status === "failed" ? "text-negative" : undefined}
                      title={n.last_error ?? undefined}
                    >
                      {" · "}
                      {translateOr(`admin.settings.bot.states.${n.status}`, n.status)}
                    </span>
                  )}
                </p>
              </li>
            ))}
          </ul>
        )}
      </LimitedRows>
    </Fold>
  );
}

/** The competitions a country at a time, its own name first and the international ones at the end; what is typed finds either. */
export function countriesOf(
  rows: readonly CompetitionSummary[],
  typed: string,
): Array<{ country: string | null; flag: string | null; names: string[] }> {
  const groups = new Map<
    string,
    { country: string | null; flag: string | null; names: string[] }
  >();
  for (const c of rows) {
    if (!c.is_tracked) continue;
    const country = countryLabel(c.country, c.country_code) ?? null;
    if (!holds(`${country ?? t("admin.settings.leagues.international")} ${c.name}`, typed))
      continue;
    const group = groups.get(country ?? "") ?? { country, flag: c.flag_url ?? null, names: [] };
    group.names.push(c.name);
    groups.set(country ?? "", group);
  }
  return [...groups.values()]
    .map((g) => ({ ...g, names: g.names.sort((a, b) => a.localeCompare(b)) }))
    .sort((a, b) => (a.country ?? "\uffff").localeCompare(b.country ?? "\uffff"));
}

function Leagues({ rows }: { rows: readonly CompetitionSummary[] }) {
  const [typed, setTyped] = useState("");
  const groups = useMemo(() => countriesOf(rows, typed), [rows, typed]);
  return (
    <Fold
      title={t("admin.settings.leagues.title")}
      count={rows.filter((c) => c.is_tracked).length}
      testId="tracked-leagues"
    >
      <div className="p-4">
        <label className="relative block sm:max-w-sm">
          <span className="sr-only">{t("admin.settings.leagues.search")}</span>
          <Search
            aria-hidden
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-subtle-foreground"
          />
          <Input
            type="search"
            fieldSize="sm"
            className="pl-9"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder={t("admin.settings.leagues.search")}
          />
        </label>
        {groups.length === 0 ? (
          <p className="mt-4 text-sm text-muted-foreground" role="status">
            {t("admin.settings.leagues.none")}
          </p>
        ) : (
          <ul className="mt-4 columns-1 gap-8 md:columns-2 xl:columns-3">
            {groups.map((g) => (
              <li key={g.country ?? "world"} className="mb-3 break-inside-avoid-column text-sm">
                <span className="flex items-center gap-2 font-semibold">
                  <CountryFlag src={g.flag} name={g.country} height={11} />
                  {g.country ?? t("admin.settings.leagues.international")}
                </span>
                <span className="text-muted-foreground">{g.names.join(" · ")}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Fold>
  );
}

export function SettingsPage() {
  const bot = useLiveQuery(live.notifications);
  const leagues = useLiveQuery(live.competitions);
  return (
    <div className="space-y-4">
      <PageHeader
        title={t("admin.pages.settings.title")}
        description={t("admin.pages.settings.description")}
      />
      <div className="grid items-start gap-4 lg:grid-cols-3">
        <RulePanel />
        <AiPanel />
        {bot.data ? (
          <BotPanel bot={bot.data.data} />
        ) : bot.isError ? (
          <ApiErrorNotice error={bot.error} />
        ) : (
          <TableSkeleton rows={3} cols={2} />
        )}
      </div>
      <div className="space-y-3">
        {leagues.data ? <Leagues rows={leagues.data.data} /> : null}
        {bot.data?.data.recent.length ? <BotMessages rows={bot.data.data.recent} /> : null}
      </div>
    </div>
  );
}
