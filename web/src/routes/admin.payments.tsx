import { createFileRoute } from "@tanstack/react-router";
import { PaymentQueuePage } from "@/admin/PaymentQueuePage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/payments")({
  head: consoleTitled("payments"),
  component: PaymentQueuePage,
});
