/**
 * The star beside a team in a match's header (plan UX, A13: «estrella para seguir a un equipo»): follows the team or stops
 * following it, in one tap, for a reader's account. While the reader has chosen no favourites, following a team keeps the
 * suggested ones they already saw on Inicio and adds the team - nothing they had disappears. At the limit (20 teams) the
 * tap says so and changes nothing. It orders Inicio; it never changes a pick, a probability or a price.
 */
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Star } from "lucide-react";
import { toast } from "@/lib/toast";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { TeamBadge } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { useHold } from "@/lib/useHold";
import { cn } from "@/lib/utils";
import { usePushMoment } from "@/product/push/moments";
import { SkeletonBlock } from "@/product/shared/States";
import { trackChanges } from "./analytics";
import { beforeOf, bodyOf, changes, choiceOf, hasTeam, limitsOf, toggleTeam } from "./model";

export function FollowStar({
  team,
  playsNext = null,
  wide = false,
  labels,
}: {
  team: TeamBadge;
  /** When it plays next, if the page knows it: what «Listo: te avisamos» says to who turns the notices on. */
  playsNext?: string | null | undefined;
  /** Lámina 11: a full-width button with its word («Seguir» / «Siguiendo») under the club's name. */
  wide?: boolean;
  labels?: { follow: string; following: string } | undefined;
}) {
  const auth = useAuth();
  const qc = useQueryClient();
  const reader = auth.user?.role === "USER";
  const favorites = useQuery({ ...live.favorites, enabled: reader });
  const [busy, setBusy] = useState(false);
  const pushMoment = usePushMoment();
  const view = favorites.data;
  // the star is drawn once the favourites are known: until then its place is kept, so the match under it does not move (UX-488)
  const asking = useHold(reader && favorites.isPending);
  if (asking)
    return <SkeletonBlock className={wide ? "h-11 w-full rounded-xl" : "h-8 w-8 rounded-full"} />;
  if (!reader || !view || !view.personalization) return null;
  const following = !view.suggested && hasTeam(choiceOf(view), team.id);

  async function flip() {
    if (!view || busy) return;
    const before = choiceOf(view);
    const limits = limitsOf(view);
    if (!following && before.teams.length >= limits.teams && !hasTeam(before, team.id)) {
      toast(t("onboarding.follow.full", { max: limits.teams, team: team.name }));
      return;
    }
    const next = following || !hasTeam(before, team.id) ? toggleTeam(before, team, limits) : before; // a suggested team made the reader's own as it is
    setBusy(true);
    try {
      const saved = await v1.saveFavorites(bodyOf(next));
      const { added, removed } = changes(beforeOf(view), choiceOf(saved));
      trackChanges({ added, removed });
      qc.setQueryData(live.favorites.queryKey, saved);
      void qc.invalidateQueries({ queryKey: ["v1", "today"] });
      void qc.invalidateQueries({ queryKey: ["me", "personal"] });
      void qc.invalidateQueries({ queryKey: live.push.queryKey }); // what they hear of each team
      toast(
        t(following ? "onboarding.follow.removed" : "onboarding.follow.added", { team: team.name }),
      );
      // Plan UX, B7: following a team is a moment to offer its notices (never on opening)
      if (!following) pushMoment({ reason: "follow", team: team.name, next: playsNext });
    } catch {
      toast(t("onboarding.follow.failed"));
    } finally {
      setBusy(false);
    }
  }

  const label = t(following ? "onboarding.follow.remove" : "onboarding.follow.add", {
    team: team.name,
  });
  if (wide)
    return (
      <button
        type="button"
        aria-pressed={following}
        // the word that is seen is in its name (WCAG 2.5.3); what a tap does when it is on, in its title
        aria-label={following ? t("onboarding.follow.on", { team: team.name }) : label}
        title={label}
        disabled={busy}
        onClick={() => void flip()}
        data-testid="follow-star"
        data-team={team.id}
        className={cn(
          "inline-flex h-11 w-full items-center justify-center gap-2 rounded-xl border text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60",
          following
            ? "border-border-strong bg-card text-foreground hover:bg-elevated"
            : "border-primary/60 bg-primary-soft text-primary hover:bg-primary/15",
        )}
      >
        <Star aria-hidden className={cn("h-4 w-4", following && "fill-current text-gold")} />
        {following ? (labels?.following ?? label) : (labels?.follow ?? label)}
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
      data-testid="follow-star"
      data-team={team.id}
      className={cn(
        "tap relative inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60",
        following
          ? "border-gold/60 bg-gold-soft text-gold-strong"
          : "border-border-strong bg-card text-muted-foreground hover:text-foreground",
      )}
    >
      <Star aria-hidden className={cn("h-4 w-4", following && "fill-current")} />
    </button>
  );
}
