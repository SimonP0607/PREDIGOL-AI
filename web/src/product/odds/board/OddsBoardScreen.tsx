/** Cuotas on the API and on the URL: the route's search is the page's state, and every choice writes it back. */
import { useCallback, useMemo } from "react";
import { useNavigate, useSearch } from "@tanstack/react-router";
import { useAuth } from "@/lib/auth/AuthProvider";
import { API_ODDS_DATA } from "../data/apiData";
import type { OddsData } from "../data/model";
import { validateOddsSearch } from "../oddsSearch";
import { OddsBoard, type StateChange } from "./OddsBoard";
import { parseOddsSearch, serializeOddsState, type OddsState } from "./state";

/** A choice: the page stays where it is, without the screens' cross-fade. */
const IN_PLACE = { resetScroll: false, viewTransition: false } as const;

export function OddsBoardScreen({
  data = API_ODDS_DATA,
  guide = true,
  now,
}: {
  data?: OddsData;
  /** The screen's guide; off in the tests, which have no guides or session. */
  guide?: boolean;
  /** A fixed clock (tests). */
  now?: number;
}) {
  const search = useSearch({ strict: false }) as Record<string, unknown>;
  const navigate = useNavigate();
  const state = useMemo(() => parseOddsSearch(search), [search]);
  const sources = useAuth().user?.odds_status === true;
  const onStateChange = useCallback(
    (next: OddsState, how?: StateChange) => {
      void navigate({
        to: "/odds",
        search: validateOddsSearch(serializeOddsState(next)),
        replace: how?.replace === true,
        ...IN_PLACE,
      });
    },
    [navigate],
  );
  return (
    <OddsBoard
      data={data}
      state={state}
      onStateChange={onStateChange}
      guide={guide}
      sources={sources}
      {...(now === undefined ? {} : { now })}
    />
  );
}
