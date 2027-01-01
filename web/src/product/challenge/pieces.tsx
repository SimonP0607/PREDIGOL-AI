/** The pieces of «El reto del día» (UX-526) that the page and Inicio's line share. */
import { useEffect, useState } from "react";
import { Check, Share2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { hasSheet, inSheet } from "@/lib/share/sheet";
import type { Challenge } from "@/lib/api/v1/types_challenge";
import { cn } from "@/lib/utils";
import { CHALLENGE_PATH, marks, shareText } from "./model";
import { t } from "./text";

/** Somebody, and nobody yet: a head and shoulders with a question mark. */
export function Hidden({ size, className }: { size: number; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "relative grid shrink-0 place-items-center overflow-hidden rounded-full bg-elevated text-border-strong",
        className,
      )}
      style={{ width: size, height: size }}
    >
      <svg viewBox="0 0 64 64" width={size} height={size} fill="currentColor">
        <circle cx="32" cy="24" r="12" />
        <path d="M8 64c2-18 12-25 24-25s22 7 24 25z" />
      </svg>
      <span
        className="absolute font-display font-extrabold text-primary"
        style={{ fontSize: size * 0.42 }}
      >
        ?
      </span>
    </span>
  );
}

/** The five tries: red the misses, green the right one. The sentence beside them says the same. */
export function Marks({ c, className }: { c: Challenge; className?: string }) {
  return (
    <span
      role="img"
      aria-label={t("challenge.tries.marks", { used: c.tries_used, of: c.tries })}
      className={cn("inline-flex gap-1.5", className)}
      data-testid="challenge-marks"
    >
      {marks(c).map((m, i) => (
        <span
          key={i}
          data-mark={m}
          className={cn(
            "h-5 w-5 rounded-md",
            m === "hit" ? "bg-primary" : m === "miss" ? "bg-negative/60" : "bg-border",
          )}
        />
      ))}
    </span>
  );
}

/** On a phone the system's own sheet; with a mouse, or where it does not open, the text and the link are copied (as `ShareMatch`). */
export function ShareChallenge({ c }: { c: Challenge }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const later = setTimeout(() => setCopied(false), 4000);
    return () => clearTimeout(later);
  }, [copied]);

  async function share() {
    const url = `${window.location.origin}${CHALLENGE_PATH}`;
    const text = shareText(c);
    if (hasSheet() && (await inSheet({ text, url }))) return;
    try {
      await navigator.clipboard.writeText(`${text} ${url}`);
      setCopied(true);
    } catch {
      toast.error(t("challenge.share.failed", { link: url.replace(/^https?:\/\//, "") }));
    }
  }

  return (
    <>
      <span role="status" className="sr-only">
        {copied ? t("challenge.share.copied") : ""}
      </span>
      <Button
        type="button"
        onClick={() => void share()}
        className="min-w-0 flex-1"
        data-testid="challenge-share"
      >
        {copied ? <Check aria-hidden /> : <Share2 aria-hidden />}
        {copied ? t("challenge.share.copied") : t("challenge.share.button")}
      </Button>
    </>
  );
}
