/**
 * The score of a match in a list of one club's, where only the rival is named («en Chelsea»): written as everywhere else, the
 * side of the ground first, with the club's own goals in bold. Two lists wrote the club's goals first and a third did not, so the
 * same win away was «2–0» in one tab of its page and «0–2» in the other (UX-642).
 */

/** «0–2»: the home side's goals first, whoever they belong to. */
export function asPlayed(away: boolean, own: number, rival: number): string {
  return away ? `${rival}–${own}` : `${own}–${rival}`;
}

export function OwnScore({ away, own, rival }: { away: boolean; own: number; rival: number }) {
  const mine = <b className="font-bold">{own}</b>;
  const theirs = <span className="font-medium">{rival}</span>;
  return away ? (
    <>
      {theirs}–{mine}
    </>
  ) : (
    <>
      {mine}–{theirs}
    </>
  );
}
