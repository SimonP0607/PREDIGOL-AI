/**
 * A text as it is looked for, lower case and without accents: «Bogotá», «BOGOTA» and «bogota» are the same word. The minus of a
 * figure («Local −0,25») is the hyphen a keyboard has.
 */
export function fold(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").replace(/−/g, "-").toLowerCase();
}

/** Whether a text holds every word that was typed, in any order and with or without accents; nothing typed, every text does. */
export function holds(text: string, typed: string): boolean {
  const hay = fold(text);
  return fold(typed)
    .split(/\s+/)
    .every((word) => hay.includes(word));
}
