import { LifeBuoy } from "lucide-react";
import { useTranslation } from "react-i18next";

import UserTicketDetailDialog from "@/apps/user/features/contact/components/UserTicketDetailDialog";
import type { SupportTicket } from "@/apps/user/features/contact/types";
import EmptyState from "@/shared/components/feedback/EmptyState";
import LoadingBlock from "@/shared/components/feedback/LoadingBlock";
import Badge from "@/shared/components/ui/Badge";
import { fieldClassName } from "@/shared/components/ui/Input";
import Pagination from "@/shared/components/ui/Pagination";
import { cn } from "@/shared/lib/cn";
import {
	getTicketPriorityVariant,
	getTicketStatusVariant,
} from "@/shared/lib/ticketBadges";

interface UserTicketsListProps {
	tickets: SupportTicket[];
	isPending: boolean;
	statusFilter: string;
	setStatusFilter: (status: string) => void;
	page: number;
	pages: number;
	onPageChange: (page: number) => void;
}

export default function UserTicketsList({
	tickets,
	isPending,
	statusFilter,
	setStatusFilter,
	page,
	pages,
	onPageChange,
}: UserTicketsListProps) {
	const { t } = useTranslation("common");

	return (
		<div className="flex flex-col gap-4 rounded-lg border border-border bg-background p-5">
			<div className="flex flex-wrap items-center justify-between gap-3">
				<div>
					<h3 className="text-base font-semibold text-primary-text">
						{t("contact.support.myTicketsTitle")}
					</h3>
					<p className="mt-0.5 text-sm text-text-muted">
						{t("contact.support.myTicketsSubtitle")}
					</p>
				</div>

				<select
					value={statusFilter}
					onChange={(e) => setStatusFilter(e.target.value)}
					aria-label={t("contact.support.filterStatus")}
					className={cn(fieldClassName, "w-44 border-border max-sm:w-full")}>
					<option value="">{t("contact.support.allStatuses")}</option>
					<option value="open">{t("contact.support.statuses.open")}</option>
					<option value="in_progress">
						{t("contact.support.statuses.in_progress")}
					</option>
					<option value="answered">
						{t("contact.support.statuses.answered")}
					</option>
					<option value="closed">{t("contact.support.statuses.closed")}</option>
				</select>
			</div>

			{isPending ? (
				<LoadingBlock />
			) : tickets.length === 0 ? (
				<EmptyState
					icon={LifeBuoy}
					message={t("contact.support.empty")}
					className="py-10"
				/>
			) : (
				<div className="flex flex-col gap-3">
					{tickets.map((ticket) => (
						<div
							key={ticket.ticket_id}
							className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface/30 p-4 transition-colors hover:border-accent-hover">
							<div className="flex min-w-0 flex-1 flex-col gap-1.5">
								<div className="flex flex-wrap items-center gap-2">
									<span className="font-mono text-xs font-semibold text-accent">
										{ticket.ticket_code}
									</span>
									<Badge variant={getTicketStatusVariant(ticket.status)}>
										{t(`contact.support.statuses.${ticket.status}`)}
									</Badge>
									<Badge variant={getTicketPriorityVariant(ticket.priority)}>
										{t(`contact.support.priorities.${ticket.priority}`)}
									</Badge>
									<Badge variant="default">
										{t(`contact.support.categories.${ticket.category}`)}
									</Badge>
								</div>
								<p className="truncate font-semibold text-primary-text">
									{ticket.subject}
								</p>
								<p className="text-xs text-text-muted">
									{t("contact.support.messagesCount", {
										count: ticket.messages_count,
									})}{" "}
									• {new Date(ticket.updated_at).toLocaleString()}
								</p>
							</div>

							<UserTicketDetailDialog ticket={ticket} />
						</div>
					))}
				</div>
			)}

			{pages > 1 ? (
				<Pagination page={page} pages={pages} onChange={onPageChange} />
			) : null}
		</div>
	);
}
