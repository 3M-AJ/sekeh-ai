import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

// Types
import type {
	DraftBilling,
	SendMessagePayload,
} from "@/apps/user/features/chat/types";
import type { ChatMode } from "@/apps/user/features/chat/types";
import type { UseChatMessagesReturn } from "./useChatMessages";
import type { UseChatComposerReturn } from "./useChatComposer";

// Services
import {
	chatAPI,
	createIdempotencyKey,
} from "@/apps/user/features/chat/service/chatService";
import { resumeAPI } from "@/apps/user/features/resume/service/resumeService";

// Hooks
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

interface UseChatDraftControlsOptions {
	messages: UseChatMessagesReturn;
	composer: UseChatComposerReturn;
}

export function useChatDraftControls({
	messages,
	composer,
}: UseChatDraftControlsOptions) {
	const { t } = useTranslation("common");
	const {
		chat,
		draft,
		interviewState,
		refetchMessages,
		isBusy,
		sendMessage,
	} = messages;
	const { inputData, setInputData, error, setError, handleSubmit: legacySubmit } =
		composer;

	const mode = (chat?.mode ?? "general") as ChatMode;
	const workflowStatus = chat?.workflow_status ?? "active";
	const isDraft = workflowStatus === "draft";
	const isCompleted =
		(mode === "job_search" || mode === "interview") &&
		workflowStatus === "completed";

	const [showResumeTextBox, setShowResumeTextBox] = useState(false);
	const [resumeText, setResumeText] = useState("");
	const [manualJobMode, setManualJobMode] = useState(false);
	const [manualJobTitle, setManualJobTitle] = useState("");
	const [manualJobDescription, setManualJobDescription] = useState("");
	const [expandedPreview, setExpandedPreview] = useState<string | null>(null);
	const [previewContent, setPreviewContent] = useState<Record<string, string>>(
		{},
	);
	const [showJobPicker, setShowJobPicker] = useState(false);
	const [catalogQuery, setCatalogQuery] = useState("");
	const [catalogSearch, setCatalogSearch] = useState("");
	const [updatedBilling, setUpdatedBilling] = useState<DraftBilling | null>(
		null,
	);

	const resumeAttachment =
		draft?.attachments.find((a) => a.type === "resume") ?? null;
	const jobAttachment =
		draft?.attachments.find((a) => a.type === "job") ?? null;
	const activeBilling = updatedBilling ?? draft?.billing ?? null;

	useEffect(() => {
		if (isDraft && draft?.suggested_content && !inputData) {
			setInputData(draft.suggested_content);
		}
		// Prefill once when draft guidance arrives for this chat.
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, [chat?.chat_id, draft?.suggested_content]);

	const { data: catalogData } = useCustomQuery(
		() =>
			chatAPI.listCatalogJobs({
				q: catalogSearch,
				page: 1,
				per_page: 12,
			}),
		{
			queryKey: ["catalogJobs", catalogSearch],
			enabled: showJobPicker,
			suppressErrorToast: true,
		},
	);
	const catalogJobs = catalogData?.data.jobs ?? [];

	const draftUpdateMutation = useCustomMutation(chatAPI.updateDraft, {
		onSuccess: (_data, variables) => {
			const patch = variables.payload;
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
			void refetchMessages();
		},
		onError: () => {
			void refetchMessages();
		},
	});

	const previewMutation = useCustomMutation(
		async (vars: { type: "resume" | "job"; id: number }) => {
			if (vars.type === "resume") {
				const res = await resumeAPI.getResumeById(vars.id);
				return { key: `resume-${vars.id}`, content: res.data.content };
			}
			const res = await chatAPI.getCatalogJobById(vars.id);
			return {
				key: `job-${vars.id}`,
				content: res.data.job.description || res.data.job.title,
			};
		},
		{
			suppressErrorToast: true,
			onSuccess: (result) => {
				setPreviewContent((prev) => ({
					...prev,
					[result.key]: result.content,
				}));
			},
		},
	);

	function handleTogglePreview(type: "resume" | "job", id: number) {
		const key = `${type}-${id}`;
		if (expandedPreview === key) {
			setExpandedPreview(null);
			return;
		}
		setExpandedPreview(key);
		if (previewContent[key]) return;
		previewMutation.mutate({ type, id });
	}

	function handleDraftAttachmentUpdate(patch: {
		resume_id?: number | null;
		job_id?: number | null;
	}) {
		if (!chat || !draft) return;
		draftUpdateMutation.mutate({
			chatId: chat.chat_id,
			payload: { draft_version: draft.version, ...patch },
		});
	}

	function loadCatalogJobs(queryText = "") {
		setCatalogSearch(queryText);
		setShowJobPicker(true);
	}

	async function sendSpecialized(payload: SendMessagePayload) {
		if (!chat || isBusy) return;
		setError("");
		const result = await sendMessage(payload, {
			requireIdempotencyKey: true,
			idempotencyKey: createIdempotencyKey(mode),
		});

		if (!result.success) {
			if (
				result.errorKey === "billing.priceChanged" &&
				result.errorData?.billing
			) {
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

			if (
				workflowStatus === "in_progress" &&
				interviewState?.current_question_id
			) {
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
					defaultValue:
						"رزومه خود را جای‌گذاری کنید یا بگویید به دنبال چه شغلی هستید...",
				})
			: mode === "resume_builder"
				? t("chat.resumeBuilderPlaceholder", {
						defaultValue:
							"عنوان شغلی هدف، مهارت‌ها یا سوابق خود را بنویسید...",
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

	return {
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
	};
}

export type UseChatDraftControlsReturn = ReturnType<typeof useChatDraftControls>;
