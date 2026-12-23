/**
 * The hour of a list's narrow column. With the 12-hour clock «10:00 am» is wider than the column and was drawn over the crest beside it:
 * its half of the day goes under it, small, where the sheet P01 writes what goes with the hour (UX-419).
 */
import { formatTime } from "@/lib/time";

export function Hour({ at }: { at: string }) {
  const [hour, half] = formatTime(at).split("\u00a0");
  return (
    <>
      {hour}
      {half ? (
        <>
          {" "}
          <span className="block text-micro font-medium leading-tight">{half}</span>
        </>
      ) : null}
    </>
  );
}
