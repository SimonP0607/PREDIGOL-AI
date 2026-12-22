/**
 * Page-level data provenance, derived - never declared.
 *
 * Every component that renders live data registers "live" while it is
 * mounted; every demo region registers "demo". The console's bar reads the set (PageDataModeBadge.tsx):
 *
 *   only live  -> LIVE DATA
 *   only demo  -> DEMO DATA
 *   both       -> HYBRID
 *
 * Because registration follows what is actually mounted, a page cannot show
 * a demo figure under a LIVE badge by forgetting to update a label.
 */
import { useCallback, useMemo, useRef, useState } from "react";
import {
  RegistryContext,
  SourcesContext,
  useRegisterSource,
  type Registry,
  type Source,
} from "./dataSourcesContext";

export function DataSourcesProvider({ children }: { children: React.ReactNode }) {
  const entries = useRef(new Map<string, Source>());
  const [sources, setSources] = useState<ReadonlySet<Source>>(new Set());
  const publish = useCallback(() => {
    const next = new Set(entries.current.values());
    setSources((prev) =>
      prev.size === next.size && [...prev].every((s) => next.has(s)) ? prev : next,
    );
  }, []);
  const registry = useMemo<Registry>(
    () => ({
      register: (id, s) => {
        entries.current.set(id, s);
        publish();
      },
      unregister: (id) => {
        entries.current.delete(id);
        publish();
      },
    }),
    [publish],
  );
  return (
    <RegistryContext.Provider value={registry}>
      <SourcesContext.Provider value={sources}>{children}</SourcesContext.Provider>
    </RegistryContext.Provider>
  );
}

/** Wraps any subtree that renders the demo adapter. */
export function DemoRegion({ children }: { children: React.ReactNode }) {
  useRegisterSource("demo");
  return <>{children}</>;
}
