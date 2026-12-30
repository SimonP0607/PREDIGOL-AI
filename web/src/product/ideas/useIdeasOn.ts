/** Whether the picks of a match's reading are looked at here (C-19, UX-581): the owner's, in his evaluation view, and with odds in sight. */
import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";

export function useIdeasOn(): boolean {
  const auth = useAuth();
  const noPrices = useNoPrices();
  return auth.showAdmin && auth.shadowPreview && !noPrices;
}
