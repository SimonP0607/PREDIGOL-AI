/** The two forms of the calendar's link (PM-14-06, FE-012): the address to paste and the one a phone opens with its calendar. */
export function linksOf(
  path: string,
  at: { origin: string; host: string },
): { https: string; webcal: string } {
  return { https: `${at.origin}${path}`, webcal: `webcal://${at.host}${path}` };
}
