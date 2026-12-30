/**
 * The reader's chat with PrediGol's bot in Telegram (UX-537). Mirrors backend/src/fbi/api/contracts/telegram.py. Nothing of their Telegram ever comes:
 * not the chat, their name nor their number.
 */
import type { Iso } from "./types";

/**
 * PrediGol's group in Telegram (UX-538): whether the reader is in it, may join it, it is for later (`members_only`: no active membership yet) or the
 * owner put them out of it (`put_out`, UX-564).
 */
export interface TelegramGroup {
  state: "in" | "open" | "members_only" | "put_out";
  /** Where the button goes: the group for who is in it, the link that asks to join for who may. */
  url: string | null;
}

export interface TelegramState {
  /** The bot's user name; null while there is no bot: nothing about Telegram is offered then. */
  bot: string | null;
  /** Since when their chat is linked; null when it is not. */
  linked_at: Iso | null;
  /** The notices of their devices go to the chat too. */
  notices: boolean;
  /** They stopped the bot in Telegram: nothing arrives until they open it again. */
  stopped: boolean;
  /** Null (or absent, before the group existed) while there is none. */
  group?: TelegramGroup | null;
  /** The owner's account: linking asks for his password and code first (SEG-043), because the readers' questions arrive in that chat. */
  identity?: boolean;
}

/** Who asks, once more: only while `identity` is true. */
export interface TelegramLinkIn {
  password: string;
  code: string | null;
}

/** https://t.me/<bot>?start=<code>: works once, for ten minutes, and is given only here. */
export interface TelegramLink {
  url: string;
  /** The same link as a QR code, drawn by the server: for who reads on a computer and has Telegram on the phone. */
  qr_svg: string;
  expires_at: Iso;
}
