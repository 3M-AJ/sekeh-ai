import {
	Activity,
	Briefcase,
	Coins,
	FileText,
	LayoutDashboard,
	LifeBuoy,
	MessageSquareText,
	ShieldAlert,
	Users,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

// Components
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import { DashboardStatsSkeleton } from "@/shared/components/feedback/Skeleton";
import Badge from "@/shared/components/ui/Badge";

// Hooks
import { useDashboardPage } from "@/apps/admin/features/dashboard/hooks/useDashboardPage";
import { getTicketStatusVariant } from "@/shared/lib/ticketBadges";

export default function AdminDashboardPage() {
	const { t } = useTranslation("common");
	const { stats, isPending } = useDashboardPage();

	const trend = stats?.daily_trend ?? [];
	const maxTrendValue = Math.max(
		1,
		...trend.map((d) => Math.max(d.users, d.chats, d.messages, d.errors, d.tickets)),
	);

	const embedPercent = stats?.jobs.total
		? Math.round((stats.jobs.with_embedding / stats.jobs.total) * 100)
		: 0;

	return (
		<Section
			title={
				<PageTitle
					icon={LayoutDashboard}
					title={t("admin.dashboardTitle")}
					desc={t("admin.dashboardDescription")}
				/>
			}>
			{isPending || !stats ? (
				<DashboardStatsSkeleton />
			) : (
				<div className="flex flex-col gap-6 pb-4">
					<div className="grid grid-cols-4 gap-4 max-xl:grid-cols-2 max-sm:grid-cols-1">
						<Link
							to="/admin/users"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.statUsers")}</span>
								<Users className="size-4 text-accent" />
							</div>
							<p className="text-3xl font-bold text-primary-text">
								{stats.users.total}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.usersSub", {
									admins: stats.users.admins,
									recent: stats.users.new_7d,
								})}
							</p>
						</Link>

						<Link
							to="/admin/tickets"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.dashboard.openTickets")}</span>
								<LifeBuoy className="size-4 text-warning" />
							</div>
							<p className="text-3xl font-bold text-primary-text">
								{stats.tickets.open + stats.tickets.in_progress}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.ticketsSub", {
									total: stats.tickets.total,
									answered: stats.tickets.answered,
								})}
							</p>
						</Link>

						<Link
							to="/admin/chats"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.statChats")}</span>
								<MessageSquareText className="size-4 text-informational" />
							</div>
							<p className="text-3xl font-bold text-primary-text">
								{stats.chats.total}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.chatsSub", {
									messages: stats.chats.messages_total,
								})}
							</p>
						</Link>

						<Link
							to="/admin/jobs"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.statJobs")}</span>
								<Briefcase className="size-4 text-match" />
							</div>
							<p className="text-3xl font-bold text-primary-text">
								{stats.jobs.total}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.jobsSub", {
									percent: embedPercent,
								})}
							</p>
						</Link>

						<Link
							to="/admin/resumes"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.dashboard.resumes")}</span>
								<FileText className="size-4 text-accent" />
							</div>
							<p className="text-3xl font-bold text-primary-text">
								{stats.resumes.total}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.resumesSub", {
									sessions: stats.resumes.builder_sessions_total,
								})}
							</p>
						</Link>

						<Link
							to="/admin/billing"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.dashboard.walletCoins")}</span>
								<Coins className="size-4 text-warning" />
							</div>
							<p className="text-3xl font-bold text-primary-text">
								{stats.billing.total_wallet_balance}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.billingSub", {
									captured: stats.billing.total_captured_coins,
									mode: stats.billing.mode,
								})}
							</p>
						</Link>

						<Link
							to="/admin/logs"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.dashboard.logs24h")}</span>
								<Activity className="size-4 text-informational" />
							</div>
							<p className="text-3xl font-bold text-primary-text">
								{stats.logs.total_24h}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.logsSub", {
									ms: stats.logs.avg_duration_ms_24h,
								})}
							</p>
						</Link>

						<Link
							to="/admin/logs"
							className="flex flex-col gap-2 rounded-lg border border-border bg-background p-5 transition-colors hover:border-accent-hover">
							<div className="flex items-center justify-between text-text-muted">
								<span className="text-sm font-medium">{t("admin.dashboard.errors24h")}</span>
								<ShieldAlert className="size-4 text-primary-red" />
							</div>
							<p className="text-3xl font-bold text-primary-red">
								{stats.logs.errors_24h}
							</p>
							<p className="text-xs text-text-muted">
								{t("admin.dashboard.errorsSub", {
									warnings: stats.logs.warnings_24h,
									failedOps: stats.operations.failed,
								})}
							</p>
						</Link>
					</div>

					<div className="grid gap-5 lg:grid-cols-3">
						<div className="flex flex-col gap-4 rounded-lg border border-border bg-background p-5 lg:col-span-2">
							<div className="flex items-center justify-between">
								<h3 className="text-base font-semibold text-primary-text">
									{t("admin.dashboard.trendTitle")}
								</h3>
								<div className="flex flex-wrap gap-3 text-xs text-text-muted">
									<span className="flex items-center gap-1.5">
										<span className="size-2.5 rounded-full bg-accent" />
										{t("admin.dashboard.trendChats")}
									</span>
									<span className="flex items-center gap-1.5">
										<span className="size-2.5 rounded-full bg-match" />
										{t("admin.dashboard.trendUsers")}
									</span>
									<span className="flex items-center gap-1.5">
										<span className="size-2.5 rounded-full bg-primary-red" />
										{t("admin.dashboard.trendErrors")}
									</span>
								</div>
							</div>

							<div className="grid grid-cols-7 items-end gap-2 pt-2">
								{trend.map((day) => (
									<div key={day.date} className="flex flex-col items-center gap-2">
										<div className="flex h-32 w-full items-end justify-center gap-1 rounded-md bg-surface/40 p-1.5">
											<div
												title={`${t("admin.dashboard.trendChats")}: ${day.chats}`}
												className="w-2 rounded-t bg-accent"
												style={{
													height: `${Math.max(4, Math.round((day.chats / maxTrendValue) * 100))}%`,
												}}
											/>
											<div
												title={`${t("admin.dashboard.trendUsers")}: ${day.users}`}
												className="w-2 rounded-t bg-match"
												style={{
													height: `${Math.max(4, Math.round((day.users / maxTrendValue) * 100))}%`,
												}}
											/>
											<div
												title={`${t("admin.dashboard.trendErrors")}: ${day.errors}`}
												className="w-2 rounded-t bg-primary-red"
												style={{
													height: `${Math.max(4, Math.round((day.errors / maxTrendValue) * 100))}%`,
												}}
											/>
										</div>
										<span className="text-[11px] text-text-muted">
											{day.date.slice(5)}
										</span>
									</div>
								))}
							</div>
						</div>

						<div className="flex flex-col gap-4 rounded-lg border border-border bg-background p-5">
							<h3 className="text-base font-semibold text-primary-text">
								{t("admin.dashboard.modesTitle")}
							</h3>
							<div className="flex flex-col gap-3">
								{Object.entries(stats.chats.by_mode).map(([modeKey, count]) => {
									const pct = stats.chats.total
										? Math.round((count / stats.chats.total) * 100)
										: 0;
									return (
										<div key={modeKey} className="flex flex-col gap-1">
											<div className="flex items-center justify-between text-xs">
												<span className="font-medium text-primary-text">
													{t(`admin.modes.${modeKey}`, { defaultValue: modeKey })}
												</span>
												<span className="text-text-muted">
													{count} ({pct}%)
												</span>
											</div>
											<div className="h-2 w-full overflow-hidden rounded-full bg-surface">
												<div
													className="h-full rounded-full bg-accent"
													style={{ width: `${pct}%` }}
												/>
											</div>
										</div>
									);
								})}
							</div>

							<div className="mt-2 border-t border-border pt-3">
								<div className="flex items-center justify-between text-xs">
									<span className="font-medium text-primary-text">
										{t("admin.dashboard.embeddingCoverage")}
									</span>
									<span className="font-semibold text-match">
										{stats.jobs.with_embedding} / {stats.jobs.total} ({embedPercent}%)
									</span>
								</div>
								<div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-surface">
									<div
										className="h-full rounded-full bg-match"
										style={{ width: `${embedPercent}%` }}
									/>
								</div>
							</div>
						</div>
					</div>

					<div className="grid gap-5 lg:grid-cols-2">
						<div className="flex flex-col gap-3 rounded-lg border border-border bg-background p-5">
							<div className="flex items-center justify-between">
								<h3 className="text-base font-semibold text-primary-text">
									{t("admin.dashboard.recentTicketsTitle")}
								</h3>
								<Link
									to="/admin/tickets"
									className="text-xs font-semibold text-accent hover:underline">
									{t("admin.dashboard.viewAll")}
								</Link>
							</div>
							{stats.recent_tickets.length === 0 ? (
								<p className="py-6 text-center text-sm text-text-muted">
									{t("admin.tickets.empty")}
								</p>
							) : (
								<div className="flex flex-col gap-2">
									{stats.recent_tickets.map((ticket) => (
										<div
											key={ticket.ticket_id}
											className="flex items-center justify-between gap-3 rounded-md border border-border bg-surface/30 px-3 py-2.5">
											<div className="min-w-0 flex-1">
												<p className="truncate text-sm font-medium text-primary-text">
													<span className="me-2 font-mono text-xs text-accent">
														{ticket.ticket_code}
													</span>
													{ticket.subject}
												</p>
												<p className="text-xs text-text-muted">
													{ticket.user?.username ?? `#${ticket.user_id}`} •{" "}
													{new Date(ticket.updated_at).toLocaleString()}
												</p>
											</div>
											<Badge variant={getTicketStatusVariant(ticket.status)}>
												{t(`admin.tickets.statuses.${ticket.status}`)}
											</Badge>
										</div>
									))}
								</div>
							)}
						</div>

						<div className="flex flex-col gap-3 rounded-lg border border-border bg-background p-5">
							<div className="flex items-center justify-between">
								<h3 className="text-base font-semibold text-primary-text">
									{t("admin.dashboard.recentLogsTitle")}
								</h3>
								<Link
									to="/admin/logs"
									className="text-xs font-semibold text-accent hover:underline">
									{t("admin.dashboard.viewAll")}
								</Link>
							</div>
							{stats.recent_logs.length === 0 ? (
								<p className="py-6 text-center text-sm text-text-muted">
									{t("admin.logs.empty")}
								</p>
							) : (
								<div className="flex flex-col gap-2">
									{stats.recent_logs.map((log) => (
										<div
											key={log.log_id}
											className="flex items-center justify-between gap-3 rounded-md border border-border bg-surface/30 px-3 py-2.5">
											<div className="min-w-0 flex-1">
												<p className="truncate text-sm font-medium text-primary-text">
													{log.action}
												</p>
												<p className="truncate text-xs text-text-muted">
													{log.message || log.path || log.category}
												</p>
											</div>
											<Badge
												variant={
													log.level === "error" || log.level === "critical"
														? "danger"
														: log.level === "warning"
															? "warning"
															: "info"
												}>
												{log.level}
											</Badge>
										</div>
									))}
								</div>
							)}
						</div>
					</div>
				</div>
			)}
		</Section>
	);
}
