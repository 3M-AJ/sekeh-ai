import { useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import {
	BriefcaseBusiness,
	Check,
	CheckCircle2,
	Copy,
	Download,
	LoaderCircle,
	Square,
	ThumbsDown,
	ThumbsUp,
	X,
} from "lucide-react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

// Types
import type {
	MessageObject,
	MessageRole,
	MessageStatus,
	ResumeCardPayload,
} from "@/apps/user/features/chat/types";

// Components
import JobCard from "@/shared/components/jobs/JobCard";
import Button from "@/shared/components/ui/Button";

// Services
import { resumeAPI } from "@/apps/user/features/resume/service/resumeService";
import {
	chatAPI,
	createIdempotencyKey,
} from "@/apps/user/features/chat/service/chatService";

// Utils
import { formatDate } from "@/shared/lib/date";
import { toast } from "@/shared/lib/toast";
import i18n from "@/shared/i18n";

interface MessageProps {
	message: MessageObject;
	sourceSearchChatId?: number;
	onConfirmResume?: () => void;
	canConfirmResume?: boolean;
	isBusy?: boolean;
}

interface MessageStatusProps {
	role: MessageRole;
	status: MessageStatus;
}

async function handleCopy(text: string): Promise<void> {
	const trimmedText = text.trim();
	if (!trimmedText) {
		toast.error(i18n.t("toasts:chat.error.nothingToCopy"));
		return;
	}
	try {
		if (!navigator.clipboard) throw new Error("Clipboard API unavailable.");
		await navigator.clipboard.writeText(text);
		toast.success(i18n.t("toasts:chat.success.copied"));
	} catch {
		toast.error(i18n.t("toasts:chat.error.copyFailed"));
	}
}

function MessageStatusView({ status }: MessageStatusProps) {
	switch (status) {
		case "sent":
			return <Check strokeWidth={1.8} className="size-3.5 text-match" />;
		case "failed":
			return <X strokeWidth={1.8} className="size-3.5 text-red-500" />;
		case "stopped":
			return <Square strokeWidth={1.5} className="size-3 text-text-muted" />;
	}
}

function ResumeReadyCard({ card }: { card: ResumeCardPayload }) {
	const { t } = useTranslation("common");
	const navigate = useNavigate();
	const queryClient = useQueryClient();
	const [downloading, setDownloading] = useState(false);
	const [creatingSearch, setCreatingSearch] = useState(false);
	const searchKeyRef = useRef<string | null>(null);

	async function handleDownload() {
		if (downloading) return;
		setDownloading(true);
		try {
			await resumeAPI.downloadResumePdf(card.resume_id, card.title);
		} catch {
			toast.error(
				t("resume.downloadFailed", { defaultValue: "دانلود فایل PDF رزومه با خطا مواجه شد." }),
			);
		} finally {
			setDownloading(false);
		}
	}

	async function handleSearchShortcut() {
		if (creatingSearch) return;
		setCreatingSearch(true);
		const key =
			searchKeyRef.current ?? createIdempotencyKey(`js-res-${card.resume_id}`);
		searchKeyRef.current = key;
		try {
			const res = await chatAPI.newChat(
				{ mode: "job_search", resume_id: card.resume_id },
				key,
			);
			searchKeyRef.current = null;
			await queryClient.invalidateQueries({ queryKey: ["chatHistory"] });
			navigate(`/chats/${res.data.chat.chat_id}`);
		} catch {
			toast.error(
				t("resume.searchShortcutFailed", {
					defaultValue: "ایجاد چت جستجوی شغل با این رزومه با خطا مواجه شد.",
				}),
			);
		} finally {
			setCreatingSearch(false);
		}
	}

	return (
		<div
			dir="rtl"
			className="flex w-full flex-col gap-3 rounded-xl border border-match/40 bg-surface p-4">
			<div className="flex items-center gap-2 text-match">
				<CheckCircle2 className="size-5 shrink-0" />
				<p className="text-sm font-bold text-primary-text">
					{t("chat.resumeReadyTitle", { defaultValue: "رزومه شما آماده است" })}
				</p>
			</div>
			<p className="text-sm font-medium text-text-muted">{card.title}</p>
			<div className="flex flex-wrap gap-2">
				<Button
					type="button"
					variant="outline"
					size="sm"
					disabled={downloading}
					onClick={() => void handleDownload()}>
					{downloading ? (
						<LoaderCircle className="size-4 animate-spin" />
					) : (
						<>
							<Download className="size-4" />
							<span>{t("resume.downloadPdf", { defaultValue: "دانلود رزومه" })}</span>
						</>
					)}
				</Button>
				<Button
					type="button"
					variant="primary"
					size="sm"
					disabled={creatingSearch}
					onClick={() => void handleSearchShortcut()}>
					{creatingSearch ? (
						<LoaderCircle className="size-4 animate-spin" />
					) : (
						<>
							<BriefcaseBusiness className="size-4" />
							<span>
								{t("resume.searchWithResume", {
									defaultValue: "جستجوی شغل با این رزومه",
								})}
							</span>
						</>
					)}
				</Button>
			</div>
		</div>
	);
}

function UserMessage({ message }: MessageProps) {
	const { t } = useTranslation("common");
	const status = resolveMessageStatus(message.status);
	const isInProgress = status === "sending";
	const canCopy = Boolean(message.content.trim());

	return (
		<div className="flex h-auto items-start justify-end gap-3">
			<span className="flex size-6 shrink-0 items-center justify-center rounded-full">
				{isInProgress ? (
					<LoaderCircle
						strokeWidth={1.5}
						className="size-5 animate-spin text-text-muted"
					/>
				) : null}
			</span>

			<div className="flex max-w-[85%] flex-col items-end gap-3">
				<p
					dir="rtl"
					className="w-full whitespace-pre-wrap wrap-break-word text-right text-[15px] text-primary-text">
					{message.content}
				</p>

				<div className="flex w-full items-center justify-between gap-3">
					<div className="flex min-w-0 items-center gap-2">
						<span className="shrink-0 text-[12px] text-text-muted/50">
							{formatDate(message.created_at, true)}
						</span>
						<MessageStatusView role="user" status={status} />
					</div>

					{!isInProgress && (
						<menu className="flex shrink-0 items-center">
							<button
								type="button"
								disabled={!canCopy}
								onClick={() => void handleCopy(message.content)}
								aria-label={t("chat.copyMessageAria")}
								className="size-7 cursor-pointer rounded-full border-2 border-transparent p-1 transition-all duration-150 hover:border-border disabled:cursor-not-allowed disabled:opacity-40">
								<Copy strokeWidth={1.5} className="size-full text-text-muted/60" />
							</button>
						</menu>
					)}
				</div>

				{message.error && message.error.trim() !== message.content.trim() ? (
					<p dir="rtl" className="w-full text-right text-[12px] text-primary-red">
						{message.error}
					</p>
				) : null}
			</div>
		</div>
	);
}

function AssistantMessage({
	message,
	sourceSearchChatId,
	onConfirmResume,
	canConfirmResume,
	isBusy,
}: MessageProps) {
	const { t } = useTranslation("common");
	const status = resolveMessageStatus(message.status);

	const isWaiting = status === "waiting";
	const isStreaming = status === "streaming";
	const isPending = isStreaming || isWaiting;
	const isCompleted = status === "sent";
	const canCopy = Boolean(message.content.trim());

	return (
		<div className="flex h-auto items-start justify-start gap-3">
			<span
				aria-hidden="true"
				className={[
					"flex size-7 shrink-0 items-center justify-center rounded-full",
					status === "failed"
						? "border border-primary-red/30 bg-primary-red/10"
						: "bg-linear-30 from-accent-hover to-primary-green",
					isPending ? "animate-spin" : "",
				].join(" ")}>
				{status === "failed" ? (
					<X strokeWidth={1.8} className="size-4 text-primary-red" />
				) : status === "stopped" ? (
					<Square strokeWidth={1.5} className="size-3 text-white" />
				) : (
					<span className="size-4.5 rounded-full bg-accent-soft" />
				)}
			</span>

			<div className="flex max-w-[90%] min-w-0 flex-col items-start gap-3">
				<div
					dir="rtl"
					className={[
						"w-full wrap-break-word text-[16px] text-primary-text",
						isWaiting ? "animate-pulse" : "",
					].join(" ")}>
					<ReactMarkdown rehypePlugins={[rehypeHighlight]}>
						{message.content}
					</ReactMarkdown>

					{isStreaming ? (
						<span
							aria-hidden="true"
							className="ms-1 inline-block h-4 w-0.5 animate-pulse rounded-full bg-primary-action align-middle"
						/>
					) : null}
				</div>

				{message.resume_preview ? (
					<div
						dir="rtl"
						className="flex w-full flex-col gap-3 rounded-xl border border-border bg-surface p-4">
						<p className="text-xs font-semibold text-accent">
							{t("chat.resumePreviewHeading", { defaultValue: "پیش‌نویس رزومه" })}
						</p>
						<pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-primary-text">
							{message.resume_preview.rendered_text}
						</pre>
						{canConfirmResume && onConfirmResume ? (
							<div className="flex justify-end">
								<Button
									type="button"
									variant="primary"
									size="sm"
									disabled={isBusy}
									onClick={onConfirmResume}>
									<CheckCircle2 className="size-4" />
									<span>
										{t("chat.confirmResume", {
											defaultValue: "تایید و ذخیره رزومه",
										})}
									</span>
								</Button>
							</div>
						) : null}
					</div>
				) : null}

				{message.resume_card ? <ResumeReadyCard card={message.resume_card} /> : null}

				{message.job_cards && message.job_cards.length > 0 ? (
					<div className="grid w-full grid-cols-3 gap-2 max-md:grid-cols-1">
						{message.job_cards.map((job) => (
							<JobCard
								key={`${message.message_id}-${job.job_id ?? job.job_url}`}
								sourceSearchChatId={sourceSearchChatId}
								{...job}
							/>
						))}
					</div>
				) : null}

				<div className="flex w-full items-center justify-between gap-3">
					<div className="flex min-w-0 items-center gap-2">
						<span className="shrink-0 text-[12px] text-text-muted/50">
							{formatDate(message.created_at, true)}
						</span>
						<MessageStatusView role="assistant" status={status} />
					</div>

					{!isPending && isCompleted && (
						<menu className="flex shrink-0 items-center">
							<button
								type="button"
								disabled={!canCopy}
								onClick={() => void handleCopy(message.content)}
								aria-label={t("chat.copyReplyAria")}
								className="size-7 cursor-pointer rounded-full border-2 border-transparent p-1 transition-all duration-150 hover:border-border disabled:cursor-not-allowed disabled:opacity-40">
								<Copy strokeWidth={1.5} className="size-full text-text-muted/60" />
							</button>
							<button
								type="button"
								onClick={() => undefined}
								aria-label={t("chat.likeAria")}
								className="size-7 cursor-pointer rounded-full border-2 border-transparent p-1 transition-all duration-150 hover:border-border">
								<ThumbsUp strokeWidth={1.5} className="size-full text-text-muted/60" />
							</button>
							<button
								type="button"
								onClick={() => undefined}
								aria-label={t("chat.dislikeAria")}
								className="size-7 cursor-pointer rounded-full border-2 border-transparent p-1 transition-all duration-150 hover:border-border">
								<ThumbsDown strokeWidth={1.5} className="size-full text-text-muted/60" />
							</button>
						</menu>
					)}
				</div>

				{message.error && message.error.trim() !== message.content.trim() ? (
					<p dir="rtl" className="w-full text-right text-[12px] text-primary-red">
						{message.error}
					</p>
				) : null}
			</div>
		</div>
	);
}

export default function ChatMessage(props: MessageProps) {
	if (props.message.role === "user") {
		return <UserMessage {...props} />;
	}
	return <AssistantMessage {...props} />;
}

function resolveMessageStatus(status: MessageObject["status"]): MessageStatus {
	return status ?? "sent";
}
