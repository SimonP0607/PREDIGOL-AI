/**
 * «Compartir» (PM-14-09; FE-013): the link of the match, for a chat, whose preview is the match's picture. The installed app has no address bar
 * to copy it from. On a phone it opens the system's own sheet; with a mouse, or where the sheet does not open, it copies the link, and says the
 * link when it cannot be copied. The link carries the match and nothing else: not the section the reader was in, nor a pick. Nothing is
 * drawn while FBI_SHARE_CARD is off.
 */
import { useEffect, useState } from "react";
import { Check, Share2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { hasSheet, inSheet } from "@/lib/share/sheet";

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
    if (hasSheet() && (await inSheet({ title: name, url }))) return;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      toast.error(t("match.share.failed", { link: url.replace(/^https?:\/\//, "") }));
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
        {/* under 310 px (a phone with large letters) the words do not fit beside «Partidos» and the «?»: the mark says it */}
        <span className="max-[309px]:sr-only">
          {copied ? t("match.share.copied") : t("match.share.button")}
        </span>
      </Button>
    </>
  );
}
