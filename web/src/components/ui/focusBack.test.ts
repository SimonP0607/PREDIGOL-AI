/** A dialog with no trigger of its own gives the focus back to whoever had it (UX-442). */
import { describe, expect, test } from "bun:test";
import { focusKeeper } from "./focusBack";

const button = (isConnected = true) => {
  const calls: unknown[] = [];
  return { isConnected, calls, focus: (o?: unknown) => void calls.push(o) };
};
const closing = (defaultPrevented = false) => {
  const event = { defaultPrevented, preventDefault: () => void (event.defaultPrevented = true) };
  return event;
};

describe("the focus when a dialog closes", () => {
  test("goes back to the button that opened it, without moving the page", () => {
    const b = button();
    const keeper = focusKeeper(() => b);
    keeper.opened();
    const event = closing();
    keeper.closed(event);
    expect(b.calls).toEqual([{ preventScroll: true }]);
    expect(event.defaultPrevented).toBe(true);
  });

  test("closed by one of its links, the reader starts at the top of the new page (UX-453)", () => {
    const b = button();
    let page = "/matches";
    const keeper = focusKeeper(
      () => b,
      () => page,
    );
    keeper.opened();
    page = "/news";
    const event = closing();
    keeper.closed(event);
    expect(b.calls).toEqual([]);
    expect(event.defaultPrevented).toBe(true);

    keeper.opened();
    keeper.closed(closing());
    expect(b.calls).toHaveLength(1);
  });

  test("a dialog that already sent it somewhere is left alone", () => {
    const b = button();
    const keeper = focusKeeper(() => b);
    keeper.opened();
    keeper.closed(closing(true));
    expect(b.calls).toEqual([]);
  });

  test("with nobody to give it to, the dialog does what it did", () => {
    const gone = button(false);
    const event = closing();
    const keeper = focusKeeper(() => gone);
    keeper.opened();
    keeper.closed(event);
    expect(gone.calls).toEqual([]);
    expect(event.defaultPrevented).toBe(false);

    const none = closing();
    const page = focusKeeper(() => null);
    page.opened();
    page.closed(none);
    expect(none.defaultPrevented).toBe(false);
  });
});
