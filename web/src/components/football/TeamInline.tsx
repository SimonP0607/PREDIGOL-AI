/** A side inside a line of text, with its crest before the first word of its name: the two never part at the end of a line. */
import { TeamLogo } from "./Logos";

interface Side {
  name: string;
  logo_url?: string | null | undefined;
}

export function TeamInline({ team, size = 15 }: { team: Side; size?: number }) {
  const [first = "", ...rest] = team.name.split(" ");
  return (
    <>
      <span className="whitespace-nowrap">
        {/* its own box: without a crest the shield stood on the foot of its initials, 4 px under the line of the name */}
        <span
          className="mr-1 inline-block overflow-hidden align-[-0.1875rem] leading-none"
          style={{ width: size, height: size }}
        >
          <TeamLogo src={team.logo_url} name={team.name} size={size} className="flex" />
        </span>
        {first}
      </span>
      {rest.length > 0 ? ` ${rest.join(" ")}` : ""}
    </>
  );
}

/** «Newcastle – Manchester City», each with its crest, on as many lines as it needs. */
export function Versus({ home, away, size }: { home: Side; away: Side; size?: number }) {
  const at = size === undefined ? {} : { size };
  return (
    <>
      <TeamInline team={home} {...at} /> – <TeamInline team={away} {...at} />
    </>
  );
}
