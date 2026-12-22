/**
 * The console's words (namespace `admin`): they come with its frame, inside which every page of the console is drawn, and
 * with what a match shows only to the owner - never in a reader's first visit (UX-367; consoleWords.test.ts checks that no
 * reader's screen asks for one). Their English is in english.ts, for who has the product in English.
 */
import es from "@/locales/es/admin.json";
import { CATALOGS } from "@/lib/i18n/catalogs";

/** Called by its name: the package says it has no side effects, and the build leaves out a module imported only for what it does. */
export function addConsoleWords(): void {
  CATALOGS.es["admin"] ??= es;
}

addConsoleWords();
