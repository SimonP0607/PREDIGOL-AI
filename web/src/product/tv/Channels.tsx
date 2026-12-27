/** The channels of a match (UX-534), and whether every match of its competition is on them. */
import { Tv } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Where } from "./rights";
import { t } from "./text";

export function Channels({ where, className }: { where: Where; className?: string }) {
  return (
    <span
      className={cn("flex flex-wrap items-center gap-1.5", className)}
      data-testid="tv-channels"
    >
      {where.on.map((c) => (
        <span
          key={c}
          className={cn(
            "whitespace-nowrap rounded-md border px-1.5 py-0.5 text-caption font-semibold",
            where.how === "all"
              ? "border-transparent bg-foreground/10 text-foreground"
              : "border-border text-foreground-soft",
          )}
        >
          {c}
        </span>
      ))}
      {where.how === "all" ? null : (
        <span className="text-caption text-muted-foreground">{t(`tv.${where.how}`)}</span>
      )}
    </span>
  );
}

/** In the header of a match, beside its day and its stadium: «ESPN y Disney+», «ESPN, Disney+, DSports o DGO», «DGO, algunos partidos». */
export function ChannelLine({ where }: { where: Where }) {
  const { on, how } = where;
  const names =
    on.length < 2
      ? on.join("")
      : `${on.slice(0, -1).join(", ")} ${t(how === "split" ? "tv.or" : "tv.and")} ${on.at(-1)}`;
  return (
    <span className="inline-flex min-w-0 items-center gap-1.5" data-testid="match-tv">
      <Tv aria-hidden className="h-3.5 w-3.5 shrink-0 text-subtle-foreground" />
      <span className="min-w-0 break-words">
        <span className="sr-only">{t("tv.in")}: </span>
        {names}
        {how === "part" ? ` · ${t("tv.part")}` : ""}
      </span>
    </span>
  );
}
