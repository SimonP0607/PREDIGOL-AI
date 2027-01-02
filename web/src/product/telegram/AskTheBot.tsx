/**
 * «Pregúntale al bot» (UX-605): from a page of PrediGol to its bot in Telegram, which opens in what that page is about - the reader's payment
 * from «Membresía», the notices that do not arrive from «Avisos y correos» -. Nothing while there is no bot.
 */
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Send } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { Card } from "@/product/shared/States";
import { t } from "./telegramText";

/** What the bot can be opened in: its own names (backend/src/fbi/api/bot/menu.py, TOPICS), which a test holds equal. */
export const BOT_TOPICS = [
  "cuenta",
  "membresia",
  "pago",
  "partidos",
  "picks",
  "cuotas",
  "aprender",
  "avisos",
  "juegos",
  "falla",
  "cuidarme",
  "persona",
  "pasos",
] as const;
export type BotTopic = (typeof BOT_TOPICS)[number];

/** The address that opens the bot in a topic; what follows `start=` is what Telegram hands to it. */
export const askLink = (bot: string, topic: BotTopic) => `https://t.me/${bot}?start=tema-${topic}`;

export function AskTheBot({ topic }: { topic: BotTopic }) {
  const bot = useQuery(live.telegram).data?.bot;
  if (!bot) return null;
  return (
    <Card as="div" className="overflow-hidden p-0">
      <a
        href={askLink(bot, topic)}
        target="_blank"
        rel="noopener noreferrer"
        data-testid="ask-the-bot"
        className="flex min-h-14 items-center gap-3 px-4 py-2.5 hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <Send aria-hidden className="h-5 w-5 shrink-0 text-info" />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold">{t("telegram.ask")}</span>
          <span className="block text-xs text-muted-foreground">{t("telegram.askHelp")}</span>
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
      </a>
    </Card>
  );
}
