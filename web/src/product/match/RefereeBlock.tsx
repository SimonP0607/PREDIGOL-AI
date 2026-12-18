/**
 * «Árbitro designado» in Resumen before kick-off (plan PM, PM-08-02; BE-122; lámina I03; UX-330): the referee the provider has
 * named, how many matches he refereed in the last 400 days, and up to three figures of those matches - cards per match, matches
 * with a red card, matches with a penalty - each with its 95 % interval, its sample and his league's figure. The rule of the
 * contract is always under the block. Only his public professional performance: no figure crosses a referee with a team.
 *
 * Drawn only while FBI_REFEREE_BLOCK is on (`/auth/me` → `referee_block`; the route answers 404 while it is off) and only what the
 * API marks `visible`: with nothing to show (no referee named, a name not placed yet, no figure graded B or better) there is no block.
 */
import { useQuery } from "@tanstack/react-query";
import { UserRound } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import type { RefereeBlockOut } from "@/lib/api/v1/types_referees";
import { localInt } from "@/lib/i18n/format";
import { useBoxWidth } from "@/lib/useBoxWidth";
import { countryFromEnglish } from "@/product/matches/country";
import type { MatchCtx } from "./context";
import { figureNumber, leagueSide, refereeToShow, type ShownFigure } from "./refereeFigures";
import { t } from "./refereeBlockText";
import { Block } from "./ui";

const LEFT = 8;
/** The width a figure's chart is drawn at before its box is measured: a phone's card. */
const PHONE = 326;
const SIDE_KEY = {
  inside: "refereeblock.leagueInside",
  above: "refereeblock.leagueAbove",
  below: "refereeblock.leagueBelow",
} as const;

function at(v: number, max: number, right: number): number {
  return LEFT + (Math.min(Math.max(v, 0), max) / max) * (right - LEFT);
}

/** One figure; its chart is drawn at the width of its box (`w`), so it keeps its height and its 12 px words at any width. */
function FigureRow({ f, w }: { f: ShownFigure; w: number }) {
  const kind = f.figure.kind;
  const name = t(`refereeblock.fig.${f.figure.key}`);
  const value = figureNumber(kind, f.value);
  const low = figureNumber(kind, f.low);
  const high = figureNumber(kind, f.high);
  const league = f.league === null ? null : figureNumber(kind, f.league);
  const side = leagueSide(f);
  const right = w - LEFT;
  const x = at(f.value, f.max, right);
  const x0 = at(f.low, f.max, right);
  const x1 = at(f.high, f.max, right);
  const xl = f.league === null ? null : at(f.league, f.max, right);
  const aria =
    t("refereeblock.aria", { figure: name, value, low, high }) +
    (league ? t("refereeblock.ariaLeague", { league }) : "");
  return (
    <li className="space-y-1.5" data-testid="referee-figure" data-key={f.figure.key}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <span className="flex flex-wrap items-center gap-2">
          <span className="font-semibold">{name}</span>
          {f.figure.state === "muestra_corta" ? (
            <span
              className="rounded-full border border-border px-2 py-0.5 text-caption text-muted-foreground"
              data-testid="referee-short-sample"
            >
              {t("refereeblock.shortSample")}
            </span>
          ) : null}
        </span>
        <span className="numeric font-display text-lg font-semibold">{value}</span>
      </div>
      <svg
        viewBox={`0 0 ${w} 34`}
        width="100%"
        height="34"
        role="img"
        aria-label={aria}
        className="block"
      >
        <line x1={LEFT} y1="14" x2={right} y2="14" className="stroke-border" strokeWidth="2" />
        <rect
          x={x0}
          y="9"
          width={Math.max(x1 - x0, 2)}
          height="10"
          rx="5"
          className="fill-info/30 stroke-info"
          strokeWidth="1.5"
        />
        {xl === null ? null : (
          <path
            d={`M${xl} 4 L${xl + 6} 14 L${xl} 24 L${xl - 6} 14 Z`}
            className="fill-none stroke-muted-foreground"
            strokeWidth="2"
          />
        )}
        <circle cx={x} cy="14" r="6" className="fill-foreground" />
        <text x={LEFT} y="32" className="fill-muted-foreground text-[12px]">
          {figureNumber(kind, 0)}
        </text>
        <text x={right} y="32" textAnchor="end" className="fill-muted-foreground text-[12px]">
          {figureNumber(kind, f.max)}
        </text>
      </svg>
      <p className="text-caption text-muted-foreground">
        {t("refereeblock.interval", { low, high })}
        {side && league ? ` · ${t(SIDE_KEY[side], { league })}` : ""}
      </p>
      <p className="text-caption text-subtle-foreground">
        {t(`refereeblock.figHint.${f.figure.key}`)}{" "}
        {t("refereeblock.sample", { count: f.figure.n })}
        {f.figure.league.n > 0
          ? ` · ${t("refereeblock.leagueSample", { n: localInt(f.figure.league.n) })}`
          : ""}
      </p>
    </li>
  );
}

function Legend() {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-caption text-muted-foreground" aria-hidden>
      <li className="flex items-center gap-1.5">
        <span className="h-3 w-3 rounded-full bg-foreground" />
        {t("refereeblock.legend.referee")}
      </li>
      <li className="flex items-center gap-1.5">
        <span className="h-2.5 w-5 rounded-full border border-info bg-info/30" />
        {t("refereeblock.legend.interval")}
      </li>
      <li className="flex items-center gap-1.5">
        <span className="h-2.5 w-2.5 rotate-45 border-2 border-muted-foreground" />
        {t("refereeblock.legend.league")}
      </li>
    </ul>
  );
}

/** The block itself, from an answer the API already gave (also what the tests draw). */
export function RefereeView({
  block,
  figures,
}: {
  block: RefereeBlockOut;
  figures: ShownFigure[];
}) {
  const country = countryFromEnglish(block.referee?.country);
  const [box, w] = useBoxWidth<HTMLUListElement>(PHONE);
  return (
    <Block
      title={t("refereeblock.title")}
      icon={<UserRound aria-hidden className="h-4 w-4" />}
      bodyClassName="space-y-4"
    >
      <div data-testid="referee-block" className="space-y-4">
        <div className="space-y-0.5">
          <p className="font-display text-base font-semibold" data-testid="referee-name">
            {block.referee?.name}
          </p>
          <p className="text-caption text-muted-foreground">
            {[t("refereeblock.role"), country].filter(Boolean).join(" · ")}
          </p>
          <p className="text-sm text-muted-foreground">
            {t("refereeblock.matches", { count: block.matches })}
          </p>
        </div>
        <ul ref={box} className="space-y-4">
          {figures.map((f) => (
            <FigureRow key={f.figure.key} f={f} w={w} />
          ))}
        </ul>
        <Legend />
        <p className="text-caption text-muted-foreground" data-testid="referee-rule">
          {block.rule}
        </p>
      </div>
    </Block>
  );
}

export function RefereeBlock({ ctx }: { ctx: MatchCtx }) {
  const { refereeBlock } = usePmReaderSwitches();
  const q = useQuery({ ...live.matchReferee(ctx.fixtureId), enabled: refereeBlock });
  if (!refereeBlock) return null;
  const shown = refereeToShow(q.data);
  return shown ? <RefereeView block={shown.block} figures={shown.figures} /> : null;
}
