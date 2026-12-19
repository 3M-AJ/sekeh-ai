import { useState } from "react";
import { Lock, MessageSquare, Send } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useDialogContext } from "@/app/contexts/useDialogContext";
import { supportAPI } from "@/apps/user/features/contact/service/supportService";
import type { SupportTicket } from "@/apps/user/features/contact/types";
import LoadingBlock from "@/shared/components/feedback/LoadingBlock";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import Dialog from "@/shared/components/ui/Dialog";
import { fieldClassName } from "@/shared/components/ui/Input";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { cn } from "@/shared/lib/cn";
import {
	getTicketPriorityVariant,
	getTicketStatusVariant,
} from "@/shared/lib/ticketBadges";
import { toast } from "@/shared/lib/toast";

interface UserTicketDetailDialogProps {
	ticket: SupportTicket;
}

export default function UserTicketDetailDialog({
	ticket,
}: UserTicketDetailDialogProps) {
	const { t } = useTranslation("common");
	const { closeDialog } = useDialogContext();
	const [shouldLoad, setShouldLoad] = useState(false);
	const [replyBody, setReplyBody] = useState("");

	const { data, isPending } = useCustomQuery(
		() => supportAPI.getTicket(ticket.ticket_id),
		{
			queryKey: ["userSupportTicketDetail", ticket.ticket_id],
			enabled: shouldLoad,
			suppressErrorToast: true,
		},
	);

	const activeTicket = data?.data?.ticket ?? ticket;
	const messages = activeTicket.messages ?? [];
	const isClosed = activeTicket.status === "closed";

	const replyMutation = useCustomMutation(supportAPI.replyTicket, {
		invalidateKeys: [
			["userSupportTicketDetail", ticket.ticket_id],
			["userSupportTickets"],
		],
		onSuccess: () => {
			setReplyBody("");
			toast.success(t("toasts:support.success.replied"));
		},
	});

	const closeMutation = useCustomMutation(supportAPI.closeTicket, {
		invalidateKeys: [
			["userSupportTicketDetail", ticket.ticket_id],
			["userSupportTickets"],
		],
		onSuccess: () => {
			toast.success(t("toasts:support.success.closed"));
			closeDialog();
		},
	});

	function handleSendReply() {
		const trimmed = replyBody.trim();
		if (!trimmed) return;
		replyMutation.mutate({ ticketId: ticket.ticket_id, body: trimmed });
	}

	return (
		<Dialog
			variant="fullscreen"
			trigger={
				<Button
					variant="outline"
					size="sm"
					onClick={() => setShouldLoad(true)}>
					<MessageSquare className="size-4" />
					<span>{t("contact.support.viewThread")}</span>
				</Button>
			}
			title={`${activeTicket.ticket_code} — ${activeTicket.subject}`}
			footer={
				!isClosed ? (
					<Button
						variant="outline"
						size="sm"
						disabled={closeMutation.isPending}
						onClick={() => closeMutation.mutate(ticket.ticket_id)}>
						<Lock className="size-4" />
						<span>{t("contact.support.closeTicket")}</span>
					</Button>
				) : null
			}>
			<div className="flex flex-col gap-4">
				<div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-surface/50 p-3">
					<Badge variant={getTicketStatusVariant(activeTicket.status)}>
						{t(`contact.support.statuses.${activeTicket.status}`)}
					</Badge>
					<Badge variant={getTicketPriorityVariant(activeTicket.priority)}>
						{t(`contact.support.priorities.${activeTicket.priority}`)}
					</Badge>
					<Badge variant="default">
						{t(`contact.support.categories.${activeTicket.category}`)}
					</Badge>
					<span className="ms-auto text-xs text-text-muted">
						{new Date(activeTicket.created_at).toLocaleString()}
					</span>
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
										"flex flex-col gap-1.5 rounded-lg border p-3.5",
										isAdmin
											? "border-accent/40 bg-accent-soft/50"
											: "border-border bg-surface/40",
									)}>
									<div className="flex items-center justify-between gap-2">
										<div className="flex items-center gap-2">
											<span className="text-xs font-bold text-primary-text">
												{isAdmin
													? t("contact.support.supportTeamLabel")
													: msg.sender_name || t("contact.support.youLabel")}
											</span>
											<Badge variant={isAdmin ? "accent" : "default"}>
												{isAdmin
													? t("contact.support.roleAdmin")
													: t("contact.support.roleUser")}
											</Badge>
										</div>
										<span className="text-xs text-text-muted">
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

				{isClosed ? (
					<p className="rounded-lg border border-border bg-surface p-3 text-center text-sm text-text-muted">
						{t("contact.support.closedNotice")}
					</p>
				) : (
					<div className="flex flex-col gap-2 border-t border-border pt-3">
						<textarea
							rows={3}
							value={replyBody}
							onChange={(e) => setReplyBody(e.target.value)}
							placeholder={t("contact.support.replyPlaceholder")}
							className={cn(
								fieldClassName,
								"h-auto resize-y border-border py-2",
							)}
						/>
						<div className="flex justify-end">
							<Button
								size="sm"
								disabled={replyMutation.isPending || !replyBody.trim()}
								onClick={handleSendReply}>
								<Send className="size-4" />
								<span>{t("contact.support.sendReply")}</span>
							</Button>
						</div>
					</div>
				)}
			</div>
		</Dialog>
	);
}
