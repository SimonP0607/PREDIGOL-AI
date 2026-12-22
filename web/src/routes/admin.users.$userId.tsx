import { createFileRoute } from "@tanstack/react-router";
import { UserFile } from "@/admin/UserFile";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/users/$userId")({
  head: consoleTitled("users"),
  component: Page,
});

function Page() {
  const { userId } = Route.useParams();
  const id = Number(userId);
  return Number.isInteger(id) && id > 0 ? <UserFile userId={id} /> : null;
}
