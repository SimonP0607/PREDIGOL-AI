/** The first time the reader uses the Tab key, and never before: what only a keyboard needs is downloaded then (lib/focusClear.ts). */
export function onFirstTab(run: () => void): () => void {
  const pressed = (e: KeyboardEvent) => {
    if (e.key !== "Tab") return;
    leave();
    run();
  };
  const leave = () => document.removeEventListener("keydown", pressed, true);
  document.addEventListener("keydown", pressed, true);
  return leave;
}
