import { createFileRoute } from "@tanstack/react-router";
import { ProductPage } from "@/admin/ProductPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/product")({
  head: consoleTitled("product"),
  component: ProductPage,
});
