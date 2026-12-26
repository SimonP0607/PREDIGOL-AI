/**
 * The star of a competition in Partidos (UX-508): follows the league or stops following it, in one tap, for a reader's account. As with
 * the star of a team (`FollowStar`), while the reader has chosen no favourites, following a league keeps the suggested ones they
 * already see and adds this one; at the limit (10 leagues) the tap says so and changes nothing. It orders what the reader sees; it never
 * changes a pick, a probability or a price.
 */
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Star } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { CompetitionBadge } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { trackChanges } from "./analytics";
import { beforeOf, bodyOf, changes, choiceOf, hasLeague, limitsOf, toggleLeague } from "./model";

export function LeagueStar({
  league,
  onChange,
}: {
  league: CompetitionBadge;
  /** Just before the change is saved: the page keeps showing what it shows. */
  onChange?: (() => void) | undefined;
}) {
  const auth = useAuth();
  const qc = useQueryClient();
  const reader = auth.user?.role === "USER";
  const favorites = useQuery({ ...live.favorites, enabled: reader });
  const [busy, setBusy] = useState(false);
  const view = favorites.data;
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
