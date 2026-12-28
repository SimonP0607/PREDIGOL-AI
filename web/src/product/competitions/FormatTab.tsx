/**
 * «Formato» (UX-392, lámina I07 · Formato): how a competition is played, phase by phase and with the days of each, what tells level teams
 * apart, what it leads to, what changes and what the competition is. The words come from `formatModel.ts`; here they are only laid out:
 * one column on a phone, and on a desk what is read in order on the left and what is looked up on the right.
 */
import { Award, ExternalLink, Flag, Info, RefreshCw, Scale, Trophy } from "lucide-react";
import { Link } from "@tanstack/react-router";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import type {
  CompetitionFormat,
  FormatSource,
  FormatVia,
} from "@/lib/api/v1/types_competition_format";
import { getLocale } from "@/lib/i18n";
import { formatDateYear } from "@/lib/time";
import { cn } from "@/lib/utils";
import { MARK_CLASS } from "@/product/shared/zoneMarkModel";
import { Block } from "./Block";
import {
  formatBlocks,
  formatNotes,
  formatSummary,
  formatTies,
  otherTables,
  sheetRows,
  type FormatBlock,
  type FormatLine,
  type FormatPlaceLine,
} from "./formatModel";
import { elsewhere, t } from "./text";

const say = (key: string, vars?: Parameters<typeof t>[1]) => t(`competitions.format.${key}`, vars);
const ICON = "h-4 w-4";

function PlaceLines({ places }: { places: readonly FormatPlaceLine[] }) {
  if (places.length === 0) return null;
  return (
    <ul className="mt-0.5 space-y-0.5 text-small">
      {places.map((p) => (
        <li key={p.text} className="flex gap-2">
          <span
            aria-hidden
            className={cn("mt-1 h-3 w-[3px] shrink-0 rounded-full", MARK_CLASS[p.tone])}
          />
          <span className="min-w-0">{p.text}</span>
        </li>
      ))}
    </ul>
  );
}

/** The phases in order, joined by a line; the cup on the one that gives the champion. */
function Phases({ lines }: { lines: readonly FormatLine[] }) {
  return (
    <ol>
      {lines.map((l, i) => (
        <li
          key={`${i}-${l.name}`}
          className="relative pb-4 pl-8 before:absolute before:-bottom-1 before:left-2 before:top-6 before:w-0.5 before:bg-border-strong last:pb-0 last:before:hidden"
        >
          {l.cup ? (
            <span
              aria-hidden
              className="absolute -left-1 -top-0.5 flex h-[26px] w-[26px] items-center justify-center rounded-full bg-gold-soft text-gold"
            >
              <Trophy className={ICON} />
            </span>
          ) : (
            <span
              aria-hidden
              className="absolute left-0 top-0.5 h-[18px] w-[18px] rounded-full border-2 border-primary"
            />
          )}
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-body font-semibold">
            {l.name}
            {l.now ? <StatusBadge tone="brand">{say("when.now")}</StatusBadge> : null}
          </span>
          {l.details.length > 0 ? (
            <span className="block text-small text-muted-foreground">{l.details.join(" · ")}</span>
          ) : null}
          {l.home ? (
            <span className="block text-small text-muted-foreground" data-testid="format-home">
              {l.home}
            </span>
          ) : null}
          {l.when ? (
            <span
              className="numeric block text-small text-muted-foreground"
              data-testid="format-when"
            >
              {l.when}
            </span>
          ) : null}
          <PlaceLines places={l.places} />
        </li>
      ))}
    </ol>
  );
}

function BlockOfPhases({ block, first }: { block: FormatBlock; first: boolean }) {
  return (
    <div
      className={cn(
        "min-w-0 space-y-3",
        // on a phone one goes under the other; wider, they are side by side
        !first && "border-t border-border pt-4 md:border-0 md:pt-0",
      )}
    >
      {block.title ? <h3 className="text-title">{block.title}</h3> : null}
      {block.details.length > 0 ? (
        <p className="!mt-1 text-small text-muted-foreground">{block.details.join(" · ")}</p>
      ) : null}
      {block.lines.length > 0 ? <Phases lines={block.lines} /> : null}
      {block.lines.length === 0 ? <PlaceLines places={block.places} /> : null}
      {block.after.length > 0 ? (
        <div className="space-y-1 text-caption text-muted-foreground">
          {block.after.map((x) => (
            <p key={x}>{x}</p>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function HowItIsPlayed({ data, supercup }: { data: CompetitionFormat; supercup: boolean }) {
  const blocks = formatBlocks(data);
  const notes = formatNotes(data);
  const summary = formatSummary(data, supercup);
  return (
    <Block
      title={say("title")}
      icon={<Flag className={ICON} />}
      className="order-1 md:col-span-2"
      testId="format-phases"
    >
      {blocks.length > 0 ? (
        <div
          className={cn("grid gap-4", blocks.length > 1 && "md:grid-cols-2 md:gap-x-8 md:gap-y-6")}
        >
          {blocks.map((b, i) => (
            <BlockOfPhases key={`${i}-${b.title ?? ""}`} block={b} first={i === 0} />
          ))}
        </div>
      ) : summary ? (
        <div className="space-y-1.5">
          <p className="text-body font-semibold">{summary.title}</p>
          {summary.text ? <p className="text-small text-muted-foreground">{summary.text}</p> : null}
        </div>
      ) : null}
      {notes.length > 0 ? (
        <div className="space-y-1 text-caption text-muted-foreground" data-testid="format-notes">
          {notes.map((n) => (
            <p key={n}>{n}</p>
          ))}
        </div>
      ) : null}
    </Block>
  );
}

function Numbered({ items }: { items: readonly string[] }) {
  return (
    <ol className="space-y-1.5">
      {items.map((x, i) => (
        <li key={x} className="flex items-baseline gap-2.5 text-sm">
          <span
            aria-hidden
            className="numeric w-[18px] shrink-0 text-right text-small font-bold text-muted-foreground"
          >
            {i + 1}
          </span>
          <span className="min-w-0">{x}</span>
        </li>
      ))}
    </ol>
  );
}

function IfLevel({ data }: { data: CompetitionFormat }) {
  return (
    <Block
      title={say("ties.title")}
      icon={<Scale className={ICON} />}
      className="order-2 md:col-start-1 md:row-span-4 md:row-start-2"
      testId="format-ties"
    >
      <div className="space-y-5">
        {formatTies(data).map((o) => (
          <div key={o.title} className="space-y-2.5">
            <h3 className="text-title">{o.title}</h3>
            {o.lists.map((l) => (
              <div key={l.title ?? ""} className="space-y-1.5">
                {l.title ? <p className="text-small text-muted-foreground">{l.title}</p> : null}
                {l.items.length > 0 ? <Numbered items={l.items} /> : null}
                {l.note ? <p className="text-sm">{l.note}</p> : null}
              </div>
            ))}
            {o.notes.map((n) => (
              <p key={n} className="text-caption text-muted-foreground">
                {n}
              </p>
            ))}
          </div>
        ))}
      </div>
    </Block>
  );
}

const VIAS: readonly FormatVia[] = ["winner", "qualification", "promotion", "relegation"];

function WhatItGives({
  data,
  wide,
  className,
}: {
  data: CompetitionFormat;
  /** On a desk it is in the wide column: its rows go side by side. */
  wide: boolean;
  className: string;
}) {
  const note = otherTables(data);
  const rows = VIAS.map((via) => ({ via, to: data.links.filter((l) => l.via === via) })).filter(
    (r) => r.to.length > 0,
  );
  if (rows.length === 0 && !note) return null;
  return (
    <Block
      title={say("links.title")}
      icon={<Award className={ICON} />}
      className={className}
      testId="format-links"
    >
      <dl
        className={cn(
          "divide-y divide-border",
          wide && "lg:grid lg:grid-cols-3 lg:gap-x-6 lg:gap-y-3 lg:divide-y-0",
        )}
      >
        {rows.map((r) => (
          <div key={r.via} className={cn("min-w-0 py-2.5 first:pt-0 last:pb-0", wide && "lg:py-0")}>
            <dt className="text-small text-muted-foreground">{say(`links.${r.via}`)}</dt>
            <dd className="flex flex-wrap gap-x-4 text-body font-semibold">
              {r.to.map(({ competition: c }) =>
                c.id === null ? (
                  <span key={c.name} className="flex min-h-9 items-center">
                    {elsewhere(c.name)}
                  </span>
                ) : (
                  <Link
                    key={c.name}
                    to="/competitions/$competitionId"
                    params={{ competitionId: String(c.id) }}
                    className="flex min-h-11 items-center text-primary hover:underline lg:min-h-9"
                  >
                    {c.name}
                  </Link>
                ),
              )}
            </dd>
          </div>
        ))}
      </dl>
      {note ? <p className="text-caption text-muted-foreground">{note}</p> : null}
    </Block>
  );
}

const siteOf = (url: string) => new URL(url).hostname.replace(/^www\./, "");

function Outside({ url, label }: { url: string; label: string }) {
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex min-h-11 items-center gap-1 text-small font-semibold text-primary hover:underline lg:min-h-9"
    >
      {label}
      <ExternalLink aria-hidden className="h-3.5 w-3.5 shrink-0" />
    </a>
  );
}

/** What changes, one card a season, in the reader's language (UX-553); in Spanish, and saying so, where the sheet has no other. */
function Changes({ data, className }: { data: CompetitionFormat; className: string }) {
  const seasons = [...new Set(data.changes.map((c) => c.season))].sort((a, b) => a - b);
  // the provider opens a season weeks before its first match: what it brings is still to come while its regulation is not read
  const played = data.season ?? data.current_season ?? 0;
  const here = getLocale() === "es";
  return seasons.map((season) => (
    <Block
      key={season}
      title={say(season <= played ? "changes.now" : "changes.next", { season })}
      icon={<RefreshCw className={ICON} />}
      className={className}
      testId="format-changes"
    >
      {data.changes
        .filter((c) => c.season === season)
        .map((c) => (
          <div key={c.text} className="space-y-1">
            {here || c.text_en ? (
              <p className="text-sm">{here ? c.text : c.text_en}</p>
            ) : (
              <p className="text-sm">
                <span lang="es">{c.text}</span>{" "}
                <span className="text-caption text-muted-foreground">
                  {say("changes.inSpanish")}
                </span>
              </p>
            )}
            {!c.official || c.url ? (
              <p className="flex flex-wrap items-center gap-x-2 text-small text-muted-foreground">
                {c.official ? null : say("changes.press")}
                {c.url ? <Outside url={c.url} label={siteOf(c.url)} /> : null}
              </p>
            ) : null}
          </div>
        ))}
    </Block>
  ));
}

/** What the competition is, as its sheet has it: the names it goes by, who runs it, its confederation and its level. */
function Sheet({ data, className }: { data: CompetitionFormat; className: string }) {
  const rows = sheetRows(data);
  if (rows.length === 0) return null;
  return (
    <Block
      title={say("sheet.title")}
      icon={<Info className={ICON} />}
      className={className}
      testId="format-sheet"
    >
      <dl className="divide-y divide-border">
        {rows.map((r) => (
          <div key={r.label} className="min-w-0 py-2 first:pt-0 last:pb-0">
            <dt className="text-small text-muted-foreground">{r.label}</dt>
            <dd className="text-sm font-semibold [overflow-wrap:anywhere]">{r.value}</dd>
          </div>
        ))}
      </dl>
    </Block>
  );
}

const readOn = (day: string) => formatDateYear(`${day}T12:00:00Z`, "UTC");

/** The other documents read: closed until asked for, a cup has a dozen. */
function Documents({ documents }: { documents: readonly FormatSource[] }) {
  if (documents.length === 0) return null;
  return (
    <details className="group" data-testid="format-documents">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1 font-semibold text-primary hover:underline lg:min-h-9 [&::-webkit-details-marker]:hidden">
        {documents.length === 1
          ? say("source.documentsOne")
          : say("source.documents", { count: documents.length })}
      </summary>
      <ul className="space-y-1 pb-1">
        {documents.map((d) => (
          <li key={d.url} className="min-w-0">
            <a
              href={d.url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex min-h-11 items-center font-semibold text-primary [overflow-wrap:anywhere] hover:underline lg:min-h-9"
            >
              {(getLocale() === "es" ? null : d.title_en) ?? d.title ?? siteOf(d.url)}
            </a>
            <span className="-mt-1.5 block lg:-mt-1">
              {[d.publisher, d.read_on ? say("source.readOn", { date: readOn(d.read_on) }) : null]
                .filter(Boolean)
                .join(" · ")}
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}

function Origin({ data, className }: { data: CompetitionFormat; className: string }) {
  const { source, season, current_season: current } = data;
  if (!source) return null;
  const read = source.read_on && season !== null;
  const older = current !== null && season !== null && season < current;
  return (
    <div
      className={cn("px-1 text-small text-muted-foreground", className)}
      data-testid="format-source"
    >
      {read ? (
        <p>
          {say(older ? "source.older" : "source.read", {
            season,
            current: current ?? season,
            date: readOn(source.read_on ?? ""),
          })}
        </p>
      ) : null}
      <Outside url={source.url} label={read ? say("source.open") : siteOf(source.url)} />
      <Documents documents={data.documents} />
    </div>
  );
}

export function FormatTab({
  data,
  supercup = false,
}: {
  data: CompetitionFormat;
  /** A super cup is a single tie, whatever its format says. */
  supercup?: boolean;
}) {
  const ties = formatTies(data).length > 0;
  const beside = ties ? "md:col-start-2" : "";
  const gives = <WhatItGives data={data} wide={ties} className={cn("order-3", beside)} />;
  const changes = <Changes data={data} className={cn("order-4", beside)} />;
  return (
    <div
      className="flex flex-col gap-4 md:grid md:grid-cols-2 md:grid-rows-[auto_auto_auto_auto_1fr] md:items-start lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] lg:grid-rows-1 lg:gap-6"
      data-testid="competition-format"
    >
      <div className="contents lg:flex lg:min-w-0 lg:flex-col lg:gap-6">
        <HowItIsPlayed data={data} supercup={supercup} />
        {ties ? gives : null}
        {changes}
      </div>
      <div className="contents lg:flex lg:min-w-0 lg:flex-col lg:gap-4">
        {ties ? <IfLevel data={data} /> : gives}
        <Sheet data={data} className={cn("order-5", beside)} />
        <Origin data={data} className={cn("order-6", beside)} />
      </div>
    </div>
  );
}
