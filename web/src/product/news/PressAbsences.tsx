/**
 * Who else may be missing, according to the press, under the match's list of absences in Alineaciones (plan UX, A10; section 25: «A10
 * añade las bajas con su fuente»): what the outlets say about who will not play or is in doubt - confirmed, probable or contradicted,
 * never a rumour -, each line with its status in words, its source and its standing, and the way to the whole card in Noticias.
 *
 * Only who is not in that list (UX-505): the same ten players came twice, one list under the other. Nothing when there is none, when
 * the news cannot be read or when the owner turned them off: the line-ups stand on their own.
 */
import { Newspaper } from "lucide-react";
import { fold } from "@/lib/fold";
import { t } from "@/lib/i18n";
import type { Absence } from "@/lib/api/v1/types_center";
import type { NewsItem } from "@/lib/api/v1/types_news";
import { Block } from "@/product/match/ui";
import type { MatchCtx } from "@/product/match/context";
import { whole } from "@/product/shared/whole";
import { StatusChip } from "./NewsCard";
import { headline, levelHelp, pressAbsences, sourceLine } from "./news";
import { useNews } from "./useNews";

/** «Viktor Lund» of the press and «V. Lund» of the list: the same side, the same surname and the same first letter. */
export function samePlayer(a: string, b: string): boolean {
  const parts = (name: string) => fold(name).split(/\s+/).filter(Boolean);
  const [x, y] = [parts(a), parts(b)];
  if (x.length === 0 || y.length === 0 || x.at(-1) !== y.at(-1)) return false;
  return x.length === 1 || y.length === 1 || x[0]?.[0] === y[0]?.[0];
}

export function PressAbsencesView({
  items,
  listed = [],
  onMore,
}: {
  items: NewsItem[];
  /** The match's own list of absences, above. */
  listed?: readonly Pick<Absence, "side" | "player">[];
  onMore: () => void;
}) {
  const said = pressAbsences(items).filter(
    (i) =>
      !listed.some(
        (a) => i.player && a.player && a.side === i.team?.side && samePlayer(i.player, a.player),
      ),
  );
  if (!said.length) return null;
  return (
    <Block title={t("match.news.press.title")} icon={<Newspaper />}>
      <div data-testid="press-absences" className="space-y-2">
        <p className="text-caption leading-snug text-subtle-foreground">
          {t("match.news.press.note")}
        </p>
        <ul className="divide-y divide-border/60">
          {said.map((item) => {
            const source = item.claims[0]?.sources[0];
            return (
              <li
                key={item.id}
                className="space-y-1 py-2"
                data-testid="press-absence"
                data-status={item.status}
              >
                <div className="flex flex-wrap items-center gap-1.5">
                  <StatusChip status={item.status} help={levelHelp(item)} />
                  <span className="min-w-0 break-words text-sm font-medium">
                    {whole(headline(item))}
                  </span>
                </div>
                {source ? (
                  <p className="text-caption text-muted-foreground">
                    {t("match.news.source")} {sourceLine(source)}
                  </p>
                ) : null}
              </li>
            );
          })}
        </ul>
        <button
          type="button"
          onClick={onMore}
          data-testid="press-absences-more"
          className="tap-y relative text-caption font-semibold text-primary underline-offset-2 hover:underline"
        >
          {t("match.news.press.more")}
        </button>
      </div>
    </Block>
  );
}

export function PressAbsences({ ctx }: { ctx: MatchCtx }) {
  const load = useNews(ctx.fixtureId);
  if (load.status !== "success" || load.envelope.status !== "ok" || !load.envelope.data)
    return null;
  const absences = ctx.center.data?.absences;
  return (
    <PressAbsencesView
      items={load.envelope.data.items}
      listed={absences?.status === "ok" ? absences.data : []}
      onMore={() => ctx.goTo("news")}
    />
  );
}
