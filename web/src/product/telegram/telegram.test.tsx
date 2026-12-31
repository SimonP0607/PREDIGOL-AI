/// <reference types="bun" />
/**
 * «PrediGol en Telegram» in Ayuda (UX-537, UX-605), without a browser: nothing while there is no bot; one button to link it; while the reader is in
 * Telegram, what to tap there and a way back in; linked, since when and the way out, that asks first; stopped, how to come back. It is where they
 * ask and never where a notice goes (UX-594): no switch, and no place counts it as a device. «Pregúntale al bot» opens it in the topic of each page.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { existsSync, readFileSync } from "node:fs";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import type { QueryClient } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { PushState } from "@/lib/api/v1/types_push";
import type { SupportState } from "@/lib/api/v1/types_support";
import type { TelegramState } from "@/lib/api/v1/types_telegram";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { HelpPage } from "@/product/help/HelpPage";
import { arrives } from "@/product/push/usePush";
import { pushState } from "@/product/push/pushFixtures";
import { NotificationsPanel } from "@/product/profile/NotificationsPanel";
import { AskTheBot, BOT_TOPICS, askLink } from "./AskTheBot";
import { TelegramView, WhoAsks, type TelegramBusy } from "./TelegramSection";

setLocale("es");
afterAll(() => setLocale("es"));

const OFF: TelegramState = { bot: "PrediGolBot", linked_at: null, stopped: false };
const LINKED: TelegramState = { ...OFF, linked_at: "2026-12-27T15:00:00Z" };
const LINK = {
  url: "https://t.me/PrediGolBot?start=codigo-de-prueba",
  qr_svg: "data:image/svg+xml;charset=utf-8,%3Csvg%3E%3C/svg%3E",
  expires_at: "2026-12-27T15:10:00Z",
};
const PUSH: PushState = pushState({ devices: [] });

const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const draw = (
  state: TelegramState,
  more: {
    link?: typeof LINK | null;
    busy?: TelegramBusy;
    failure?: string | null;
    identity?: ReactNode;
  } = {},
) =>
  renderToStaticMarkup(
    <TelegramView
      state={state}
      link={more.link ?? null}
      busy={more.busy ?? null}
      failure={more.failure ?? null}
      identity={more.identity ?? null}
      onConnect={() => {}}
      onDisconnect={() => {}}
    />,
  );
const status = (html: string) => /data-status="([a-z]+)"/.exec(html)?.[1];

describe("the reader's Telegram", () => {
  test("while there is no bot nothing of it is drawn", () => {
    expect(draw({ ...LINKED, bot: null })).toBe("");
  });

  test("not linked: what it is for and one button", () => {
    const html = draw(OFF);
    expect(status(html)).toBe("off");
    expect(words(html)).toBe(
      "PrediGol en Telegram Tu ayuda, en un chat: tu cuenta, tu membresía, tus avisos y tus equipos. Y si no basta, te responde una persona. Conectar Telegram",
    );
    expect(html).not.toContain("t.me");
    expect(draw(OFF, { busy: "link" })).toMatch(/disabled=""[^>]*data-testid="telegram-connect"/);
    expect(draw(OFF, { failure: "No se pudo." })).toContain('role="alert"');
  });

  test("the owner says who he is first: in the place of the button, with what arrives in that chat (SEG-043)", () => {
    const form = (needsCode: boolean) => (
      <WhoAsks needsCode={needsCode} busy={false} onSay={() => {}} onCancel={() => {}} />
    );
    const html = draw({ ...OFF, identity: true }, { identity: form(true) });
    expect(status(html)).toBe("off");
    expect(html).not.toContain('data-testid="telegram-connect"');
    expect(words(html)).toContain("Aquí te llegarán las preguntas de tus lectores");
    expect(html).toMatch(/type="password" autoComplete="current-password"/);
    expect(html).toContain('data-testid="telegram-code"');
    expect(html).toMatch(/disabled=""[^>]*data-testid="telegram-identity-confirm"/); // nothing written yet
    expect(draw(OFF, { identity: form(false) })).not.toContain('data-testid="telegram-code"');
    expect(draw(LINKED, { identity: form(true) })).not.toContain("telegram-identity"); // over once it is linked
    expect(draw({ ...OFF, identity: true })).toContain('data-testid="telegram-connect"');
  });

  test("while they are in Telegram: what to tap there, the link again, and what is never asked", () => {
    const html = draw(OFF, { link: LINK });
    expect(status(html)).toBe("waiting");
    expect(words(html)).toContain("En Telegram, toca «Empezar» y vuelve aquí.");
    expect(words(html)).toContain("dura diez minutos. PrediGol nunca te pide tu contraseña");
    expect(html).toMatch(/href="https:\/\/t\.me\/PrediGolBot\?start=codigo-de-prueba"/);
    expect(html).toMatch(/target="_blank" rel="noopener noreferrer"/);
    expect(html).toMatch(
      /<img src="data:image\/svg\+xml[^>]*alt="Código QR para abrir el chat en tu teléfono"/,
    );
  });

  test("linked: since when and the way out, that asks first; no notice is chosen there (UX-594)", () => {
    const html = draw(LINKED, { link: LINK });
    expect(status(html)).toBe("linked");
    expect(words(html)).toContain("Conectado desde el 27 dic 2026.");
    expect(html).not.toContain('role="switch"');
    expect(words(html)).not.toMatch(/avisos/i);
    expect(html).toContain('href="https://t.me/PrediGolBot"');
    expect(html).not.toContain("start="); // the link that was used is over
    expect(html).toMatch(
      /data-testid="telegram-disconnect"[^>]*aria-haspopup="dialog"|aria-haspopup="dialog"[^>]*data-testid="telegram-disconnect"/,
    );
  });

  test("they stopped the bot: how to come back", () => {
    const html = draw({ ...LINKED, stopped: true });
    expect(status(html)).toBe("stopped");
    expect(words(html)).toContain("Ábrelo y toca «Reiniciar».");
  });

  test("PrediGol's group: in it, free to join or for later; and what linking opens, before it (UX-538)", () => {
    const LINK_IN = "https://t.me/+AbCdEf123456";
    const row = (state: TelegramState) =>
      /data-testid="telegram-group" data-state="([a-z_]+)"/.exec(draw(state))?.[1];
    expect(draw(LINKED)).not.toContain("telegram-group");
    const open = draw({ ...LINKED, group: { state: "open", url: LINK_IN } });
    expect(words(open)).toContain(
      "El grupo de PrediGol Para hablar de fútbol con otros miembros: los partidos del día, una votación y el reto. Verán tu nombre de Telegram. Entrar al grupo",
    );
    expect(open).toMatch(
      /href="https:\/\/t\.me\/\+AbCdEf123456" target="_blank" rel="noopener noreferrer" data-testid="telegram-group-open"/,
    );
    const inside = draw({
      ...LINKED,
      group: { state: "in", url: "https://t.me/c/1234567890/5/6" },
    });
    expect(words(inside)).toContain("El grupo de PrediGol Ya estás dentro. Ir al grupo");
    const later = draw({ ...LINKED, group: { state: "members_only", url: null } });
    expect(words(later)).toContain("Es para quienes tienen la membresía activa.");
    expect(later).not.toContain("telegram-group-open"); // no button that would do nothing
    expect(row({ ...LINKED, group: { state: "members_only", url: null } })).toBe("members_only");
    const out = draw({ ...LINKED, group: { state: "put_out", url: null } });
    expect(words(out)).toContain(
      "El grupo de PrediGol Ya no puedes entrar. Si crees que es un error, escríbenos. Abrir Telegram",
    );
    expect(out).not.toContain("telegram-group-open");
    expect(words(draw({ ...OFF, group: { state: "put_out", url: null } }))).not.toContain("grupo");
    const off = draw({ ...OFF, group: { state: "members_only", url: null } });
    expect(words(off)).toContain("También abre la puerta del grupo de PrediGol");
    expect(off).not.toContain('data-testid="telegram-group"');
    expect(
      draw({ ...LINKED, stopped: true, group: { state: "in", url: "https://t.me/c/1/5/6" } }),
    ).not.toContain('data-testid="telegram-group"');
  });

  test("the link lives in the section's memory: never in the cache, the address nor the browser's storage", () => {
    const code = readFileSync(new URL("./TelegramSection.tsx", import.meta.url), "utf8");
    expect(code).not.toMatch(/localStorage|sessionStorage|navigate\(|history\./);
    expect(code).toContain("refetchInterval: link ? ASK_EVERY_MS : false");
  });
});

describe("where it is", () => {
  const seed =
    (telegram: TelegramState | null, push: Partial<PushState>) => (client: QueryClient) => {
      client.setQueryData(live.push.queryKey, { ...PUSH, ...push });
      if (telegram) client.setQueryData(live.telegram.queryKey, telegram);
    };
  const support = (client: QueryClient) =>
    client.setQueryData(live.support.queryKey, {
      enabled: true,
      contact: {
        whatsapp: "573016355952",
        email: null,
        hours: null,
        channels: ["whatsapp"],
        telegram_url: null,
        telegram_bot: "PrediGolBot",
      },
      assistant: false,
      categories: [],
      tickets: [],
      max_text: 2000,
      max_open: 3,
    } satisfies SupportState);

  test("in Ayuda, before the questions, with a place that /help#telegram finds from the first moment (UX-605)", async () => {
    const page = (telegram: TelegramState | null) =>
      renderPage(<HelpPage />, (client) => {
        support(client);
        if (telegram) client.setQueryData(live.telegram.queryKey, telegram);
      });
    const html = await page(OFF);
    const at = (what: string) => html.indexOf(what);
    expect(at('id="telegram"')).toBeGreaterThan(at('data-testid="help-contact"'));
    expect(at('data-testid="telegram-card"')).toBeGreaterThan(at('id="telegram"'));
    expect(at('data-testid="help-faq"')).toBeGreaterThan(at('data-testid="telegram-card"'));
    expect(html.match(/PrediGol en Telegram<\/h2>/g)).toHaveLength(1);
    for (const none of [await page(null), await page({ ...OFF, bot: null })]) {
      expect(none).toContain('id="telegram"');
      expect(none).not.toContain("telegram-card");
    }
  });

  test("not in «Avisos y correos»: there, the way to ask it why they do not arrive", async () => {
    const html = await renderPage(<NotificationsPanel />, seed(OFF, {}));
    const at = (id: string) => html.indexOf(`data-testid="${id}"`);
    expect(html).not.toContain("telegram-card");
    expect(at("ask-the-bot")).toBeGreaterThan(at("push-check"));
    expect(html).toContain('href="https://t.me/PrediGolBot?start=tema-avisos"');
    expect(words(html)).toContain("Pregúntale al bot Te contesta al momento, en Telegram.");
    // also with the notices of the browsers off, and nothing while there is no bot
    const off = await renderPage(
      <NotificationsPanel />,
      seed(OFF, { available: false, public_key: null }),
    );
    expect(off).toContain('data-testid="ask-the-bot"');
    expect(await renderPage(<NotificationsPanel />, seed({ ...OFF, bot: null }, {}))).not.toContain(
      "t.me",
    );
  });

  test("it is not one more device: with it linked and no browser that receives, nothing arrives (UX-594)", async () => {
    expect([arrives(undefined), arrives(PUSH), arrives(pushState())]).toEqual([false, false, true]);
    const html = await renderPage(<NotificationsPanel />, seed(LINKED, {}));
    expect(html).toContain('data-testid="push-no-devices"');
    expect(html).not.toContain('data-testid="push-test"');
  });

  test("each page opens it in its topic, and the bot knows every one", async () => {
    for (const topic of BOT_TOPICS) {
      const html = await renderPage(<AskTheBot topic={topic} />, (client) =>
        client.setQueryData(live.telegram.queryKey, OFF),
      );
      expect(html).toContain(`href="${askLink("PrediGolBot", topic)}" target="_blank"`);
      // what Telegram lets a link carry
      expect(askLink("PrediGolBot", topic).split("start=")[1]).toMatch(/^[A-Za-z0-9_-]{1,64}$/);
    }
    const bot = new URL("../../../../backend/src/fbi/api/bot/menu.py", import.meta.url);
    if (!existsSync(bot)) return; // the web without its backend beside it
    const topics = /TOPICS: Final = \{([^}]+)\}/.exec(readFileSync(bot, "utf8"))?.[1] ?? "";
    expect([...topics.matchAll(/"([a-z]+)": "/g)].map((m) => m[1]).sort()).toEqual(
      [...BOT_TOPICS].sort(),
    );
  });
});
