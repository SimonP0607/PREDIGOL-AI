/** Where the notices of `lib/toast.ts` are drawn. Its code comes when the page is at rest, or with the first of them (UX-620). */
import { useEffect, useState } from "react";
import { onDemand, whenIdle } from "@/lib/onDemand";
import { whenWanted } from "@/lib/toast";

const Toaster = onDemand(() => import("@/components/ui/sonner").then((m) => m.Toaster), null);

export function Notices({ atOnce }: { atOnce: number }) {
  const [on, setOn] = useState(false);
  useEffect(() => {
    if (on) return;
    const start = () => setOn(true);
    const calm = whenIdle(start);
    const stop = whenWanted(start);
    return () => {
      calm();
      stop();
    };
  }, [on]);
  return on ? <Toaster theme="dark" position="top-center" visibleToasts={atOnce} /> : null;
}
