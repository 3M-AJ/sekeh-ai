import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router";
import {
	BriefcaseBusiness,
	ChevronDown,
	ChevronUp,
	Coins,
	FileText,
	Flag,
	HelpCircle,
	Send,
	SkipForward,
	Square,
	Trash2,
} from "lucide-react";
import { useTranslation } from "react-i18next";

// Components
import Message from "@/apps/user/features/chat/components/ChatMessage";
import NewChatDialog from "@/apps/user/features/chat/components/NewChatDialog";
import ResumeModal from "@/apps/user/features/resume/components/ResumePickerDialog";
import { ChatMessagesSkeleton } from "@/shared/components/feedback/Skeleton";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import {
	isChatModeDisabled,
	modeBadgeVariant,
} from "@/apps/user/features/chat/utils/modeBadge";
import type { ChatMode } from "@/apps/user/features/chat/types";

// Hooks & Services
import { useChatPage } from "@/apps/user/features/chat/hooks";
import {
	chatAPI,
	createIdempotencyKey,
} from "@/apps/user/features/chat/service/chatService";
import { resumeAPI } from "@/apps/user/features/resume/service/resumeService";
import type {
	DraftBilling,
	SendMessagePayload,
} from "@/apps/user/features/chat/types";
import type { CatalogJobItem } from "@/shared/types";
import { toast } from "@/shared/lib/toast";

export default function ChatPage() {
	const { t } = useTranslation("common");
	const {
		chat,
		draft,
		interviewState,
		refetchMessages,
		messagesContainerRef,
		handleMessagesScroll,
		showLoadingMessages,
		showEmptyState,
		welcomeCreatedAt,
		visibleMessages,
		liveAssistantMessage,
		bottomRef,
		handleSubmit: legacySubmit,
		sendMessage,
		textareaRef,
		inputData,
		setInputData,
		error,
		setError,
		isBusy,
		handleResumeSelect: legacyResumeSelect,
		abort,
	} = useChatPage();

	const mode = (chat?.mode ?? "general") as ChatMode;
	const workflowStatus = chat?.workflow_status ?? "active";
	const isDraft = workflowStatus === "draft";
	const isCompleted =
		(mode === "job_search" || mode === "interview") &&
		workflowStatus === "completed";

	if (chat && isChatModeDisabled(mode)) {
		return <Navigate to="/chats" replace />;
	}

	// Local unsent composer memory (not persisted in localStorage)
	const [showResumeTextBox, setShowResumeTextBox] = useState(false);
	const [resumeText, setResumeText] = useState("");
	const [manualJobMode, setManualJobMode] = useState(false);
	const [manualJobTitle, setManualJobTitle] = useState("");
	const [manualJobDescription, setManualJobDescription] = useState("");
	const [expandedPreview, setExpandedPreview] = useState<string | null>(null);
	const [previewContent, setPreviewContent] = useState<Record<string, string>>({});
	const [showJobPicker, setShowJobPicker] = useState(false);
	const [catalogJobs, setCatalogJobs] = useState<CatalogJobItem[]>([]);
	const [catalogQuery, setCatalogQuery] = useState("");
	const [updatedBilling, setUpdatedBilling] = useState<DraftBilling | null>(null);

	const resumeAttachment = draft?.attachments.find((a) => a.type === "resume") ?? null;
	const jobAttachment = draft?.attachments.find((a) => a.type === "job") ?? null;
	const activeBilling = updatedBilling ?? draft?.billing ?? null;

	// Prefill editable suggested_content once when entering a draft with an attachment
	useEffect(() => {
		if (isDraft && draft?.suggested_content && !inputData) {
			setInputData(draft.suggested_content);
		}
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, [chat?.chat_id, draft?.suggested_content]);

	async function handleTogglePreview(type: "resume" | "job", id: number) {
		const key = `${type}-${id}`;
		if (expandedPreview === key) {
			setExpandedPreview(null);
			return;
		}
		setExpandedPreview(key);
		if (previewContent[key]) return;
		try {
			if (type === "resume") {
				const res = await resumeAPI.getResumeById(id);
				setPreviewContent((prev) => ({ ...prev, [key]: res.data.content }));
			} else {
				const res = await chatAPI.getCatalogJobById(id);
				setPreviewContent((prev) => ({
					...prev,
					[key]: res.data.job.description || res.data.job.title,
				}));
			}
		} catch {
			toast.error(t("chat.resumeUnavailable"));
		}
	}

	async function handleDraftAttachmentUpdate(patch: {
		resume_id?: number | null;
		job_id?: number | null;
	}) {
		if (!chat || !draft) return;
		try {
			await chatAPI.updateDraft({
				chatId: chat.chat_id,
				payload: { draft_version: draft.version, ...patch },
			});
			if (patch.resume_id) {
				setResumeText("");
				setShowResumeTextBox(false);
			}
			if (patch.job_id) {
				setManualJobMode(false);
				setManualJobTitle("");
				setManualJobDescription("");
				setShowJobPicker(false);
			}
			setError("");
			await refetchMessages();
		} catch {
			await refetchMessages();
			toast.error(t("chat.draftUpdateFailed", { defaultValue: "به‌روزرسانی پیش‌نویس با خطا مواجه شد." }));
		}
	}

	async function loadCatalogJobs(queryText = "") {
		try {
			const res = await chatAPI.listCatalogJobs({ q: queryText, page: 1, per_page: 12 });
			setCatalogJobs(res.data.jobs);
		} catch {
			toast.error(t("chat.loadJobsFailed", { defaultValue: "دریافت لیست آگهی‌ها با خطا مواجه شد." }));
		}
	}

	async function sendSpecialized(payload: SendMessagePayload) {
		if (!chat || isBusy) return;
		setError("");
		const result = await sendMessage(payload, {
			requireIdempotencyKey: true,
			idempotencyKey: createIdempotencyKey(mode),
		});

		if (!result.success) {
			if (result.errorKey === "billing.priceChanged" && result.errorData?.billing) {
				setUpdatedBilling(result.errorData.billing as DraftBilling);
			}
			if (
				result.errorKey === "jobsearch.draftVersionConflict" ||
				result.errorKey === "interview.draftVersionConflict" ||
				result.errorKey === "chat.draftVersionConflict" ||
				result.errorKey === "interview.staleQuestion"
			) {
				await refetchMessages();
			}
			if (result.error) setError(result.error);
			return;
		}

		setUpdatedBilling(null);
		setInputData("");
		setResumeText("");
		setShowResumeTextBox(false);
		setManualJobTitle("");
		setManualJobDescription("");
		setManualJobMode(false);
	}

	async function handleFormSubmit() {
		if (isBusy || isCompleted) return;

		if (mode === "general") {
			await legacySubmit();
			return;
		}

		if (mode === "resume_builder") {
			const trimmed = inputData.trim();
			if (!trimmed) {
				setError(t("chat.emptyMessage"));
				return;
			}
			await sendSpecialized({ action: "message", content: trimmed });
			return;
		}

		if (mode === "job_search" && isDraft && draft) {
			const payload: SendMessagePayload = {
				action: "start",
				draft_version: draft.version,
				...(inputData.trim() ? { content: inputData.trim() } : {}),
				...(resumeText.trim() ? { resume_text: resumeText.trim() } : {}),
				...(activeBilling?.enabled && activeBilling.price_token
					? { price_token: activeBilling.price_token }
					: {}),
			};
			await sendSpecialized(payload);
			return;
		}

		if (mode === "interview") {
			if (isDraft && draft) {
				const payload: SendMessagePayload = {
					action: "start",
					draft_version: draft.version,
					...(inputData.trim() ? { content: inputData.trim() } : {}),
					...(resumeText.trim() ? { resume_text: resumeText.trim() } : {}),
					...(manualJobMode
						? {
								manual_job: {
									title: manualJobTitle.trim(),
									description: manualJobDescription.trim(),
								},
							}
						: {}),
				};
				await sendSpecialized(payload);
				return;
			}

			if (workflowStatus === "in_progress" && interviewState?.current_question_id) {
				const trimmed = inputData.trim();
				if (!trimmed) {
					setError(t("chat.emptyMessage"));
					return;
				}
				await sendSpecialized({
					action: "answer",
					question_id: interviewState.current_question_id,
					content: trimmed,
				});
			}
		}
	}

	const composerPlaceholder =
		mode === "job_search"
			? t("chat.jobSearchPlaceholder", {
					defaultValue: "رزومه خود را جای‌گذاری کنید یا بگویید به دنبال چه شغلی هستید...",
				})
			: mode === "resume_builder"
				? t("chat.resumeBuilderPlaceholder", {
						defaultValue: "عنوان شغلی هدف، مهارت‌ها یا سوابق خود را بنویسید...",
					})
				: mode === "interview"
					? isDraft
						? t("chat.interviewDraftPlaceholder", {
								defaultValue: "یادداشت اختیاری قبل از شروع مصاحبه...",
							})
						: t("chat.interviewAnswerPlaceholder", {
								defaultValue: "پاسخ خود به سوال مصاحبه را بنویسید...",
							})
					: t("chat.composerPlaceholder");

	return (
		<div className="relative flex h-full flex-col">
			{/* Header bar with Back + Mode badge + title */}
			<menu className="flex flex-wrap items-center gap-2 border-b border-border/60 bg-background/80 px-4 py-2.5">
				<Link
					to="/chats"
					className="group flex items-center justify-center gap-1 rounded-lg border-2 border-primary-action bg-surface px-3 py-0.5 transition-all duration-150 hover:bg-primary-action">
					<p className="text-[14px] font-semibold text-primary-action transition-all duration-150 group-hover:text-background">
						{t("chat.back")}
					</p>
				</Link>

				<div dir="rtl" className="flex min-w-0 items-center gap-2">
					<Badge variant={modeBadgeVariant(mode)} className="text-xs">
						{t(`chat.modes.${mode}.title`, { defaultValue: mode })}
					</Badge>
					{chat?.title ? (
						<span className="max-w-52 truncate text-sm font-semibold text-primary-text">
							{chat.title}
						</span>
					) : null}
				</div>
			</menu>

			{/* Messages stream */}
			<div
				ref={messagesContainerRef}
				dir="ltr"
				onScroll={handleMessagesScroll}
				className="scrollbar-gray flex h-full flex-col gap-8 overflow-y-auto px-5 pb-5 pt-5 md:px-[18%]">
				{showLoadingMessages ? <ChatMessagesSkeleton /> : null}
				{showEmptyState ? (
					<Message
						message={{
							message_id: "welcome-message",
							role: "assistant",
							content: t("chat.welcomeMessage"),
							created_at: welcomeCreatedAt,
							status: "sent",
						}}
					/>
				) : null}

				{/* Local non-persisted mode guidance before first Send */}
				{!showLoadingMessages &&
				visibleMessages.length === 0 &&
				mode !== "general" &&
				draft?.guidance ? (
					<div
						dir="rtl"
						className="rounded-xl border border-border bg-surface p-4 text-sm leading-relaxed text-primary-text">
						<p className="font-semibold text-accent">
							{t(`chat.modes.${mode}.title`, { defaultValue: mode })}
						</p>
						<p className="mt-1 text-text-muted">{draft.guidance}</p>
					</div>
				) : null}

				{visibleMessages.map((message) => (
					<Message
						key={message.message_id}
						message={message}
						sourceSearchChatId={mode === "job_search" ? chat?.chat_id : undefined}
						canConfirmResume={
							mode === "resume_builder" &&
							workflowStatus === "awaiting_confirmation"
						}
						isBusy={isBusy}
						onConfirmResume={() =>
							void sendSpecialized({ action: "confirm_resume" })
						}
					/>
				))}

				{liveAssistantMessage ? (
					<Message
						key={liveAssistantMessage.message_id}
						message={liveAssistantMessage}
						sourceSearchChatId={mode === "job_search" ? chat?.chat_id : undefined}
					/>
				) : null}
				<div ref={bottomRef} />
			</div>

			{/* Completed banner for single-run job_search or completed interview */}
			{isCompleted ? (
				<div
					dir="rtl"
					className="mx-5 mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface p-4 md:mx-[18%]">
					<p className="text-sm text-primary-text">
						{mode === "job_search"
							? t("chat.searchCompletedNote", {
									defaultValue: "این جستجوی شغل پایان یافته است. برای جستجوی جدید، یک چت جدید بسازید.",
								})
							: t("chat.interviewCompletedNote", {
									defaultValue: "این مصاحبه آزمایشی به پایان رسیده است. برای تمرین دوباره، یک چت جدید بسازید.",
								})}
					</p>
					<NewChatDialog />
				</div>
			) : (
				<form
					id="chat-input"
					onSubmit={(event: FormEvent<HTMLFormElement>) => {
						event.preventDefault();
						void handleFormSubmit();
					}}
					className="mx-5 mb-5 mt-2 flex flex-col gap-3 rounded-xl border border-border bg-background p-3 shadow-lg shadow-border transition-all duration-150 md:mx-[18%]">
					{/* Draft attachments & controls for job_search / interview */}
					{isDraft && (mode === "job_search" || mode === "interview") ? (
						<div dir="rtl" className="flex flex-col gap-2 border-b border-border/70 pb-3">
							{/* Active saved attachments with expandable previews */}
							{jobAttachment ? (
								<div className="rounded-lg border border-border bg-surface p-2.5 text-xs">
									<div className="flex items-center justify-between gap-2">
										<span className="font-semibold text-primary-text">
											آگهی انتخاب‌شده: {jobAttachment.title}
											{jobAttachment.company_name ? ` — ${jobAttachment.company_name}` : ""}
										</span>
										<div className="flex items-center gap-1">
											<button
												type="button"
												onClick={() => void handleTogglePreview("job", jobAttachment.id)}
												className="cursor-pointer rounded p-1 text-accent hover:bg-background">
												{expandedPreview === `job-${jobAttachment.id}` ? (
													<ChevronUp className="size-4" />
												) : (
													<ChevronDown className="size-4" />
												)}
											</button>
											<button
												type="button"
												onClick={() => void handleDraftAttachmentUpdate({ job_id: null })}
												aria-label="حذف آگهی"
												className="cursor-pointer rounded p-1 text-primary-red hover:bg-background">
												<Trash2 className="size-4" />
											</button>
										</div>
									</div>
									{expandedPreview === `job-${jobAttachment.id}` ? (
										<pre className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap font-sans text-xs text-text-muted">
											{previewContent[`job-${jobAttachment.id}`] || "..."}
										</pre>
									) : null}
								</div>
							) : null}

							{resumeAttachment ? (
								<div className="rounded-lg border border-border bg-surface p-2.5 text-xs">
									<div className="flex items-center justify-between gap-2">
										<span className="font-semibold text-primary-text">
											رزومه انتخاب‌شده: {resumeAttachment.title}
										</span>
										<div className="flex items-center gap-1">
											<button
												type="button"
												onClick={() => void handleTogglePreview("resume", resumeAttachment.id)}
												className="cursor-pointer rounded p-1 text-accent hover:bg-background">
												{expandedPreview === `resume-${resumeAttachment.id}` ? (
													<ChevronUp className="size-4" />
												) : (
													<ChevronDown className="size-4" />
												)}
											</button>
											<button
												type="button"
												onClick={() => void handleDraftAttachmentUpdate({ resume_id: null })}
												aria-label="حذف رزومه"
												className="cursor-pointer rounded p-1 text-primary-red hover:bg-background">
												<Trash2 className="size-4" />
											</button>
										</div>
									</div>
									{expandedPreview === `resume-${resumeAttachment.id}` ? (
										<pre className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap font-sans text-xs text-text-muted">
											{previewContent[`resume-${resumeAttachment.id}`] || "..."}
										</pre>
									) : null}
								</div>
							) : null}

							{/* Draft action toolbar */}
							<div className="flex flex-wrap items-center gap-2">
								{mode === "interview" && !jobAttachment ? (
									<>
										<Button
											type="button"
											variant="outline"
											size="sm"
											onClick={() => {
												const next = !showJobPicker;
												setShowJobPicker(next);
												if (next) {
													setManualJobMode(false);
													void loadCatalogJobs(catalogQuery);
												}
											}}>
											<BriefcaseBusiness className="size-4" />
											<span>انتخاب از آگهی‌های موجود</span>
										</Button>
										<Button
											type="button"
											variant={manualJobMode ? "primary" : "outline"}
											size="sm"
											onClick={() => {
												setManualJobMode((v) => !v);
												setShowJobPicker(false);
											}}>
											<span>ورود دستی آگهی شغلی</span>
										</Button>
									</>
								) : null}

								{!resumeAttachment ? (
									<Button
										type="button"
										variant={showResumeTextBox ? "primary" : "outline"}
										size="sm"
										onClick={() => setShowResumeTextBox((v) => !v)}>
										<FileText className="size-4" />
										<span>افزودن متن رزومه</span>
									</Button>
								) : null}

								{mode === "job_search" && activeBilling ? (
									<span className="ms-auto flex items-center gap-1 rounded-full bg-surface px-2.5 py-1 text-xs font-medium text-text-muted">
										<Coins className="size-3.5 text-accent" />
										{activeBilling.enabled
											? `هزینه جستجو: ${activeBilling.cost_coins} سکه`
											: activeBilling.enabled === false
												? "جستجو رایگان (حالت آزمایشی)"
												: "تعرفه پیکربندی نشده"}
									</span>
								) : null}
							</div>

							{/* Catalog Job Picker */}
							{mode === "interview" && showJobPicker && !jobAttachment ? (
								<div className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-2.5">
									<div className="flex gap-2">
										<input
											type="text"
											value={catalogQuery}
											onChange={(e) => setCatalogQuery(e.target.value)}
											placeholder="جستجوی عنوان شغل یا شرکت..."
											className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-primary-text"
										/>
										<Button
											type="button"
											size="sm"
											variant="outline"
											onClick={() => void loadCatalogJobs(catalogQuery)}>
											جستجو
										</Button>
									</div>
									<div className="flex max-h-44 flex-col gap-1.5 overflow-y-auto">
										{catalogJobs.length === 0 ? (
											<p className="text-xs text-text-muted">آگهی یافت نشد؛ می‌توانید آگهی را به‌صورت دستی وارد کنید.</p>
										) : (
											catalogJobs.map((j) => (
												<button
													key={j.job_id}
													type="button"
													onClick={() =>
														void handleDraftAttachmentUpdate({ job_id: j.job_id })
													}
													className="cursor-pointer rounded-lg border border-border bg-background p-2 text-right text-xs hover:border-accent">
													<p className="font-semibold text-primary-text">{j.title}</p>
													<p className="text-text-muted">
														{j.company_name || "—"} {j.location ? `· ${j.location}` : ""}
													</p>
												</button>
											))
										)}
									</div>
								</div>
							) : null}

							{/* Manual Job Entry */}
							{mode === "interview" && manualJobMode && !jobAttachment ? (
								<div className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-2.5">
									<input
										type="text"
										value={manualJobTitle}
										onChange={(e) => setManualJobTitle(e.target.value)}
										placeholder="عنوان شغل (مثلاً آبدارچی اداری)"
										className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm text-primary-text"
									/>
									<textarea
										rows={3}
										value={manualJobDescription}
										onChange={(e) => setManualJobDescription(e.target.value)}
										placeholder="شرح شغل و مسئولیت‌ها را اینجا وارد کنید (لینک به تنهایی کافی نیست)..."
										className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm text-primary-text"
									/>
									<p className="text-[11px] text-text-muted">
										متن دستی فقط در حافظه موقت صفحه نگهداری می‌شود و با تازه‌سازی صفحه پاک می‌شود.
									</p>
								</div>
							) : null}

							{/* Manual Resume Text Attachment */}
							{showResumeTextBox && !resumeAttachment ? (
								<div className="flex flex-col gap-1.5 rounded-lg border border-border bg-surface p-2.5">
									<textarea
										rows={3}
										value={resumeText}
										onChange={(e) => setResumeText(e.target.value)}
										placeholder="متن رزومه خود را اینجا جای‌گذاری کنید (به صورت خودکار در «رزومه‌های من» ذخیره نمی‌شود)..."
										className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-sm text-primary-text"
									/>
									<p className="text-[11px] text-text-muted">
										متن رزومه محرمانه است و برای کارفرما ارسال نمی‌شود.
									</p>
								</div>
							) : null}
						</div>
					) : null}

					{/* In-progress Mock Interview controls */}
					{mode === "interview" &&
					workflowStatus === "in_progress" &&
					interviewState?.current_question_id ? (
						<div
							dir="rtl"
							className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-2 text-xs">
							<span className="font-semibold text-accent">
								سوال {interviewState.main_question_number} از{" "}
								{interviewState.total_main_questions}
								{interviewState.is_followup ? " (پیگیری)" : ""}
							</span>
							<div className="flex flex-wrap items-center gap-1.5">
								<Button
									type="button"
									variant="outline"
									size="sm"
									disabled={isBusy}
									onClick={() =>
										void sendSpecialized({
											action: "clarify",
											question_id: interviewState.current_question_id ?? undefined,
											content: "لطفاً این سوال را شفاف‌تر توضیح دهید.",
										})
									}>
									<HelpCircle className="size-3.5" />
									<span>شفاف‌سازی</span>
								</Button>
								<Button
									type="button"
									variant="outline"
									size="sm"
									disabled={isBusy}
									onClick={() =>
										void sendSpecialized({
											action: "skip",
											question_id: interviewState.current_question_id ?? undefined,
										})
									}>
									<SkipForward className="size-3.5" />
									<span>رد کردن سوال</span>
								</Button>
								<Button
									type="button"
									variant="outline"
									size="sm"
									disabled={isBusy}
									onClick={() => void sendSpecialized({ action: "finish" })}>
									<Flag className="size-3.5" />
									<span>پایان و گزارش</span>
								</Button>
							</div>
						</div>
					) : null}

					{error ? (
						<p dir="rtl" className="text-right text-xs font-medium text-primary-red">
							{error}
						</p>
					) : null}

					{/* Composer input row */}
					<div dir="rtl" className="flex items-end gap-2.5">
						<textarea
							ref={textareaRef}
							rows={1}
							value={inputData}
							disabled={isBusy}
							placeholder={composerPlaceholder}
							onChange={(event) => {
								setInputData(event.target.value);
								if (error) setError("");
							}}
							onKeyDown={(event) => {
								if (event.key === "Enter" && !event.shiftKey) {
									event.preventDefault();
									if (!isBusy) void handleFormSubmit();
								}
							}}
							className="h-auto min-h-10 w-full resize-none overflow-hidden rounded-lg px-2 py-2 text-[17px] text-primary-text outline-0 placeholder:font-medium placeholder:text-text-muted disabled:cursor-not-allowed disabled:opacity-60"
						/>
						<div className="flex shrink-0 items-center gap-2">
							{mode === "general" ? (
								<ResumeModal onSelectResume={legacyResumeSelect} />
							) : isDraft && (mode === "job_search" || mode === "interview") ? (
								<ResumeModal
									onSelectResume={(rid) =>
										void handleDraftAttachmentUpdate({ resume_id: Number(rid) })
									}
								/>
							) : null}
							<button
								form="chat-input"
								type={isBusy ? "button" : "submit"}
								onClick={() => {
									if (isBusy) abort();
								}}
								aria-label={isBusy ? t("chat.stopAria") : t("chat.sendAria")}
								className="flex size-10 cursor-pointer items-center justify-center rounded-full bg-accent transition-all duration-150 hover:bg-accent-hover">
								{isBusy ? (
									<Square strokeWidth={1.5} className="size-4 text-white" />
								) : (
									<Send
										id="sendIcon"
										strokeWidth={1.5}
										className="me-px mt-0.5 size-4 -rotate-90 text-white"
									/>
								)}
							</button>
						</div>
					</div>
				</form>
			)}
		</div>
	);
}
