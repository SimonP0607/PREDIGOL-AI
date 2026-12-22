/**
 * «Líderes» of «Jugadores» (lámina J01; UX-339, UX-373): a competition season's best in eight figures, in total or per 90 minutes. A
 * phone opens one list and its pills choose which; a tablet opens two side by side and a desktop four, with the rest under «Más
 * listas», each opened beside them. Every list says the minutes behind a figure and, per 90, the total it comes from.
 */
import { useState } from "react";
import { ChevronRight } from "lucide-react";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { Segmented } from "@/components/ui/segmented";
import { intlTag } from "@/lib/i18n";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card } from "@/product/shared/States";
import {
  formatValue,
  OPEN_KINDS,
  type HubEntry,
  type HubList,
  type HubMode,
  type LeaderKind,
} from "./hubModel";
import { t } from "./hubText";
import { Face, MORE, Pill, PlayerLink } from "./pieces";

const SHOWN = 5;

function Row({ entry, mode, first }: { entry: HubEntry; mode: HubList["mode"]; first: boolean }) {
  const locale = intlTag();
  const whole = new Intl.NumberFormat(locale);
  const behind =
    entry.minutes === null
      ? null
      : entry.total !== null
        ? t("playershub.leaders.totalIn", {
            total: whole.format(entry.total),
            n: whole.format(entry.minutes),
          })
        : t("playershub.leaders.minutes", { n: whole.format(entry.minutes) });
  return (
    <li className="flex min-h-12 items-center gap-2.5 py-2">
      <span className="numeric w-5 shrink-0 text-center text-[0.8125rem] font-bold text-muted-foreground">
        {entry.rank}
      </span>
      <Face name={entry.name} photo={entry.photo} />
      <PlayerLink id={entry.playerId} className="min-w-0 flex-1 rounded-md">
        <span className="block truncate text-sm font-semibold">{entry.name}</span>
        <span className="block truncate text-caption text-muted-foreground">
          {[entry.team, behind].filter(Boolean).join(" · ")}
        </span>
      </PlayerLink>
      <span
        className={cn("numeric shrink-0 text-base font-bold", first && "text-primary")}
        data-testid="hub-leader-value"
      >
        {formatValue(entry.value, mode, locale)}
      </span>
    </li>
  );
}

/** One list: its first five, and the rest when asked. `titled`: beside others it says what it is; alone, its pill already does. */
export function LeaderCard({ list, titled }: { list: HubList; titled: boolean }) {
  const [all, setAll] = useState(false);
  const rows = all ? list.entries : list.entries.slice(0, SHOWN);
  const more =
    list.entries.length > SHOWN ? (
      <button
        type="button"
        onClick={() => setAll((v) => !v)}
        aria-expanded={all}
        className={MORE}
        data-testid={`hub-more-${list.kind}`}
      >
        {all ? t("playershub.leaders.fewer") : t("playershub.leaders.full")}
        {titled ? (
          <span className="sr-only">: {t(`playershub.leaders.kind.${list.kind}`)}</span>
        ) : null}
        {all ? null : <ChevronRight aria-hidden className="h-3.5 w-3.5" />}
      </button>
    ) : null;
  return (
    <Card as="div" className="flex flex-col gap-1 p-4" data-testid={`hub-list-${list.kind}`}>
      {titled ? (
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="font-display text-base font-bold leading-tight">
              {t(`playershub.leaders.kind.${list.kind}`)}
            </h3>
            {list.mode === "mean" ? null : (
              <p className="mt-0.5 text-caption text-muted-foreground">
                {t(`playershub.leaders.${list.mode === "per90" ? "per90Of" : "total"}`)}
              </p>
            )}
          </div>
          {more}
        </div>
      ) : null}
      <ol className="divide-y divide-border">
        {rows.map((e, i) => (
          <Row
            key={`${e.playerId ?? e.name}-${e.rank}`}
            entry={e}
            mode={list.mode}
            first={i === 0}
          />
        ))}
      </ol>
      {titled ? null : more}
    </Card>
  );
}

export function LeadersBlock({
  lists,
  mode,
  onMode,
  minMinutes,
  season,
  told,
  unnamed,
  note,
}: {
  lists: readonly HubList[];
  mode: HubMode;
  /** Absent for a league with the lists of its page only: they are a total and never a rate. */
  onMode?: ((mode: HubMode) => void) | undefined;
  minMinutes: number;
  season: number | null;
  /** The matches with player statistics and all the ones played; null for a league without them. */
  told: { matches: number; played: number } | null;
  /** The goals of the season nobody is named for. */
  unnamed: number;
  /** What this league does not give. */
  note?: string | undefined;
}) {
  const desk = useMediaQuery("(min-width: 1024px)");
  const tablet = useMediaQuery("(min-width: 640px)");
  const [kind, setKind] = useState<LeaderKind>("goals");
  const [opened, setOpened] = useState<readonly LeaderKind[]>([]);
  const wide = desk || tablet;
  const main = OPEN_KINDS[desk ? "desktop" : "tablet"];
  const shown = wide
    ? [
        ...lists.filter((l) => main.includes(l.kind)),
        ...lists.filter((l) => !main.includes(l.kind) && opened.includes(l.kind)),
      ]
    : [lists.find((l) => l.kind === kind) ?? lists[0]].filter((l): l is HubList => l !== undefined);
  const rest = wide ? lists.filter((l) => !main.includes(l.kind)) : [];
  const about = [
    season !== null ? t("playershub.leaders.season", { season }) : null,
    told === null
      ? null
      : told.matches < told.played
        ? t("playershub.leaders.matchesOf", { n: told.matches, m: told.played })
        : t("playershub.leaders.matches", { n: told.matches }),
  ].filter(Boolean);
  return (
    <section
      aria-labelledby="hub-leaders-title"
      className="min-w-0 space-y-3"
      data-testid="hub-leaders"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 id="hub-leaders-title" className={SECTION_TITLE}>
            {t("playershub.leaders.title")}
          </h2>
          {about.length ? (
            <p className="text-caption text-muted-foreground" data-testid="hub-leaders-season">
              {about.join(" · ")}
            </p>
          ) : null}
        </div>
        {onMode ? (
          <Segmented<HubMode>
            size="lg"
            full={!wide}
            value={mode}
            onChange={onMode}
            label={t("playershub.leaders.mode")}
            testId="hub-leaders-mode"
            options={[
              { value: "total", label: t("playershub.leaders.total") },
              { value: "per90", label: t("playershub.leaders.per90") },
            ]}
          />
        ) : null}
      </div>
      {!wide && lists.length > 1 ? (
        <ScrollStrip
          role="group"
          aria-label={t("playershub.leaders.choose")}
          data-testid="hub-leader-kinds"
          className="-mx-4 flex gap-2 px-4"
        >
          {lists.map((l) => (
            <Pill
              key={l.kind}
              on={l.kind === shown[0]?.kind}
              onClick={() => setKind(l.kind)}
              testId={`hub-kind-${l.kind}`}
            >
              {t(`playershub.leaders.kind.${l.kind}`)}
            </Pill>
          ))}
        </ScrollStrip>
      ) : null}
      <div className={cn("grid gap-3", wide && shown.length > 1 && "sm:grid-cols-2")}>
        {shown.map((l) => (
          <LeaderCard key={`${l.kind}-${l.mode}`} list={l} titled={wide} />
        ))}
      </div>
      {rest.length ? (
        <div
          role="group"
          aria-label={t("playershub.leaders.moreLists")}
          className="flex flex-wrap items-center gap-2"
          data-testid="hub-more-lists"
        >
          <span aria-hidden className="mr-1 text-[0.8125rem] text-muted-foreground">
            {t("playershub.leaders.moreLists")}
          </span>
          {rest.map((l) => (
            <Pill
              key={l.kind}
              on={opened.includes(l.kind)}
              onClick={() =>
                setOpened((now) =>
                  now.includes(l.kind) ? now.filter((k) => k !== l.kind) : [...now, l.kind],
                )
              }
              testId={`hub-kind-${l.kind}`}
            >
              {t(`playershub.leaders.kind.${l.kind}`)}
            </Pill>
          ))}
        </div>
      ) : null}
      <p className="text-caption text-subtle-foreground" data-testid="hub-leaders-notes">
        {[
          note,
          unnamed > 0 ? t("playershub.leaders.unnamed", { count: unnamed }) : null,
          onMode ? t("playershub.leaders.ties") : null,
          onMode && minMinutes > 0 ? t("playershub.leaders.per90Rule", { n: minMinutes }) : null,
        ]
          .filter(Boolean)
          .join(" ")}
      </p>
    </section>
  );
}
