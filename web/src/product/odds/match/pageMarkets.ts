/**
 * The three markets of láminas C02/C04, with the line each reads and its word in the page's choice (`oddspage.market.*`: «1X2», «Goles
 * 2,5», «Ambos marcan»); the page and the explorer's rows share it.
 */
export const PAGE_MARKETS: ReadonlyArray<{
  key: string;
  line: string | null;
  word: "result" | "goals" | "btts";
}> = [
  { key: "result.1x2", line: null, word: "result" },
  { key: "goals.total", line: "2.5", word: "goals" },
  { key: "goals.btts", line: null, word: "btts" },
];
