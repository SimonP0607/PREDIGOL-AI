import { createFileRoute } from "@tanstack/react-router";
import { ParlayLabPage } from "@/admin/parlaylab/ParlayLabPage";

const DESCRIPTION =
  "Intelligence's parlay laboratory: the combinations it registers, how they settle and how well calibrated their joint probability is. Internal and in shadow.";

export const Route = createFileRoute("/admin/parlays")({
  head: () => ({
    meta: [
      { title: "Parlays · PrediGol Admin" },
      { name: "description", content: DESCRIPTION },
      { property: "og:title", content: "Parlays · PrediGol Admin" },
      { property: "og:description", content: DESCRIPTION },
    ],
  }),
  component: ParlayLabPage,
});
