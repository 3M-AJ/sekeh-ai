import { Coins, RefreshCw } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useBillingPage } from "@/apps/admin/features/billing/hooks/useBillingPage";
import EmptyState from "@/shared/components/feedback/EmptyState";
import AdminTable from "@/shared/components/layout/AdminTable";
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import Input, { fieldClassName } from "@/shared/components/ui/Input";
import Pagination from "@/shared/components/ui/Pagination";
import { cn } from "@/shared/lib/cn";

export default function AdminBillingPage() {
	const { t } = useTranslation("common");
	const {
		tab,
		setTab,
		search,
		setSearch,
		eventType,
		setEventType,
		resStatus,
		setResStatus,
		setPage,
		overview,
		ledgerData,
		entries,
		ledgerPending,
		reservationsData,
		reservations,
		reservationsPending,
		reconcile,
		isReconciling,
	} = useBillingPage();

	return (
		<Section
			className="overflow-hidden"
			title={
				<PageTitle
					icon={Coins}
					title={t("admin.billing.title")}
					desc={t("admin.billing.description")}
				/>
			}
			header={
				<Button
					size="sm"
					variant="outline"
					disabled={isReconciling}
					onClick={reconcile}>
					<RefreshCw className={cn("size-4", isReconciling && "animate-spin")} />
					<span>{t("admin.billing.reconcileButton")}</span>
				</Button>
			}>
			{overview ? (
				<div className="grid grid-cols-4 gap-3 max-lg:grid-cols-2 max-sm:grid-cols-1">
					<div className="rounded-lg border border-border bg-background p-4">
						<p className="text-xs text-text-muted">{t("admin.billing.mode")}</p>
						<p className="mt-1 text-lg font-bold text-primary-text">
							{overview.mode} ({overview.job_search_cost_coins}{" "}
							{t("admin.users.coinsUnit")})
						</p>
					</div>
					<div className="rounded-lg border border-border bg-background p-4">
						<p className="text-xs text-text-muted">
							{t("admin.billing.totalBalance")}
						</p>
						<p className="mt-1 text-lg font-bold text-primary-text">
							{overview.total_balance} ({overview.wallets_count}{" "}
							{t("admin.billing.wallets")})
						</p>
					</div>
					<div className="rounded-lg border border-border bg-background p-4">
						<p className="text-xs text-text-muted">
							{t("admin.billing.capturedTotal")}
						</p>
						<p className="mt-1 text-lg font-bold text-match">
							{overview.captured_total}
						</p>
					</div>
					<div className="rounded-lg border border-border bg-background p-4">
						<p className="text-xs text-text-muted">
							{t("admin.billing.activeReservations")}
						</p>
						<p className="mt-1 text-lg font-bold text-warning">
							{overview.active_reservations}
						</p>
					</div>
				</div>
			) : null}

			<div className="flex flex-wrap items-center justify-between gap-3">
				<div className="flex gap-2">
					<Button
						size="sm"
						variant={tab === "ledger" ? "default" : "outline"}
						onClick={() => setTab("ledger")}>
						{t("admin.billing.tabLedger")}
					</Button>
					<Button
						size="sm"
						variant={tab === "reservations" ? "default" : "outline"}
						onClick={() => setTab("reservations")}>
						{t("admin.billing.tabReservations")}
					</Button>
				</div>

				<div className="flex flex-wrap gap-2">
					{tab === "ledger" ? (
						<>
							<Input
								value={search}
								onChange={(e) => setSearch(e.target.value)}
								placeholder={t("admin.billing.searchPlaceholder")}
								className="w-52 max-sm:w-full"
							/>
							<select
								value={eventType}
								onChange={(e) => setEventType(e.target.value)}
								className={cn(fieldClassName, "w-40 border-border")}>
								<option value="">{t("admin.billing.allEvents")}</option>
								<option value="reserve">reserve</option>
								<option value="capture">capture</option>
								<option value="release">release</option>
								<option value="expire">expire</option>
								<option value="credit">credit</option>
								<option value="admin_credit">admin_credit</option>
								<option value="admin_debit">admin_debit</option>
							</select>
						</>
					) : (
						<select
							value={resStatus}
							onChange={(e) => setResStatus(e.target.value)}
							className={cn(fieldClassName, "w-40 border-border")}>
							<option value="">{t("admin.billing.allStatuses")}</option>
							<option value="reserved">reserved</option>
							<option value="captured">captured</option>
							<option value="released">released</option>
							<option value="expired">expired</option>
						</select>
					)}
				</div>
			</div>

			{tab === "ledger" ? (
				<>
					<AdminTable
						isPending={ledgerPending}
						columns={6}
						hideOnMobile={[3, 4]}
						headers={
							<>
								<th className="p-3 text-end font-semibold">
									{t("admin.tickets.columnUser")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.billing.event")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.billing.delta")}
								</th>
								<th className="p-3 text-end font-semibold max-md:hidden">
									{t("admin.billing.balanceAfter")}
								</th>
								<th className="p-3 text-end font-semibold max-md:hidden">
									{t("admin.billing.reason")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.columnCreatedAt")}
								</th>
							</>
						}
						empty={
							!ledgerPending && entries.length === 0 ? (
								<tr>
									<td colSpan={6}>
										<EmptyState
											message={t("admin.billing.emptyLedger")}
											icon={Coins}
											className="py-12"
										/>
									</td>
								</tr>
							) : null
						}>
						{entries.map((entry) => (
							<tr
								key={entry.ledger_id}
								className="border-t border-border hover:bg-surface/50">
								<td className="p-3 text-xs font-medium text-primary-text">
									{entry.username}
								</td>
								<td className="p-3">
									<Badge variant="info">{entry.event_type}</Badge>
								</td>
								<td
									className={cn(
										"p-3 text-xs font-bold",
										entry.amount_delta >= 0 ? "text-match" : "text-primary-red",
									)}>
									{entry.amount_delta >= 0
										? `+${entry.amount_delta}`
										: entry.amount_delta}
								</td>
								<td className="p-3 text-xs text-primary-text max-md:hidden">
									{entry.balance_after}
								</td>
								<td className="p-3 text-xs text-text-muted max-md:hidden">
									{String(entry.metadata?.reason ?? "—")}
								</td>
								<td className="p-3 text-xs text-text-muted">
									{new Date(entry.created_at).toLocaleString()}
								</td>
							</tr>
						))}
					</AdminTable>

					{ledgerData && (
						<Pagination
							page={ledgerData.page}
							pages={ledgerData.pages}
							onChange={setPage}
						/>
					)}
				</>
			) : (
				<>
					<AdminTable
						isPending={reservationsPending}
						columns={5}
						hideOnMobile={[3]}
						headers={
							<>
								<th className="p-3 text-end font-semibold">
									{t("admin.tickets.columnUser")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.billing.amount")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.chats.columnStatus")}
								</th>
								<th className="p-3 text-end font-semibold max-md:hidden">
									{t("admin.billing.expiresAt")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.columnCreatedAt")}
								</th>
							</>
						}
						empty={
							!reservationsPending && reservations.length === 0 ? (
								<tr>
									<td colSpan={5}>
										<EmptyState
											message={t("admin.billing.emptyReservations")}
											icon={Coins}
											className="py-12"
										/>
									</td>
								</tr>
							) : null
						}>
						{reservations.map((res) => (
							<tr
								key={res.reservation_id}
								className="border-t border-border hover:bg-surface/50">
								<td className="p-3 text-xs font-medium text-primary-text">
									{res.username}
								</td>
								<td className="p-3 text-xs font-bold text-primary-text">
									{res.amount}
								</td>
								<td className="p-3">
									<Badge
										variant={
											res.status === "captured"
												? "success"
												: res.status === "reserved"
													? "warning"
													: "muted"
										}>
										{res.status}
									</Badge>
								</td>
								<td className="p-3 text-xs text-text-muted max-md:hidden">
									{new Date(res.expires_at).toLocaleString()}
								</td>
								<td className="p-3 text-xs text-text-muted">
									{new Date(res.created_at).toLocaleString()}
								</td>
							</tr>
						))}
					</AdminTable>

					{reservationsData && (
						<Pagination
							page={reservationsData.page}
							pages={reservationsData.pages}
							onChange={setPage}
						/>
					)}
				</>
			)}
		</Section>
	);
}
