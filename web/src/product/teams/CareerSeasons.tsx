/**
 * «Temporada a temporada», the first block of a player's Trayectoria (UX-566): what he did in each season wherever he played (BE-152), and not only in the
 * competitions PrediGol follows. A line is a season with a club; a tap opens its competitions. On a phone it says three figures and the rest go under each
 * competition; the desk has a column for each. The clubs and his national side are apart, and a club's friendlies are told and never added.
 *
 * What nobody recorded is a dash and not a 0, and the seasons without figures are named: the total says it is of the others.
 */
import { Fragment, useId, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import type { CareerSeason, PlayerCareer } from "@/lib/api/v1/types_career";
import { live } from "@/lib/api/v1/queries";
import { intlTag } from "@/lib/i18n";
import { fmtInt, localFixed } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { ChipGroup } from "@/product/picks/Controls";
import {
  counts,
  linesOf,
  SHORT,
  totalOf,
  WHOLE,
  yearsSaid,
  type CareerLine,
  type Figure,
} from "./career";
import { ratingOf } from "./playerModel";
import { Block } from "./ProfileBlock";
import { t } from "./profileText";

/** How many lines are drawn before «Ver todas». */
const SHOWN = 10;

type Side = "club" | "national";
type Post = "field" | "keeper";

const cell = "numeric py-2 pl-2 text-right align-middle";

/** The columns a phone leaves out are the desk's. */
const wideOnly = (f: Figure, post: Post) => (SHORT[post].includes(f) ? "" : "max-lg:hidden");

/** What is said under a competition's name: on every screen what has no column, and on a phone what has none there. */
function detailsOf(r: CareerSeason): Array<{ text: string; phone: boolean }> {
  const rating = ratingOf(r.rating);
  const said: Array<[string | null, boolean]> = [
    [counts(r) ? null : t("playerprofile.seasons.friendly"), false],
    [r.starts !== null ? t("playerprofile.seasons.starts", { count: r.starts }) : null, true],
    [
      r.minutes !== null ? t("playerprofile.seasons.minutes", { n: fmtInt(r.minutes) }) : null,
      true,
    ],
    [r.yellow_cards ? t("playerprofile.seasons.yellow", { count: r.yellow_cards }) : null, true],
    [r.red_cards ? t("playerprofile.seasons.red", { count: r.red_cards }) : null, true],
    [
      rating !== null ? t("playerprofile.seasons.rating", { n: localFixed(rating, 1) }) : null,
      false,
    ],
  ];
  return said.flatMap(([text, phone]) => (text === null ? [] : [{ text, phone }]));
}

/** Each piece is whole on its line, and its dot goes with it: none begins a line. */
function Detail({ r }: { r: CareerSeason }) {
  const said = detailsOf(r);
  const lastWide = said.map((x) => x.phone).lastIndexOf(false);
  if (said.length === 0) return null;
  return (
    <span className="block text-caption text-muted-foreground">
      {said.map((x, i) => (
        <Fragment key={i}>
          <span className={cn("whitespace-nowrap", x.phone && "lg:hidden")}>
            {x.text}
            {i < said.length - 1 ? (
              <span className={cn(!x.phone && i === lastWide && "lg:hidden")}> ·</span>
            ) : null}
          </span>{" "}
        </Fragment>
      ))}
    </span>
  );
}

function Line({ line, post }: { line: CareerLine; post: Post }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <>
      <tbody className="border-t border-border" data-testid="career-season">
        <tr>
          <th scope="row" className="p-0 text-left font-normal">
            <button
              type="button"
              aria-expanded={open}
              aria-controls={id}
              onClick={() => setOpen(!open)}
              className="flex min-h-14 w-full items-center gap-2.5 rounded-md py-2 text-left hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <TeamLogo src={line.logo} name={line.team ?? "—"} size={28} />
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-1 text-sm font-semibold leading-snug">
                  <span className="numeric">{line.name}</span>
                  <ChevronDown
                    aria-hidden
                    className={cn(
                      "h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
                      open && "rotate-180",
                    )}
                  />
                </span>
                <span className="block break-words text-caption text-muted-foreground">
                  {line.team ?? "—"}
                </span>
              </span>
            </button>
          </th>
          {WHOLE[post].map((f) => (
            <td key={f} className={cn(cell, "text-sm font-semibold", wideOnly(f, post))}>
              {fmtInt(line.sum[f])}
            </td>
          ))}
        </tr>
      </tbody>
      <tbody id={id} hidden={!open} data-testid="career-competitions">
        {open
          ? line.rows.map((r, i) => (
              <tr key={i} className={cn(!counts(r) && "text-muted-foreground")}>
                <th scope="row" className="break-words py-2 pl-[2.375rem] text-left font-normal">
                  {r.competition_id !== null ? (
                    <Link
                      to="/competitions/$competitionId"
                      params={{ competitionId: String(r.competition_id) }}
                      className="tap-y relative block text-sm leading-snug hover:text-primary"
                    >
                      {r.competition ?? "—"}
                    </Link>
                  ) : (
                    <span className="block text-sm leading-snug">
                      {r.competition ?? t("playerprofile.seasons.unnamed")}
                    </span>
                  )}
                  <Detail r={r} />
                </th>
                {WHOLE[post].map((f) => (
                  <td
                    key={f}
                    className={cn(cell, "align-top text-sm leading-snug", wideOnly(f, post))}
                  >
                    {fmtInt(r[f])}
                  </td>
                ))}
              </tr>
            ))
          : null}
      </tbody>
    </>
  );
}

/** What he did in all of them, in the same three figures a phone says of each. */
function Total({
  lines,
  post,
  whole,
}: {
  lines: readonly CareerLine[];
  post: Post;
  whole: boolean;
}) {
  const sum = totalOf(lines);
  const seasons = new Set(lines.map((l) => l.season)).size;
  return (
    <div className="space-y-2" data-testid="career-total">
      <p className="text-caption text-muted-foreground">
        {whole
          ? t("playerprofile.seasons.whole")
          : t("playerprofile.seasons.partial", { count: seasons })}
      </p>
      <dl className="grid max-w-lg grid-cols-3 gap-2">
        {SHORT[post].map((f) => (
          <div
            key={f}
            className="flex min-w-0 flex-col-reverse justify-end rounded-xl border border-border bg-elevated px-1 py-2.5 text-center"
          >
            <dt className="text-caption text-muted-foreground">
              {t(`playerprofile.seasons.fig.${f}`)}
            </dt>
            <dd className="numeric font-display text-lg font-semibold">{fmtInt(sum[f])}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function CareerSeasonsView({
  career,
  keeper,
}: {
  career: Pick<PlayerCareer, "seasons" | "missing">;
  keeper: boolean;
}) {
  const [picked, setSide] = useState<Side>("club");
  const [all, setAll] = useState(false);
  const clubs = linesOf(career.seasons, false);
  const nation = linesOf(career.seasons, true);
  if (clubs.length + nation.length === 0) return null;
  const side: Side = clubs.length === 0 ? "national" : nation.length === 0 ? "club" : picked;
  const lines = side === "club" ? clubs : nation;
  const shown = all ? lines : lines.slice(0, SHOWN);
  const post: Post = keeper ? "keeper" : "field";
  // the seasons without figures are his clubs': of a national side nobody says which there are
  const years = side === "club" ? yearsSaid(career.missing) : [];
  return (
    <Block
      title={t("playerprofile.seasons.title")}
      testId="player-career-seasons"
      aside={
        clubs.length > 0 && nation.length > 0 ? (
          <ChipGroup<Side>
            label={t("playerprofile.seasons.side")}
            value={side}
            onChange={(v) => {
              setSide(v);
              setAll(false);
            }}
            testId="career-side"
            options={[
              { value: "club", label: t("playerprofile.seasons.club") },
              { value: "national", label: t("playerprofile.seasons.national") },
            ]}
          />
        ) : null
      }
    >
      <Total lines={lines} post={post} whole={side === "club" && years.length === 0} />
      <table className="w-full" data-testid="career-table">
        <caption className="sr-only">{t("playerprofile.seasons.title")}</caption>
        <thead>
          <tr className="text-label text-subtle-foreground">
            <th scope="col" className="w-full py-1 text-left font-medium lg:w-2/5">
              {t("playerprofile.seasons.season")}
            </th>
            {WHOLE[post].map((f) => (
              <th
                key={f}
                scope="col"
                className={cn("py-1 pl-2 text-right font-medium", wideOnly(f, post))}
              >
                <abbr
                  title={t(`playerprofile.seasons.long.${f}`)}
                  className="whitespace-nowrap no-underline"
                >
                  {t(`playerprofile.seasons.col.${f}`)}
                </abbr>
              </th>
            ))}
          </tr>
        </thead>
        {shown.map((line) => (
          <Line key={line.key} line={line} post={post} />
        ))}
      </table>
      {lines.length > shown.length ? (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="tap-y relative min-w-11 text-left text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          data-testid="career-all"
        >
          {t("common.seeAll")}
        </button>
      ) : null}
      {years.length > 0 ? (
        <p className="text-caption text-muted-foreground" data-testid="career-missing">
          {t("playerprofile.seasons.missing", {
            years: new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(years),
          })}
        </p>
      ) : null}
    </Block>
  );
}

/** His seasons, for the tab that shows them; null while they come and if they do not: the rest of Trayectoria is already there. */
export function useCareer(playerId: string): PlayerCareer | null {
  return useQuery(live.playerCareer(playerId)).data?.data ?? null;
}
