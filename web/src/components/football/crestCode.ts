/**
 * A team's crest without its picture carries a three-letter code, as the canvas draws it (E01, I01, P01: «COL», «UCA»,
 * «PBA»): one word gives its first three letters; several, the first letter of the first and the first two of the last. A youth
 * side has the letters of its country («URU», not «U20»), and a women's side the ones of its club («ARS», not «AFE»: UX-550).
 */
export function crestCode(name: string): string {
  const words = name
    .replace(/\s+(?:sub|u)[\s-]?\d{2}$/i, "")
    .replace(/\s+(?:femenin[oa]|women|w)$/i, "")
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .split(/\s+/)
    .filter((w) => w.length > 0 && !/^(fc|cf|sc|ac|cd|ud|club|de|the|y|and)$/i.test(w));
  const picked = words.length ? words : name.split(/\s+/).filter(Boolean);
  if (picked.length === 0) return "?";
  const code =
    picked.length === 1
      ? picked[0]!.slice(0, 3)
      : `${picked[0]!.slice(0, 1)}${picked[picked.length - 1]!.slice(0, 2)}`;
  return code.toLocaleUpperCase() || "?";
}
