import { useState } from "react";
import { MessageSquareReply, Send, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useDialogContext } from "@/app/contexts/useDialogContext";
import { adminTicketsAPI } from "@/apps/admin/features/tickets/service/ticketsService";
import type {
	AdminSupportTicket,
	TicketPriority,
	TicketStatus,
} from "@/apps/admin/features/tickets/types";
import LoadingBlock from "@/shared/components/feedback/LoadingBlock";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import Dialog from "@/shared/components/ui/Dialog";
import DialogIconTrigger from "@/shared/components/ui/DialogIconTrigger";
import { fieldClassName } from "@/shared/components/ui/Input";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { cn } from "@/shared/lib/cn";
import {
	getTicketPriorityVariant,
	getTicketStatusVariant,
} from "@/shared/lib/ticketBadges";
import { toast } from "@/shared/lib/toast";

interface AdminTicketDetailDialogProps {
	ticket: AdminSupportTicket;
}

export default function AdminTicketDetailDialog({
	ticket,
}: AdminTicketDetailDialogProps) {
	const { t } = useTranslation("common");
	const { closeDialog } = useDialogContext();
	const [shouldLoad, setShouldLoad] = useState(false);

	const [replyBody, setReplyBody] = useState("");
	const [replyStatus, setReplyStatus] = useState<TicketStatus>("answered");
	const [draftStatus, setDraftStatus] = useState<TicketStatus | null>(null);
	const [draftPriority, setDraftPriority] = useState<TicketPriority | null>(null);
	const [draftNote, setDraftNote] = useState<string | null>(null);

	const { data, isPending } = useCustomQuery(
		() => adminTicketsAPI.detail(ticket.ticket_id),
		{
			queryKey: ["adminTicketDetail", ticket.ticket_id],
			enabled: shouldLoad,
			suppressErrorToast: true,
		},
	);

	const active = data?.data?.ticket ?? ticket;
	const messages = active.messages ?? [];
	const currentStatus = draftStatus ?? active.status;
	const currentPriority = draftPriority ?? active.priority;
	const currentNote = draftNote ?? active.admin_note ?? "";

	const replyMutation = useCustomMutation(adminTicketsAPI.reply, {
		invalidateKeys: [
			["adminTicketDetail", ticket.ticket_id],
			["adminTickets"],
			["adminStats"],
		],
		onSuccess: () => {
			setReplyBody("");
			toast.success(t("toasts:admin.success.ticketReplied"));
		},
	});

	const updateMutation = useCustomMutation(adminTicketsAPI.update, {
		invalidateKeys: [
			["adminTicketDetail", ticket.ticket_id],
			["adminTickets"],
			["adminStats"],
		],
		onSuccess: () => {
			toast.success(t("toasts:admin.success.ticketUpdated"));
		},
	});

	const deleteMutation = useCustomMutation(adminTicketsAPI.remove, {
		invalidateKeys: [["adminTickets"], ["adminStats"]],
		onSuccess: () => {
			toast.success(t("toasts:admin.success.ticketDeleted"));
			closeDialog();
		},
	});

	function handleSendReply() {
		const trimmed = replyBody.trim();
		if (!trimmed) return;
		replyMutation.mutate({
			ticketId: ticket.ticket_id,
			body: trimmed,
			status: replyStatus,
		});
	}

	function handleSaveMeta() {
		updateMutation.mutate({
			ticketId: ticket.ticket_id,
			payload: {
				status: currentStatus,
				priority: currentPriority,
				admin_note: currentNote,
			},
		});
	}

	return (
		<Dialog
			variant="fullscreen"
			trigger={
				<DialogIconTrigger
					label={t("admin.tickets.openTicket")}
					icon={<MessageSquareReply />}
					onClick={() => setShouldLoad(true)}
				/>
			}
			title={`${active.ticket_code} — ${active.subject}`}
			footer={
				<Button
					variant="destructive"
					size="sm"
					disabled={deleteMutation.isPending}
					onClick={() => deleteMutation.mutate(ticket.ticket_id)}>
					<Trash2 className="size-4" />
					<span>{t("actions.delete")}</span>
				</Button>
			}>
			<div className="flex flex-col gap-4">
				<div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface/40 p-3.5">
					<div className="flex flex-col gap-1 text-xs">
						<span className="font-semibold text-primary-text">
							{active.user?.full_name || active.user?.username || `#${active.user_id}`}
						</span>
						<span className="text-text-muted">
							{active.contact_phone || active.user?.phone_number || "—"}{" "}
							• {active.contact_email || active.user?.email || "—"}
						</span>
					</div>
					<div className="flex flex-wrap items-center gap-2">
						<Badge variant={getTicketStatusVariant(active.status)}>
							{t(`admin.tickets.statuses.${active.status}`)}
						</Badge>
						<Badge variant={getTicketPriorityVariant(active.priority)}>
							{t(`admin.tickets.priorities.${active.priority}`)}
						</Badge>
						<Badge variant="default">
							{t(`admin.tickets.categories.${active.category}`)}
						</Badge>
					</div>
				</div>

				{isPending && messages.length === 0 ? (
					<LoadingBlock />
				) : (
					<div className="flex flex-col gap-3">
						{messages.map((msg) => {
							const isAdmin = msg.sender_role === "admin";
							return (
								<div
									key={msg.message_id}
									className={cn(
										"flex flex-col gap-1 rounded-lg border p-3.5",
										isAdmin
											? "border-accent/40 bg-accent-soft/50"
											: "border-border bg-surface/30",
									)}>
									<div className="flex items-center justify-between gap-2 text-xs">
										<div className="flex items-center gap-2">
											<span className="font-bold text-primary-text">
												{msg.sender_name || msg.sender_role}
											</span>
											<Badge variant={isAdmin ? "accent" : "default"}>
												{isAdmin ? t("admin.roleAdmin") : t("admin.roleUser")}
											</Badge>
										</div>
										<span className="text-text-muted">
											{new Date(msg.created_at).toLocaleString()}
										</span>
									</div>
									<p className="whitespace-pre-wrap text-sm leading-6 text-primary-text">
										{msg.body}
									</p>
								</div>
							);
						})}
					</div>
				)}

				<div className="flex flex-col gap-3 rounded-lg border border-border p-4">
					<h4 className="text-sm font-semibold text-primary-text">
						{t("admin.tickets.replyHeading")}
					</h4>
					<textarea
						rows={3}
						value={replyBody}
						onChange={(e) => setReplyBody(e.target.value)}
						placeholder={t("admin.tickets.replyPlaceholder")}
						className={cn(fieldClassName, "h-auto resize-y border-border py-2")}
					/>
					<div className="flex flex-wrap items-center justify-between gap-3">
						<select
							value={replyStatus}
							onChange={(e) => setReplyStatus(e.target.value as TicketStatus)}
							className={cn(fieldClassName, "w-44 border-border")}>
							<option value="answered">
								{t("admin.tickets.statuses.answered")}
							</option>
							<option value="in_progress">
								{t("admin.tickets.statuses.in_progress")}
							</option>
							<option value="closed">
								{t("admin.tickets.statuses.closed")}
							</option>
						</select>
						<Button
							size="sm"
							disabled={replyMutation.isPending || !replyBody.trim()}
							onClick={handleSendReply}>
							<Send className="size-4" />
							<span>{t("admin.tickets.sendReply")}</span>
						</Button>
					</div>
				</div>

				<div className="flex flex-col gap-3 rounded-lg border border-border bg-surface/20 p-4">
					<h4 className="text-sm font-semibold text-primary-text">
						{t("admin.tickets.manageMeta")}
					</h4>
					<div className="grid grid-cols-2 gap-3 max-sm:grid-cols-1">
						<div className="flex flex-col gap-1.5">
							<label className="text-xs font-semibold text-primary-text">
								{t("admin.tickets.statusLabel")}
							</label>
							<select
								value={currentStatus}
								onChange={(e) =>
									setDraftStatus(e.target.value as TicketStatus)
								}
								className={cn(fieldClassName, "border-border")}>
								<option value="open">{t("admin.tickets.statuses.open")}</option>
								<option value="in_progress">
									{t("admin.tickets.statuses.in_progress")}
								</option>
								<option value="answered">
									{t("admin.tickets.statuses.answered")}
								</option>
								<option value="closed">
									{t("admin.tickets.statuses.closed")}
								</option>
							</select>
						</div>
						<div className="flex flex-col gap-1.5">
							<label className="text-xs font-semibold text-primary-text">
								{t("admin.tickets.priorityLabel")}
							</label>
							<select
								value={currentPriority}
								onChange={(e) =>
									setDraftPriority(e.target.value as TicketPriority)
								}
								className={cn(fieldClassName, "border-border")}>
								<option value="low">{t("admin.tickets.priorities.low")}</option>
								<option value="normal">
									{t("admin.tickets.priorities.normal")}
								</option>
								<option value="high">
									{t("admin.tickets.priorities.high")}
								</option>
								<option value="urgent">
									{t("admin.tickets.priorities.urgent")}
								</option>
							</select>
						</div>
					</div>

					<div className="flex flex-col gap-1.5">
						<label className="text-xs font-semibold text-primary-text">
							{t("admin.tickets.internalNote")}
						</label>
						<textarea
							rows={2}
							value={currentNote}
							onChange={(e) => setDraftNote(e.target.value)}
							placeholder={t("admin.tickets.internalNotePlaceholder")}
							className={cn(fieldClassName, "h-auto resize-y border-border py-2")}
						/>
					</div>

					<div className="flex justify-end">
						<Button
							size="sm"
							variant="outline"
							disabled={updateMutation.isPending}
							onClick={handleSaveMeta}>
							{t("actions.save")}
						</Button>
					</div>
				</div>
			</div>
		</Dialog>
	);
}
