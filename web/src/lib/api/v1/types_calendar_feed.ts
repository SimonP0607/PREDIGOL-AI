/**
 * The reader's calendar of the teams they follow (plan PM, PM-14-06; BE-084): GET, POST and DELETE /me/calendar-feed. The secret of
 * the link is in the answer of the POST and nowhere else.
 */
export interface CalendarFeedStatus {
  active: boolean;
  created_at: string | null;
  /** When a calendar last read the link (noted at most once an hour); null while none has. */
  last_read_at: string | null;
  /** How many followed teams the calendar carries. */
  teams: number;
}

export interface CalendarFeedMade {
  /** The secret link's path on PrediGol's own origin, shown this once. */
  path: string;
  status: CalendarFeedStatus;
}
