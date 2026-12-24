/** One of the API's fixed sentences in the reader's language (UX-426); the one that has no English is marked as Spanish. */
import { apiSentence } from "./apiSentence";

export function ApiText({ said }: { said: string }) {
  if (!said) return null;
  const { text, lang } = apiSentence(said);
  return lang ? <span lang={lang}>{text}</span> : <>{text}</>;
}
