/** What is inside is of a women's side, of its match or of its league: a text about its players is said in the feminine (`ofWomen`, UX-551). */
import { createContext, useContext, type ReactNode } from "react";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

const Women = createContext(false);

/** `side`: the name of the side the page is about; of a match, either of the two. A league's page says it itself (`women`). */
export function OfSide({
  side,
  women = womenSide(side),
  children,
}: {
  side?: string | null | undefined;
  women?: boolean;
  children: ReactNode;
}) {
  return <Women.Provider value={women}>{children}</Women.Provider>;
}

export function useOfWomen(): (text: string) => string {
  const women = useContext(Women);
  return (text) => ofWomen(text, women);
}
