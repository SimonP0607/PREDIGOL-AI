/**
 * A team in a league table: its crest and its name, and a tap on them opens its page (UX-530). Where the reader already is - the club's own
 * page - and while there are no pages to open (FBI_PROFILES), only the name. A national side too: `/teams/…` knows it is one.
 */
import type { ComponentProps } from "react";
import { Link } from "@tanstack/react-router";
import { TeamName } from "@/components/football/Logos";
import { useProfilesOpen } from "@/lib/auth/AuthProvider";

export function TableTeam({
  id,
  here = false,
  ...team
}: ComponentProps<typeof TeamName> & {
  id: number;
  /** Only its name: the page the reader is on is this team's, or the table is there to be read. */
  here?: boolean;
}) {
  const pages = useProfilesOpen();
  if (!pages || here) return <TeamName {...team} />;
  return (
    // the row keeps its height at a desk (the link takes the cell's own room); under a finger it grows to 44 px
    <Link
      to="/teams/$teamId"
      params={{ teamId: String(id) }}
      data-testid="table-team"
      className="-my-1 flex min-w-0 items-center rounded-sm py-1 hover:text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:py-3.5"
    >
      <TeamName {...team} />
    </Link>
  );
}
