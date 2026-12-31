// UX-620: what draws the notices comes after the page. One asked for before it is here is not lost, and none is drawn out of its time.
import { afterEach, describe, expect, setSystemTime, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { drawnBy, toast, whenWanted, type Drawer } from "./toast";

/** A drawer that writes down what it is told, in order. */
function drawer() {
  const said: string[] = [];
  const who: Drawer = {
    show: (kind, text, options) => void said.push(`${kind}:${text}:${String(options.id)}`),
    dismiss: (id) => void said.push(`dismiss:${id === undefined ? "all" : String(id)}`),
  };
  return { said, who };
}

let leave: (() => void) | null = null;
afterEach(() => {
  leave?.();
  leave = null;
  toast.dismiss();
  setSystemTime();
});

describe("a notice before its drawer is on the screen", () => {
  test("asks for it, and is drawn when it comes, in order and with the name it was given", () => {
    let wanted = 0;
    const stop = whenWanted(() => void wanted++);
    const first = toast.success("Guardado");
    const second = toast("Quitado", { duration: 5000 });
    toast.error("No se pudo", { id: "mine" });
    expect(wanted).toBe(3);
    const { said, who } = drawer();
    leave = drawnBy(who);
    expect(said).toEqual([
      `success:Guardado:${first}`,
      `message:Quitado:${second}`,
      "error:No se pudo:mine",
    ]);
    toast("Otro", { id: 7 });
    expect(said.at(-1)).toBe("message:Otro:7");
    expect(wanted).toBe(3);
    stop();
  });

  test("taken back before that, it is never drawn", () => {
    const undo = toast("Quitado · Deshacer");
    const other = toast("Guardado");
    toast.dismiss(undo);
    const { said, who } = drawer();
    leave = drawnBy(who);
    expect(said).toEqual([`message:Guardado:${other}`]);
    toast.dismiss(other);
    toast.dismiss();
    expect(said.slice(1)).toEqual([`dismiss:${other}`, "dismiss:all"]);
  });

  test("one of a while ago, from a page with nowhere to say it, is over", () => {
    setSystemTime(new Date("2026-12-31T10:00:00Z"));
    toast("Al portapapeles");
    setSystemTime(new Date("2026-12-31T10:00:06Z"));
    const now = toast("Guardado");
    const { said, who } = drawer();
    leave = drawnBy(who);
    expect(said).toEqual([`message:Guardado:${now}`]);
  });

  test("the drawer gone, the next one waits again", () => {
    const a = drawer();
    drawnBy(a.who)();
    const id = toast("Guardado");
    expect(a.said).toEqual([]);
    const b = drawer();
    leave = drawnBy(b.who);
    expect(b.said).toEqual([`message:Guardado:${id}`]);
  });
});

test("only the drawer names its library: from anywhere else it would come with the first visit again", () => {
  const src = join(import.meta.dir, "..");
  const named = readdirSync(src, { recursive: true, encoding: "utf8" })
    .filter((f) => /\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f))
    .filter((f) => /^import (?!type\b).*from "sonner";$/m.test(readFileSync(join(src, f), "utf8")));
  expect(named.map((f) => f.replaceAll("\\", "/"))).toEqual(["components/ui/sonner.tsx"]);
});
