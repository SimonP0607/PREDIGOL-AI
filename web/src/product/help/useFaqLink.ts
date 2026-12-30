import { useTransparencyOpen } from "@/product/transparency/useTransparencyOpen";
import { FAQ_LINKS, type FaqId } from "./faq";

/** The page that does what an answer describes, if there is one the reader can open: the one of how PrediGol is doing may not be public. */
export function useFaqLink(id: FaqId): { to: string; label: string } | undefined {
  const transparency = useTransparencyOpen();
  const link = FAQ_LINKS[id];
  return link?.to === "/transparency" && !transparency ? undefined : link;
}
