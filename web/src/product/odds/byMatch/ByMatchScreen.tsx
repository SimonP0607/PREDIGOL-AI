/** Cuotas «Por partido» on the API (UX-141): the view by match over the explorer's own data layer. Its own chunk. */
import type { ReactNode } from "react";
import { API_EXPLORER_DATA } from "../explorer/apiData";
import type { DayKey } from "../explorer/model";
import { ByMatchView } from "./ByMatchView";

export function ByMatchScreen({
  modeSwitch,
  statusChip,
  day,
  onDay,
}: {
  modeSwitch?: ReactNode;
  /** «Precios al día…» beside the title (sheets C01/C06). */
  statusChip?: ReactNode;
  /** The day of the URL (`h`), and how a choice writes it back (AP-C01). */
  day?: DayKey;
  onDay?: (day: DayKey) => void;
}) {
  return (
    <ByMatchView
      data={API_EXPLORER_DATA}
      modeSwitch={modeSwitch}
      {...(statusChip ? { statusChip } : {})}
      {...(day ? { day } : {})}
      {...(onDay ? { onDay } : {})}
    />
  );
}
