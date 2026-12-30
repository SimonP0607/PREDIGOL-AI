/// <reference types="bun" />
/** The search asks the server for a name and for nothing that somebody the game is hurting writes in it (UX-591). */
import { expect, test } from "bun:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { useReaderSearch } from "./useReaderSearch";

function Asks({ term }: { term: string }) {
  const { pending, hits, error } = useReaderSearch(term);
  return <>{pending ? "asks" : `${hits?.length} ${error}`}</>;
}

const said = (term: string) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <Asks term={term} />
    </QueryClientProvider>,
  );

test("a name is asked for; «me quiero mo…», «no puedo más» and «soy ludópata» are not, and leave nothing waiting", () => {
  expect(["nacional", "pape matar", "arsenal femenino"].map(said)).toEqual([
    "asks",
    "asks",
    "asks",
  ]);
  expect(["me quiero mo", "no puedo más", "soy ludópata"].map(said)).toEqual([
    "0 false",
    "0 false",
    "0 false",
  ]);
});
