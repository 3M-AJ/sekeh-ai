import { LifeBuoy } from "lucide-react";
import { useTranslation } from "react-i18next";

import AdminTicketDetailDialog from "@/apps/admin/features/tickets/components/AdminTicketDetailDialog";
import { useTicketsPage } from "@/apps/admin/features/tickets/hooks/useTicketsPage";
import EmptyState from "@/shared/components/feedback/EmptyState";
import AdminTable from "@/shared/components/layout/AdminTable";
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import Input, { fieldClassName } from "@/shared/components/ui/Input";
import Pagination from "@/shared/components/ui/Pagination";
import { cn } from "@/shared/lib/cn";
import {
	getTicketPriorityVariant,
	getTicketStatusVariant,
} from "@/shared/lib/ticketBadges";

export default function AdminTicketsPage() {
	const { t } = useTranslation("common");
	const {
		search,
		status,
		priority,
		category,
		setPage,
		setSearch,
		setStatus,
		setPriority,
		setCategory,
		data,
		tickets,
		countsByStatus,
		isPending,
	} = useTicketsPage();

	const STATUS_TABS = ["", "open", "in_progress", "answered", "closed"] as const;

	return (
		<Section
			className="overflow-hidden"
			title={
				<PageTitle
					icon={LifeBuoy}
					title={t("admin.tickets.title")}
					desc={t("admin.tickets.description")}
				/>
			}
			header={
				<>
					<Input
						value={search}
						onChange={(e) => setSearch(e.target.value)}
						placeholder={t("admin.tickets.searchPlaceholder")}
						className="w-56 max-md:w-full"
					/>
					<select
						value={priority}
						onChange={(e) => setPriority(e.target.value)}
						className={cn(fieldClassName, "w-36 border-border max-md:w-full")}>
						<option value="">{t("admin.tickets.allPriorities")}</option>
						<option value="low">{t("admin.tickets.priorities.low")}</option>
						<option value="normal">{t("admin.tickets.priorities.normal")}</option>
						<option value="high">{t("admin.tickets.priorities.high")}</option>
						<option value="urgent">{t("admin.tickets.priorities.urgent")}</option>
					</select>
					<select
						value={category}
						onChange={(e) => setCategory(e.target.value)}
						className={cn(fieldClassName, "w-36 border-border max-md:w-full")}>
						<option value="">{t("admin.tickets.allCategories")}</option>
						<option value="general">{t("admin.tickets.categories.general")}</option>
						<option value="technical">{t("admin.tickets.categories.technical")}</option>
						<option value="billing">{t("admin.tickets.categories.billing")}</option>
						<option value="account">{t("admin.tickets.categories.account")}</option>
						<option value="bug">{t("admin.tickets.categories.bug")}</option>
						<option value="suggestion">{t("admin.tickets.categories.suggestion")}</option>
					</select>
				</>
			}>
			<div className="flex flex-wrap gap-2">
				{STATUS_TABS.map((tab) => {
					const active = status === tab;
					const count =
						tab === ""
							? Object.values(countsByStatus).reduce((a, b) => a + b, 0)
							: countsByStatus[tab] ?? 0;
					return (
						<Button
							key={tab || "all"}
							size="sm"
							variant={active ? "default" : "outline"}
							onClick={() => setStatus(tab)}>
							<span>
								{tab === ""
									? t("admin.tickets.allStatuses")
									: t(`admin.tickets.statuses.${tab}`)}
							</span>
							<span className="rounded-full bg-background/20 px-1.5 text-xs">
								{count}
							</span>
						</Button>
					);
				})}
			</div>

			<AdminTable
				isPending={isPending}
				columns={7}
				hideOnMobile={[2, 4, 5]}
				headers={
					<>
						<th className="p-3 text-end font-semibold">
							{t("admin.tickets.columnCode")}
						</th>
						<th className="p-3 text-end font-semibold">
							{t("admin.tickets.columnSubject")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.tickets.columnUser")}
						</th>
						<th className="p-3 text-end font-semibold">
							{t("admin.tickets.statusLabel")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.tickets.priorityLabel")}
						</th>
						<th className="p-3 text-end font-semibold max-md:hidden">
							{t("admin.tickets.columnUpdated")}
						</th>
						<th className="p-3 text-end font-semibold" />
					</>
				}
				empty={
					!isPending && tickets.length === 0 ? (
						<tr>
							<td colSpan={7}>
								<EmptyState
									message={t("admin.tickets.empty")}
									icon={LifeBuoy}
									className="py-12"
								/>
							</td>
						</tr>
					) : null
				}>
				{tickets.map((ticket) => (
					<tr
						key={ticket.ticket_id}
						className="border-t border-border transition-colors duration-150 hover:bg-surface/50">
						<td className="p-3 font-mono text-xs font-semibold text-accent">
							{ticket.ticket_code}
						</td>
						<td className="p-3">
							<div className="flex flex-col">
								<span className="font-medium text-primary-text">
									{ticket.subject}
								</span>
								<span className="text-xs text-text-muted">
									{t(`admin.tickets.categories.${ticket.category}`)} •{" "}
									{ticket.messages_count}
								</span>
							</div>
						</td>
						<td className="p-3 text-xs text-text-muted max-md:hidden">
							{ticket.user?.username ?? `#${ticket.user_id}`}
							{ticket.contact_phone ? ` (${ticket.contact_phone})` : ""}
						</td>
						<td className="p-3">
							<Badge variant={getTicketStatusVariant(ticket.status)}>
								{t(`admin.tickets.statuses.${ticket.status}`)}
							</Badge>
						</td>
						<td className="p-3 max-md:hidden">
							<Badge variant={getTicketPriorityVariant(ticket.priority)}>
								{t(`admin.tickets.priorities.${ticket.priority}`)}
							</Badge>
						</td>
						<td className="p-3 text-xs text-text-muted max-md:hidden">
							{new Date(ticket.updated_at).toLocaleString()}
						</td>
						<td className="p-3">
							<AdminTicketDetailDialog ticket={ticket} />
						</td>
					</tr>
				))}
			</AdminTable>

			{data?.data && (
				<Pagination
					page={data.data.page}
					pages={data.data.pages}
					onChange={setPage}
				/>
			)}
		</Section>
	);
}
