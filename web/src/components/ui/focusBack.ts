/**
 * Who gets the focus back when a dialog closes (UX-442). Radix gives it to the dialog's own trigger, and to nobody when there is none:
 * «Mi parlay», the movement of a price, the assistant or a report open from a button that lives elsewhere, and whoever moves with the
 * keyboard went back to the top of the page after closing one (WCAG 2.4.3). So a dialog remembers who had the focus when it opened.
 */
import { useRef } from "react";

interface Holder {
  isConnected: boolean;
  focus: (options?: FocusOptions) => void;
}

/** `active`: who has the focus now; null for the page itself (a tap on an iPhone focuses nothing). */
export function focusKeeper(active: () => Holder | null) {
  let opener: Holder | null = null;
  return {
    opened() {
      opener = active();
    },
    closed(event: Pick<Event, "defaultPrevented" | "preventDefault">) {
      // the dialog that says where the focus goes, or whose button is no longer there, keeps its own way
      if (event.defaultPrevented || !opener?.isConnected) return;
      event.preventDefault();
      opener.focus({ preventScroll: true });
    },
  };
}

interface AutoFocus {
  onOpenAutoFocus?: ((event: Event) => void) | undefined;
  onCloseAutoFocus?: ((event: Event) => void) | undefined;
}

export function useFocusBack({ onOpenAutoFocus, onCloseAutoFocus }: AutoFocus) {
  const keeper = useRef<ReturnType<typeof focusKeeper> | null>(null);
  keeper.current ??= focusKeeper(() => {
    const now = document.activeElement;
    return now instanceof HTMLElement && now !== document.body ? now : null;
  });
  return {
    onOpenAutoFocus: (event: Event) => {
      keeper.current?.opened();
      onOpenAutoFocus?.(event);
    },
    onCloseAutoFocus: (event: Event) => {
      onCloseAutoFocus?.(event);
      keeper.current?.closed(event);
    },
  };
}
