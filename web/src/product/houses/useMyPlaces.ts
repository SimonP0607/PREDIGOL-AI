/**
 * The reader's houses and markets (UX-568). `on`: the page can speak of them - FBI_MY_BOOKS on, no «Solo fútbol», and their favourites read, so an
 * invitation to choose never shows for a moment to who already chose -; `mine`: theirs, null while they chose none.
 */
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { useNoPrices, useUxFixSwitches } from "@/lib/auth/AuthProvider";
import { placesOf, type Places } from "./places";

export interface MyPlaces {
  on: boolean;
  mine: Places | null;
}
export const NO_PLACES: MyPlaces = { on: false, mine: null };

export function useMyPlaces(): MyPlaces {
  const { myBooks } = useUxFixSwitches();
  const noPrices = useNoPrices();
  const can = myBooks && !noPrices;
  const favorites = useQuery({ ...live.favorites, enabled: can });
  const view = can ? favorites.data : undefined;
  return useMemo(() => (view ? { on: true, mine: placesOf(view) } : NO_PLACES), [view]);
}
