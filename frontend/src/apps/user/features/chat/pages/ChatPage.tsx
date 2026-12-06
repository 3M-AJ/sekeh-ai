import { useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router";
import {
	BriefcaseBusiness,
	ChevronDown,
	ChevronUp,
	Coins,
	FileText,
	Flag,
	HelpCircle,
	MessageSquare,
	PanelLeft,
	Send,
	SkipForward,
	Square,
	Trash2,
} from "lucide-react";
import { useTranslation } from "react-i18next";

// Components
import Message from "@/apps/user/features/chat/components/ChatMessage";
import NewChatDialog from "@/apps/user/features/chat/components/NewChatDialog";
import ResumeBuilderSidePanel from "@/apps/user/features/chat/components/ResumeBuilderSidePanel";
import ResumeModal from "@/apps/user/features/resume/components/ResumePickerDialog";
import { ChatMessagesSkeleton } from "@/shared/components/feedback/Skeleton";
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";
import {
	isChatModeDisabled,
	modeBadgeVariant,
} from "@/apps/user/features/chat/utils/modeBadge";
import { chatAPI } from "@/apps/user/features/chat/service/chatService";
import { toPersianDigits } from "@/apps/user/features/resume-builder/hooks/useResumeBuilder";
import type { ResumeSchema } from "@/apps/user/features/resume-builder/types";
import { cn } from "@/shared/lib/cn";
import { toast } from "@/shared/lib/toast";

// Hooks
import { useChatPage } from "@/apps/user/features/chat/hooks";

export default function ChatPage() {
	const { t } = useTranslation("common");
	const {
		chat,
		draft,
		messagesContainerRef,
		handleMessagesScroll,
		showLoadingMessages,
		showEmptyState,
		welcomeCreatedAt,
		visibleMessages,
		liveAssistantMessage,
		bottomRef,
		textareaRef,
		isBusy,
		handleResumeSelect: legacyResumeSelect,
		abort,
		mode,
		workflowStatus,
		isDraft,
		isCompleted,
		showResumeTextBox,
		setShowResumeTextBox,
		resumeText,
		setResumeText,
		manualJobMode,
		setManualJobMode,
		manualJobTitle,
		setManualJobTitle,
		manualJobDescription,
		setManualJobDescription,
		expandedPreview,
		previewContent,
		showJobPicker,
		setShowJobPicker,
		catalogQuery,
		setCatalogQuery,
		catalogJobs,
		resumeAttachment,
		jobAttachment,
		activeBilling,
		interviewState,
		resumeBuilderState,
		refetchMessages,
		composerPlaceholder,
		error,
		setError,
		inputData,
		setInputData,
		handleTogglePreview,
		handleDraftAttachmentUpdate,
		loadCatalogJobs,
		sendSpecialized,
		handleFormSubmit,
	} = useChatPage();

	const [mobileShowResumePanel, setMobileShowResumePanel] = useState(false);
	const [isSavingResumeForm, setIsSavingResumeForm] = useState(false);
	const [downloadingFormat, setDownloadingFormat] = useState<
		"json" | "pdf" | "docx" | null
	>(null);

	if (chat && isChatModeDisabled(mode)) {
		return <Navigate to="/chats" replace />;
	}

	const isResumeBuilderMode = mode === "resume_builder";

	async function handleSaveResumeForm(updated: ResumeSchema) {
		if (!chat) return;
		setIsSavingResumeForm(true);
		try {
			await chatAPI.updateResumeBuilderData(chat.chat_id, updated);
			await refetchMessages();
			toast.success("تغییرات رزومه ذخیره و درصد تکمیل به‌روزرسانی شد.");
		} catch {
			toast.error("خطا در ذخیره تغییرات فرم رزومه. مقادیر واردشده را بررسی کنید.");
		} finally {
			setIsSavingResumeForm(false);
		}
	}

	async function handleExportResume(format: "json" | "pdf" | "docx") {
		if (!chat || downloadingFormat) return;
		setDownloadingFormat(format);
		try {
			if (format === "json") {
				await chatAPI.exportChatResumeJson(chat.chat_id);
			} else {
				await chatAPI.downloadChatResumeFile(chat.chat_id, format);
			}
		} catch {
			toast.error("دریافت فایل رزومه با خطا مواجه شد.");
		} finally {
			setDownloadingFormat(null);
		}
	}

	return (
		<div className="relative flex h-full flex-col overflow-hidden">
			{/* Header bar with Back + Mode badge + title */}
			<menu className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 bg-background/80 px-4 py-2.5">
				<div className="flex flex-wrap items-center gap-2">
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
				</div>

				{isResumeBuilderMode ? (
					<button
						type="button"
						onClick={() => setMobileShowResumePanel((v) => !v)}
						className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1 text-xs font-semibold text-primary-text hover:border-accent lg:hidden">
						{mobileShowResumePanel ? (
							<>
								<MessageSquare className="size-3.5 text-accent" />
								<span>بازگشت به گفتگو</span>
							</>
						) : (
							<>
								<PanelLeft className="size-3.5 text-accent" />
								<span>
									وضعیت و فرم رزومه (
									{toPersianDigits(
										Math.round(resumeBuilderState?.coverage_score ?? 0),
									)}
									٪)
								</span>
							</>
						)}
					</button>
				) : null}
			</menu>

			<div
				className={cn(
					"min-h-0 flex-1 overflow-hidden",
					isResumeBuilderMode
						? "grid grid-cols-1 lg:grid-cols-12"
						: "flex flex-col",
				)}>
				{/* Chat Column */}
				<div
					className={cn(
						"flex min-h-0 flex-col overflow-hidden",
						isResumeBuilderMode
							? cn("lg:col-span-7", mobileShowResumePanel ? "hidden lg:flex" : "flex")
							: "h-full flex-1",
					)}>
			{/* Messages stream */}
			<div
				ref={messagesContainerRef}
				dir="ltr"
				onScroll={handleMessagesScroll}
				className={cn(
					"scrollbar-gray flex h-full flex-col gap-8 overflow-y-auto px-5 pb-5 pt-5",
					isResumeBuilderMode ? "md:px-6" : "md:px-[18%]",
				)}>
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

				{!showLoadingMessages &&
				visibleMessages.length === 0 &&
				isResumeBuilderMode ? (
					<Message
						message={{
							message_id: "resume-builder-welcome",
							role: "assistant",
							content:
								"سلام! برای شروع، هر چیزی درباره‌ی سابقه‌ی کاری، تحصیلات یا مهارت‌هایت می‌دانی همین‌جا بنویس. من اطلاعاتت را ساخت‌یافته می‌کنم، درصد تکمیل هر بخش را نشان می‌دهم و می‌توانی هر زمان از فرم کناری هم ویرایش کنی.",
							created_at: welcomeCreatedAt,
							status: "sent",
						}}
					/>
				) : null}

				{!showLoadingMessages &&
				visibleMessages.length === 0 &&
				mode !== "general" &&
				!isResumeBuilderMode &&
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
									defaultValue:
										"این جستجوی شغل پایان یافته است. برای جستجوی جدید، یک چت جدید بسازید.",
								})
							: t("chat.interviewCompletedNote", {
									defaultValue:
										"این مصاحبه آزمایشی به پایان رسیده است. برای تمرین دوباره، یک چت جدید بسازید.",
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
					className={cn(
						"mx-5 mb-5 mt-2 flex flex-col gap-3 rounded-xl border border-border bg-background p-3 shadow-lg shadow-border transition-all duration-150",
						isResumeBuilderMode ? "md:mx-6" : "md:mx-[18%]",
					)}>
					{/* Draft attachments & controls for job_search / interview */}
					{isDraft && (mode === "job_search" || mode === "interview") ? (
						<div dir="rtl" className="flex flex-col gap-2 border-b border-border/70 pb-3">
							{jobAttachment ? (
								<div className="rounded-lg border border-border bg-surface p-2.5 text-xs">
									<div className="flex items-center justify-between gap-2">
										<span className="font-semibold text-primary-text">
											آگهی انتخاب‌شده: {jobAttachment.title}
											{jobAttachment.company_name
												? ` — ${jobAttachment.company_name}`
												: ""}
										</span>
										<div className="flex items-center gap-1">
											<button
												type="button"
												onClick={() =>
													void handleTogglePreview("job", jobAttachment.id)
												}
												className="cursor-pointer rounded p-1 text-accent hover:bg-background">
												{expandedPreview === `job-${jobAttachment.id}` ? (
													<ChevronUp className="size-4" />
												) : (
													<ChevronDown className="size-4" />
												)}
											</button>
											<button
												type="button"
												onClick={() =>
													void handleDraftAttachmentUpdate({ job_id: null })
												}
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
												onClick={() =>
													void handleTogglePreview(
														"resume",
														resumeAttachment.id,
													)
												}
												className="cursor-pointer rounded p-1 text-accent hover:bg-background">
												{expandedPreview ===
												`resume-${resumeAttachment.id}` ? (
													<ChevronUp className="size-4" />
												) : (
													<ChevronDown className="size-4" />
												)}
											</button>
											<button
												type="button"
												onClick={() =>
													void handleDraftAttachmentUpdate({
														resume_id: null,
													})
												}
												aria-label="حذف رزومه"
												className="cursor-pointer rounded p-1 text-primary-red hover:bg-background">
												<Trash2 className="size-4" />
											</button>
										</div>
									</div>
									{expandedPreview === `resume-${resumeAttachment.id}` ? (
										<pre className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap font-sans text-xs text-text-muted">
											{previewContent[`resume-${resumeAttachment.id}`] ||
												"..."}
										</pre>
									) : null}
								</div>
							) : null}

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
											variant={manualJobMode ? "default" : "outline"}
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
										variant={showResumeTextBox ? "default" : "outline"}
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
											<p className="text-xs text-text-muted">
												آگهی یافت نشد؛ می‌توانید آگهی را به‌صورت دستی وارد کنید.
											</p>
										) : (
											catalogJobs.map((j) => (
												<button
													key={j.job_id}
													type="button"
													onClick={() =>
														void handleDraftAttachmentUpdate({
															job_id: j.job_id,
														})
													}
													className="cursor-pointer rounded-lg border border-border bg-background p-2 text-right text-xs hover:border-accent">
													<p className="font-semibold text-primary-text">
														{j.title}
													</p>
													<p className="text-text-muted">
														{j.company_name || "—"}{" "}
														{j.location ? `· ${j.location}` : ""}
													</p>
												</button>
											))
										)}
									</div>
								</div>
							) : null}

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
										متن دستی فقط در حافظه موقت صفحه نگهداری می‌شود و با تازه‌سازی
										صفحه پاک می‌شود.
									</p>
								</div>
							) : null}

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
											question_id:
												interviewState.current_question_id ?? undefined,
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
											question_id:
												interviewState.current_question_id ?? undefined,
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
						<p
							dir="rtl"
							className="text-right text-xs font-medium text-primary-red">
							{error}
						</p>
					) : null}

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
							) : isResumeBuilderMode ? (
								<ResumeModal
									onSelectResume={(rid) =>
										void sendSpecialized({
											action: "message",
											import_resume_id: Number(rid),
										})
									}
								/>
							) : isDraft && (mode === "job_search" || mode === "interview") ? (
								<ResumeModal
									onSelectResume={(rid) =>
										void handleDraftAttachmentUpdate({
											resume_id: Number(rid),
										})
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
					{isResumeBuilderMode ? (
						<div
							dir="rtl"
							className="flex items-center justify-between text-[11px] text-text-muted">
							<span>
								برای خط جدید Shift+Enter و برای ارسال Enter بزنید
							</span>
							<span>
								{toPersianDigits(inputData.length)} / ۲۰۰۰۰
							</span>
						</div>
					) : null}
				</form>
			)}
				</div>

				{/* Resume Builder Side Panel (Coverage %, 5-Node Breakdown, Deficiencies, Forms & Preview) */}
				{isResumeBuilderMode ? (
					<div
						className={cn(
							"min-h-0 overflow-hidden lg:col-span-5 lg:block",
							mobileShowResumePanel ? "block h-full" : "hidden",
						)}>
						<ResumeBuilderSidePanel
							state={resumeBuilderState}
							isBusy={isBusy}
							isSavingForm={isSavingResumeForm}
							downloadingFormat={downloadingFormat}
							onSaveForm={handleSaveResumeForm}
							onConfirmResume={(title) =>
								void sendSpecialized({
									action: "confirm_resume",
									...(title ? { title } : {}),
								})
							}
							onExportJson={() => void handleExportResume("json")}
							onExportPdf={() => void handleExportResume("pdf")}
							onExportDocx={() => void handleExportResume("docx")}
						/>
					</div>
				) : null}
			</div>
		</div>
	);
}
