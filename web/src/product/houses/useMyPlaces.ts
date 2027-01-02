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
  /** They are being read: what the page says of them has its room kept, so that nothing under it moves when it comes (UX-656). */
  waiting?: boolean;
}
export const NO_PLACES: MyPlaces = { on: false, mine: null };
const READING: MyPlaces = { ...NO_PLACES, waiting: true };

export function useMyPlaces(): MyPlaces {
  const { myBooks } = useUxFixSwitches();
  const noPrices = useNoPrices();
  const can = myBooks && !noPrices;
  const favorites = useQuery({ ...live.favorites, enabled: can });
  const view = can ? favorites.data : undefined;
  const none = can && favorites.isPending ? READING : NO_PLACES;
  return useMemo(() => (view ? { on: true, mine: placesOf(view) } : none), [view, none]);
}
