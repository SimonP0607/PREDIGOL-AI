/** The pages of PrediGol this reader can open, for the search (UX-571). */
import { useMoreItems } from "@/components/layout/useMoreItems";
import { useNavFlags } from "@/components/layout/useNavFlags";
import { pagesOf, type PageHit } from "./pages";

export function usePages(): PageHit[] {
  return pagesOf(useNavFlags(), useMoreItems());
}
