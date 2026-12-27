/**
 * Inicio's line of «El reto del día» (UX-526): today's hidden player until the reader plays it, and how it went after. Nothing on a day
 * without one, and nothing if it could not be read: it is an extra, never a gap.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { PlayerPhoto } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { Challenge } from "@/lib/api/v1/types_challenge";
import { Card } from "@/product/shared/States";
import { whoLine } from "./model";
import { Hidden } from "./pieces";
import { t } from "./text";

function lines(c: Challenge): [string, string] {
  if (c.state === "open")
    return [
      t("challenge.homeLine.title"),
      c.tries_used
        ? t("challenge.tries.left", { count: c.tries - c.tries_used })
        : whoLine({ ...c, country: null }),
    ];
  return [
    c.state === "solved"
      ? t("challenge.won", { count: c.tries_used })
      : t("challenge.wasHim", { name: c.answer?.name ?? "" }),
    c.record.streak > 1
      ? t("challenge.homeLine.streak", { count: c.record.streak })
      : t("challenge.homeLine.tomorrow"),
  ];
}

export function HomeChallengeView({ c }: { c: Challenge }) {
  const [title, sub] = lines(c);
  return (
    <Card as="div" className="overflow-hidden" data-testid="home-challenge">
      <Link
        to="/reto"
        className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        {c.answer ? (
          <PlayerPhoto src={c.answer.photo_url} name={c.answer.name} size={40} />
        ) : (
          <Hidden size={40} />
        )}
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug">{title}</span>
          <span className="block text-caption text-muted-foreground">{sub}</span>
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-primary" />
      </Link>
    </Card>
  );
}

export function HomeChallenge() {
  const query = useQuery({ ...live.challenge, retry: false });
  return query.data?.data ? <HomeChallengeView c={query.data.data} /> : null;
}
