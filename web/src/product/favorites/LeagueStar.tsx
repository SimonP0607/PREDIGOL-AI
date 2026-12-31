/**
 * The star of a competition in Partidos (UX-508), in the directory and, as a whole button, on its own page (UX-511): follows the league or
 * stops following it, in one tap, for a reader's account. As with the star of a team (`FollowStar`), while the reader has chosen no
 * favourites, following a league keeps the suggested ones they already see and adds this one; at the limit (10 leagues) the tap says so
 * and changes nothing. It orders what the reader sees; it never changes a pick, a probability or a price.
 */
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Star } from "lucide-react";
import { toast } from "@/lib/toast";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { CompetitionBadge } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { useHold } from "@/lib/useHold";
import { cn } from "@/lib/utils";
import { SkeletonBlock } from "@/product/shared/States";
import { trackChanges } from "./analytics";
import { beforeOf, bodyOf, changes, choiceOf, hasLeague, limitsOf, toggleLeague } from "./model";

export function LeagueStar({
  league,
  wide = false,
  onChange,
}: {
  league: CompetitionBadge;
  /** A button as wide as the page, with its word («Seguir», «Siguiendo»), as under a club's name. */
  wide?: boolean;
  /** Just before the change is saved: the page keeps showing what it shows. */
  onChange?: (() => void) | undefined;
}) {
  const auth = useAuth();
  const qc = useQueryClient();
  const reader = auth.user?.role === "USER";
  const favorites = useQuery({ ...live.favorites, enabled: reader });
  const [busy, setBusy] = useState(false);
  const view = favorites.data;
  // the button's place is kept until the favourites are known, so that what is under it does not move (UX-488)
  const asking = useHold(wide && reader && favorites.isPending);
  if (asking) return <SkeletonBlock className="h-11 w-full rounded-xl" />;
  if (!reader || !view || !view.personalization) return null;
  const following = !view.suggested && hasLeague(choiceOf(view), league.id);

  async function flip() {
    if (!view || busy) return;
    const before = choiceOf(view);
    const limits = limitsOf(view);
    const has = hasLeague(before, league.id);
    if (!has && before.leagues.length >= limits.leagues) {
      toast(t("onboarding.follow.leagueFull", { max: limits.leagues, name: league.name }));
      return;
    }
    // a suggested league becomes the reader's own as it is
    const next = following || !has ? toggleLeague(before, league, limits) : before;
    setBusy(true);
    onChange?.();
    try {
      const saved = await v1.saveFavorites(bodyOf(next));
      const { added, removed } = changes(beforeOf(view), choiceOf(saved));
      trackChanges({ added, removed });
      qc.setQueryData(live.favorites.queryKey, saved);
      void qc.invalidateQueries({ queryKey: ["v1", "today"] });
      void qc.invalidateQueries({ queryKey: ["me", "personal"] });
      toast(
        t(following ? "onboarding.follow.leagueRemoved" : "onboarding.follow.leagueAdded", {
          name: league.name,
        }),
      );
    } catch {
      toast(t("onboarding.follow.failed"));
    } finally {
      setBusy(false);
    }
  }

  const label = t(following ? "onboarding.follow.leagueRemove" : "onboarding.follow.leagueAdd", {
    name: league.name,
  });
  if (wide)
    return (
      <button
        type="button"
        aria-pressed={following}
        // the word that is seen is in its name (WCAG 2.5.3); what a tap does when it is on, in its title
        aria-label={following ? t("onboarding.follow.leagueOn", { name: league.name }) : label}
        title={label}
        disabled={busy}
        onClick={() => void flip()}
        data-testid="league-star"
        data-league={league.id}
        className={cn(
          "inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl border text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60",
          following
            ? "border-border-strong bg-card text-foreground hover:bg-elevated"
            : "border-primary/60 bg-primary-soft text-primary hover:bg-primary/15",
        )}
      >
        <Star aria-hidden className={cn("h-4 w-4", following && "fill-current text-gold")} />
        {t(following ? "onboarding.follow.following" : "onboarding.follow.follow")}
      </button>
    );
  return (
    <button
      type="button"
      aria-pressed={following}
      aria-label={label}
      title={label}
      disabled={busy}
      onClick={() => void flip()}
      data-testid="league-star"
      data-league={league.id}
      className={cn(
        "flex w-11 shrink-0 items-center justify-center self-stretch transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring disabled:opacity-60",
        following ? "text-gold-strong" : "text-subtle-foreground hover:text-foreground",
      )}
    >
      <Star aria-hidden className={cn("h-[1.125rem] w-[1.125rem]", following && "fill-current")} />
    </button>
  );
}
