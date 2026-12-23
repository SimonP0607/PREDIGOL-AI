/** The tie a match is a leg of, under the score in the header: the aggregate and, once it is over, who went through. */
import { cn } from "@/lib/utils";
import { UNDER_SCORE, type TieView } from "./tie";

export function TieLines({ view }: { view: TieView }) {
  if (!view.score && !view.outcome) return null;
  // «Campeón: Once Caldas · en penaltis» is wider than the column on a phone: how it was won goes whole to the next line
  const [who, ...how] = (view.outcome ?? "").split(" · ");
  return (
    <div className="mt-1.5 flex flex-col items-center gap-0.5 text-center" data-testid="match-tie">
      {view.score ? (
        <span
          className="numeric text-caption font-semibold text-foreground"
          data-testid="tie-score"
        >
          {view.score}
        </span>
      ) : null}
      {view.outcome ? (
        <span className={cn(UNDER_SCORE, "break-words")} data-testid="tie-outcome">
          {who}
          {how.length ? (
            <>
              {" "}
              <span className="inline-block">· {how.join(" · ")}</span>
            </>
          ) : null}
        </span>
      ) : null}
    </div>
  );
}
