import { createFileRoute } from "@tanstack/react-router";
import { DataTruthPage } from "@/admin/DataTruthPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/data-truth")({
  head: consoleTitled("dataTruth"),
  component: DataTruthPage,
});
