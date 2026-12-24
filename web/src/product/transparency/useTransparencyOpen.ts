import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";

/**
 * Whether «Cómo le va a PrediGol» is open to this account (readers, once the owner opens it; the owner always). It is the record of the
 * picks: closed while the reader is in «solo fútbol» or a pause (PM-14-07), and so is every link to it.
 */
export function useTransparencyOpen(): boolean {
  const auth = useAuth();
  const noPrices = useNoPrices();
  return (Boolean(auth.user?.transparency) || auth.showAdmin) && !noPrices;
}
