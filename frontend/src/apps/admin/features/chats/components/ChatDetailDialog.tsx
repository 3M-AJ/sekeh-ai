import { useState } from "react";
import { Eye, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useDialogContext } from "@/app/contexts/useDialogContext";
import { adminChatsAPI } from "@/apps/admin/features/chats/service/chatsService";
import type { AdminChat } from "@/apps/admin/features/chats/types";
import LoadingBlock from "@/shared/components/feedback/LoadingBlock";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import Dialog from "@/shared/components/ui/Dialog";
import DialogIconTrigger from "@/shared/components/ui/DialogIconTrigger";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { cn } from "@/shared/lib/cn";
import { toast } from "@/shared/lib/toast";

interface ChatDetailDialogProps {
	chat: AdminChat;
}

export default function ChatDetailDialog({ chat }: ChatDetailDialogProps) {
	const { t } = useTranslation("common");
	const { closeDialog } = useDialogContext();
	const [shouldLoad, setShouldLoad] = useState(false);

	const { data, isPending } = useCustomQuery(
		() => adminChatsAPI.chatDetail(chat.chat_id),
		{
			queryKey: ["adminChatDetail", chat.chat_id],
			enabled: shouldLoad,
			suppressErrorToast: true,
		},
	);

	const deleteMutation = useCustomMutation(adminChatsAPI.deleteChat, {
		invalidateKeys: [["adminChats"], ["adminStats"]],
		onSuccess: () => {
			toast.success(t("toasts:admin.success.chatDeleted"));
			closeDialog();
		},
	});

	const detail = data?.data;
	const messages = detail?.chat.messages ?? [];

	return (
		<Dialog
			variant="fullscreen"
			trigger={
				<DialogIconTrigger
					label={t("admin.chats.viewDetails")}
					icon={<Eye />}
					onClick={() => setShouldLoad(true)}
				/>
			}
			title={`${chat.title} (#${chat.chat_id})`}
			footer={
				<Button
					variant="destructive"
					size="sm"
					disabled={deleteMutation.isPending}
					onClick={() => deleteMutation.mutate(chat.chat_id)}>
					<Trash2 className="size-4" />
					<span>{t("actions.delete")}</span>
				</Button>
			}>
			<div className="flex flex-col gap-4">
				<div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-surface/40 p-3">
					<Badge variant="accent">
						{t(`admin.modes.${chat.mode}`, { defaultValue: chat.mode })}
					</Badge>
					<Badge variant="info">{chat.workflow_status}</Badge>
					<span className="text-xs text-text-muted">
						{chat.user.username} ({chat.user.phone_number ?? "—"})
					</span>
				</div>

				{isPending ? (
					<LoadingBlock />
				) : (
					<>
						<div className="flex flex-col gap-2.5">
							<h4 className="text-sm font-semibold text-primary-text">
								{t("admin.chats.messagesHeading")} ({messages.length})
							</h4>
							{messages.length === 0 ? (
								<p className="text-sm text-text-muted">
									{t("admin.chats.noMessages")}
								</p>
							) : (
								messages.map((msg) => (
									<div
										key={msg.message_id}
										className={cn(
											"rounded-lg border p-3 text-sm",
											msg.role === "assistant"
												? "border-accent/30 bg-accent-soft/40"
												: "border-border bg-surface/30",
										)}>
										<div className="mb-1 flex items-center justify-between text-xs text-text-muted">
											<span className="font-semibold text-primary-text">
												{msg.role}
											</span>
											<span>{new Date(msg.created_at).toLocaleString()}</span>
										</div>
										<p className="whitespace-pre-wrap text-primary-text">
											{msg.content}
										</p>
									</div>
								))
							)}
						</div>

						{detail?.operations && detail.operations.length > 0 ? (
							<div className="flex flex-col gap-2">
								<h4 className="text-sm font-semibold text-primary-text">
									{t("admin.chats.operationsHeading")}
								</h4>
								{detail.operations.map((op) => (
									<div
										key={op.operation_id}
										className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-xs">
										<span>
											{op.mode} / {op.action}
										</span>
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
										<span className="text-text-muted">
											{op.error_code ?? "—"}
										</span>
									</div>
								))}
							</div>
						) : null}
					</>
				)}
			</div>
		</Dialog>
	);
}
