import { createFileRoute } from "@tanstack/react-router";
import { poolHead, poolShare } from "@/lib/share/poolShare";
import { InvitePage } from "@/product/pools/InvitePage";

/** «La polla» (UX-563): the link of a group, public (`isInvitePath`). */
export const Route = createFileRoute("/polla/i/$code")({
  // what a chat shows under the link, for whoever asks without a session (UX-632); null for a reader, and in the browser
  loader: () => poolShare(),
  head: poolHead,
  component: InvitePage,
});
