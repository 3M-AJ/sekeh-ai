import { MessageSquareText } from "lucide-react";
import { useTranslation } from "react-i18next";

import ChatDetailDialog from "@/apps/admin/features/chats/components/ChatDetailDialog";
import { useChatsPage } from "@/apps/admin/features/chats/hooks/useChatsPage";
import EmptyState from "@/shared/components/feedback/EmptyState";
import AdminTable from "@/shared/components/layout/AdminTable";
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import Input, { fieldClassName } from "@/shared/components/ui/Input";
import Pagination from "@/shared/components/ui/Pagination";
import { cn } from "@/shared/lib/cn";

export default function AdminChatsPage() {
	const { t } = useTranslation("common");
	const {
		tab,
		setTab,
		search,
		setSearch,
		mode,
		setMode,
		status,
		setStatus,
		setPage,
		chatsData,
		chats,
		chatsPending,
		opsData,
		operations,
		opsPending,
	} = useChatsPage();

	return (
		<Section
			className="overflow-hidden"
			title={
				<PageTitle
					icon={MessageSquareText}
					title={t("admin.chats.title")}
					desc={t("admin.chats.description")}
				/>
			}
			header={
				<>
					<Input
						value={search}
						onChange={(e) => setSearch(e.target.value)}
						placeholder={t("admin.chats.searchPlaceholder")}
						className="w-56 max-md:w-full"
					/>
					<select
						value={mode}
						onChange={(e) => setMode(e.target.value)}
						className={cn(fieldClassName, "w-40 border-border max-md:w-full")}>
						<option value="">{t("admin.chats.allModes")}</option>
						<option value="general">{t("admin.modes.general")}</option>
						<option value="resume_builder">{t("admin.modes.resume_builder")}</option>
						<option value="job_search">{t("admin.modes.job_search")}</option>
						<option value="interview">{t("admin.modes.interview")}</option>
					</select>
					{tab === "operations" ? (
						<select
							value={status}
							onChange={(e) => setStatus(e.target.value)}
							className={cn(fieldClassName, "w-36 border-border max-md:w-full")}>
							<option value="">{t("admin.chats.allStatuses")}</option>
							<option value="succeeded">succeeded</option>
							<option value="processing">processing</option>
							<option value="failed">failed</option>
						</select>
					) : null}
				</>
			}>
			<div className="flex gap-2">
				<Button
					size="sm"
					variant={tab === "chats" ? "default" : "outline"}
					onClick={() => setTab("chats")}>
					{t("admin.chats.tabChats")}
				</Button>
				<Button
					size="sm"
					variant={tab === "operations" ? "default" : "outline"}
					onClick={() => setTab("operations")}>
					{t("admin.chats.tabOperations")}
				</Button>
			</div>

			{tab === "chats" ? (
				<>
					<AdminTable
						isPending={chatsPending}
						columns={6}
						hideOnMobile={[2, 4]}
						headers={
							<>
								<th className="p-3 text-end font-semibold">
									{t("admin.columnTitle")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.tickets.columnUser")}
								</th>
								<th className="p-3 text-end font-semibold max-md:hidden">
									{t("admin.chats.columnMode")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.chats.columnStatus")}
								</th>
								<th className="p-3 text-end font-semibold max-md:hidden">
									{t("admin.chats.columnMessages")}
								</th>
								<th className="p-3 text-end font-semibold" />
							</>
						}
						empty={
							!chatsPending && chats.length === 0 ? (
								<tr>
									<td colSpan={6}>
										<EmptyState
											message={t("admin.chats.empty")}
											icon={MessageSquareText}
											className="py-12"
										/>
									</td>
								</tr>
							) : null
						}>
						{chats.map((c) => (
							<tr
								key={c.chat_id}
								className="border-t border-border hover:bg-surface/50">
								<td className="p-3 font-medium text-primary-text">{c.title}</td>
								<td className="p-3 text-xs text-text-muted">
									{c.user.username}
								</td>
								<td className="p-3 max-md:hidden">
									<Badge variant="accent">
										{t(`admin.modes.${c.mode}`, { defaultValue: c.mode })}
									</Badge>
								</td>
								<td className="p-3">
									<Badge variant="info">{c.workflow_status}</Badge>
								</td>
								<td className="p-3 text-xs text-text-muted max-md:hidden">
									{c.messages_count}
								</td>
								<td className="p-3">
									<ChatDetailDialog chat={c} />
								</td>
							</tr>
						))}
					</AdminTable>

					{chatsData && (
						<Pagination
							page={chatsData.page}
							pages={chatsData.pages}
							onChange={setPage}
						/>
					)}
				</>
			) : (
				<>
					<AdminTable
						isPending={opsPending}
						columns={6}
						hideOnMobile={[2, 4]}
						headers={
							<>
								<th className="p-3 text-end font-semibold">
									{t("admin.tickets.columnUser")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.chats.columnMode")}
								</th>
								<th className="p-3 text-end font-semibold max-md:hidden">
									{t("admin.chats.columnAction")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.chats.columnStatus")}
								</th>
								<th className="p-3 text-end font-semibold max-md:hidden">
									{t("admin.chats.columnError")}
								</th>
								<th className="p-3 text-end font-semibold">
									{t("admin.columnCreatedAt")}
								</th>
							</>
						}
						empty={
							!opsPending && operations.length === 0 ? (
								<tr>
									<td colSpan={6}>
										<EmptyState
											message={t("admin.chats.operationsEmpty")}
											icon={MessageSquareText}
											className="py-12"
										/>
									</td>
								</tr>
							) : null
						}>
						{operations.map((op) => (
							<tr
								key={op.operation_id}
								className="border-t border-border hover:bg-surface/50">
								<td className="p-3 text-xs font-medium text-primary-text">
									{op.username}
								</td>
								<td className="p-3">
									<Badge variant="accent">
										{t(`admin.modes.${op.mode}`, { defaultValue: op.mode })}
									</Badge>
								</td>
								<td className="p-3 text-xs text-text-muted max-md:hidden">
									{op.action}
								</td>
								<td className="p-3">
									<Badge
										variant={
											op.status === "succeeded"
												? "success"
												: op.status === "failed"
													? "danger"
													: "warning"
										}>
										{op.status}
									</Badge>
								</td>
								<td className="p-3 text-xs text-primary-red max-md:hidden">
									{op.error_code ?? "—"}
								</td>
								<td className="p-3 text-xs text-text-muted">
									{new Date(op.created_at).toLocaleString()}
								</td>
							</tr>
						))}
					</AdminTable>

					{opsData && (
						<Pagination
							page={opsData.page}
							pages={opsData.pages}
							onChange={setPage}
						/>
					)}
				</>
			)}
		</Section>
	);
}
