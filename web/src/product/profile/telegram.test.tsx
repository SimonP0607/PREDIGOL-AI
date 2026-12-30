/// <reference types="bun" />
/**
 * «Telegram» in Perfil > Avisos y correos (UX-537), without a browser: nothing while there is no bot; one button to link it; while the reader is in
 * Telegram, what to tap there and a way back in; linked, since when, its one switch and the way out, that asks first; stopped, how to come back. And
 * the places that ask whether a notice can arrive - the bells, the offer, «Avisos» - count it as one more device.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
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
import { PicksBellView } from "@/product/push/PicksBell";
import { NotificationsPanel } from "./NotificationsPanel";
import { TelegramView, WhoAsks, type TelegramBusy } from "./TelegramSection";

setLocale("es");
afterAll(() => setLocale("es"));

const OFF: TelegramState = { bot: "PrediGolBot", linked_at: null, notices: true, stopped: false };
const LINKED: TelegramState = { ...OFF, linked_at: "2026-12-27T15:00:00Z" };
const LINK = {
  url: "https://t.me/PrediGolBot?start=codigo-de-prueba",
  qr_svg: "data:image/svg+xml;charset=utf-8,%3Csvg%3E%3C/svg%3E",
  expires_at: "2026-12-27T15:10:00Z",
};
const PUSH: PushState = {
  available: true,
  public_key: "BPublicKey",
  devices: [],
  categories: { result: true, picks: true, lineup: true, digest: true, account: true },
  quiet_start: "22:00",
  quiet_end: "08:00",
  daily_cap: 3,
};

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
      onNotices={() => {}}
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
      "Telegram Recibe ahí tus avisos y pregunta lo que quieras: te contesta al momento y, si no basta, una persona. Conectar Telegram",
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

  test("linked: since when, its switch and the way out, that asks first", () => {
    const html = draw(LINKED, { link: LINK });
    expect(status(html)).toBe("linked");
    expect(words(html)).toContain("Conectado desde el 27 dic 2026.");
    expect(html).toMatch(/role="switch" aria-checked="true"/);
    expect(words(html)).toContain("Recibir mis avisos en Telegram");
    expect(html).toContain('href="https://t.me/PrediGolBot"');
    expect(html).not.toContain("start="); // the link that was used is over
    expect(html).toMatch(
      /data-testid="telegram-disconnect"[^>]*aria-haspopup="dialog"|aria-haspopup="dialog"[^>]*data-testid="telegram-disconnect"/,
    );
    expect(draw({ ...LINKED, notices: false })).toMatch(/role="switch" aria-checked="false"/);
  });

  test("they stopped the bot: how to come back, and no switch that would do nothing", () => {
    const html = draw({ ...LINKED, stopped: true });
    expect(status(html)).toBe("stopped");
    expect(words(html)).toContain("Ábrelo y toca «Reiniciar».");
    expect(html).not.toContain('role="switch"');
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

  test("in «Avisos y correos», after this device and before what PrediGol tells", async () => {
    const html = await renderPage(<NotificationsPanel />, seed(OFF, {}));
    const at = (id: string) => html.indexOf(`data-testid="${id}"`);
    expect(at("push-here")).toBeGreaterThan(0);
    expect(at("telegram-card")).toBeGreaterThan(at("push-here"));
    expect(at("push-category-result")).toBeGreaterThan(at("telegram-card"));
    expect(await renderPage(<NotificationsPanel />, seed({ ...OFF, bot: null }, {}))).not.toContain(
      "telegram",
    );
  });

  test("it does not wait for the notices of the browsers, that may be off", async () => {
    const html = await renderPage(
      <NotificationsPanel />,
      seed(OFF, { available: false, public_key: null }),
    );
    expect(html).toContain('data-testid="telegram-card"');
    expect(html).not.toContain("push-section");
  });

  test("a test notice is offered to who receives only there", async () => {
    expect(await renderPage(<NotificationsPanel />, seed(LINKED, { telegram: true }))).toContain(
      'data-testid="push-test"',
    );
    expect(await renderPage(<NotificationsPanel />, seed(OFF, {}))).not.toContain(
      'data-testid="push-test"',
    );
  });

  test("the bells count it as one more device, and say where it arrives", () => {
    expect([arrives(undefined), arrives(PUSH), arrives({ ...PUSH, telegram: true })]).toEqual([
      false,
      false,
      true,
    ]);
    const facts = {
      on: false,
      receives: true,
      inbox: true,
      busy: false,
      note: null,
      quiet: { from: "22:00", to: "08:00" },
      onSave: () => {},
      onRemove: () => {},
    };
    const html = renderToStaticMarkup(<PicksBellView {...facts} here="needs_install" telegram />);
    expect(words(html)).toContain("Te llega a Telegram.");
    expect(html).not.toContain("picks-bell-cannot");
  });

  test("the help offers the bot first, and only when there is one", async () => {
    const support = (telegram_bot: string | null) => (client: QueryClient) =>
      client.setQueryData(live.support.queryKey, {
        enabled: true,
        contact: {
          whatsapp: "573016355952",
          email: null,
          hours: null,
          channels: ["whatsapp"],
          telegram_url: null,
          telegram_bot,
        },
        assistant: false,
        categories: [],
        tickets: [],
        max_text: 2000,
        max_open: 3,
      } satisfies SupportState);
    const html = await renderPage(<HelpPage />, support("PrediGolBot"));
    expect(html).toContain('href="https://t.me/PrediGolBot"');
    expect(html.indexOf("help-channel-bot")).toBeLessThan(html.indexOf("help-channel-whatsapp"));
    expect(words(html)).toContain("Respuestas al momento y, si no basta, una persona");
    expect(await renderPage(<HelpPage />, support(null))).not.toContain("t.me");
  });
});
