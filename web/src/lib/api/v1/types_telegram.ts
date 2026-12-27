/**
 * The reader's chat with PrediGol's bot in Telegram (UX-537). Mirrors backend/src/fbi/api/contracts/telegram.py. Nothing of their Telegram ever comes:
 * not the chat, their name nor their number.
 */
import type { Iso } from "./types";

export interface TelegramState {
  /** The bot's user name; null while there is no bot: nothing about Telegram is offered then. */
  bot: string | null;
  /** Since when their chat is linked; null when it is not. */
  linked_at: Iso | null;
  /** The notices of their devices go to the chat too. */
  notices: boolean;
  /** They stopped the bot in Telegram: nothing arrives until they open it again. */
  stopped: boolean;
}

/** https://t.me/<bot>?start=<code>: works once, for ten minutes, and is given only here. */
export interface TelegramLink {
  url: string;
  /** The same link as a QR code, drawn by the server: for who reads on a computer and has Telegram on the phone. */
  qr_svg: string;
  expires_at: Iso;
}
