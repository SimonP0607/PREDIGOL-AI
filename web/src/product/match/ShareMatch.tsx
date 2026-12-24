/**
 * «Compartir» (PM-14-09; FE-013): the link of the match, for a chat, whose preview is the match's picture. The installed app has no address bar
 * to copy it from. On a phone it opens the system's own sheet; with a mouse it copies the link. The link carries the match and nothing
 * else: not the section the reader was in, nor a pick. Nothing is drawn while FBI_SHARE_CARD is off.
 */
import { useEffect, useState } from "react";
import { Check, Share2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";

/** The system's sheet where a finger holds the screen; a desktop browser that has one opens a window for it. */
function hasSheet(): boolean {
  return (
    typeof navigator.share === "function" && window.matchMedia("(pointer: coarse)").matches === true
  );
}

export function ShareMatch({ id, name }: { id: number; name: string }) {
  const { shareCard } = usePmReaderSwitches();
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const later = setTimeout(() => setCopied(false), 4000);
    return () => clearTimeout(later);
  }, [copied]);
  if (!shareCard) return null;

  async function share() {
    const url = `${window.location.origin}/matches/${id}`;
    try {
      if (hasSheet()) await navigator.share({ title: name, url });
      else {
        await navigator.clipboard.writeText(url);
        setCopied(true);
      }
    } catch {
      // the reader closed the sheet, or the browser gives no clipboard: nothing was shared, and nothing says it was
    }
  }

  return (
    <>
      <span role="status" className="sr-only">
        {copied ? t("match.share.copied") : ""}
      </span>
      <Button
        type="button"
        variant="secondary"
        size="xs"
        onClick={() => void share()}
        aria-label={copied ? t("match.share.copied") : t("match.share.aria")}
        data-testid="match-share"
      >
        {copied ? <Check aria-hidden /> : <Share2 aria-hidden />}
        {copied ? t("match.share.copied") : t("match.share.button")}
      </Button>
    </>
  );
}
