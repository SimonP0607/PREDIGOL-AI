import type { Catalog, Locale } from "./catalogs";
import { addCatalog, hasKey, translate, translateOr } from "./index";

type Vars = Parameters<typeof translate>[1];

/**
 * `t`, `translateOr` and `hasKey` for words that travel with their screen (UX-349): the namespaces are added when the module that
 * names them loads and, whatever the order the chunks run in, before the first lookup. A module's text file is one line:
 *
 *   export const { t, translateOr, hasKey } = textsOf({ ai: { es, en } });
 */
export function textsOf(catalogs: Record<string, Record<Locale, Catalog>>) {
  let added = false;
  const add = (): void => {
    if (added) return;
    for (const [namespace, byLocale] of Object.entries(catalogs)) addCatalog(namespace, byLocale);
    added = true;
  };
  add();
  return {
    t: (key: string, vars?: Vars, locale?: Locale): string => {
      add();
      return translate(key, vars, locale);
    },
    translateOr: (key: string, fallback: string, vars?: Vars): string => {
      add();
      return translateOr(key, fallback, vars);
    },
    hasKey: (key: string, locale?: Locale): boolean => {
      add();
      return hasKey(key, locale);
    },
  };
}
