/**
 * The page of a club, a player or a competition that is not there (a wrong link, one we no longer have): what happened, as the title
 * of the page, and the way to its list (UX-441). A match that is not there has had both since the first day (match/MatchPage).
 */
import { Link } from "@tanstack/react-router";
import { ChevronLeft, SearchX } from "lucide-react";
import { BACK_LINK } from "@/components/layout/nav";
import { Card, EmptyState } from "./States";

export function MissingPage({
  title,
  to,
  list,
}: {
  title: string;
  to: "/teams" | "/competitions";
  /** Where the link goes, by its name: «Equipos». */
  list: string;
}) {
  return (
    <div className="space-y-4" data-testid="missing-page">
      <Link to={to} className={BACK_LINK}>
        <ChevronLeft aria-hidden className="h-5 w-5" />
        {list}
      </Link>
      <Card className="p-4">
        <EmptyState page icon={<SearchX aria-hidden className="h-5 w-5" />} title={title} />
      </Card>
    </div>
  );
}
