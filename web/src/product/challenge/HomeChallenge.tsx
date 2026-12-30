/**
 * Inicio's line of «El reto del día» (UX-526): today's hidden player until the reader plays it, and how it went after. Nothing on a day
 * without one, and nothing if it could not be read: it is an extra, never a gap.
 */
import { useQuery } from "@tanstack/react-query";
import { PlayerPhoto } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { Challenge } from "@/lib/api/v1/types_challenge";
import { HomeLine } from "@/product/home/HomeLine";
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
    <HomeLine
      to="/reto"
      testId="home-challenge"
      lead={
        c.answer ? (
          <PlayerPhoto src={c.answer.photo_url} name={c.answer.name} size={40} />
        ) : (
          <Hidden size={40} />
        )
      }
      title={title}
      sub={sub}
    />
  );
}

export function HomeChallenge() {
  const query = useQuery({ ...live.challenge, retry: false });
  return query.data?.data ? <HomeChallengeView c={query.data.data} /> : null;
}
