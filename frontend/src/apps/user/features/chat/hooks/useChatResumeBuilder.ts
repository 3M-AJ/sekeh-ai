import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";

import { chatAPI } from "@/apps/user/features/chat/service/chatService";
import type { ResumeSchema } from "@/apps/user/features/resume-builder/types";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { toast } from "@/shared/lib/toast";

interface UseChatResumeBuilderOptions {
	chatId: number | undefined;
	refetchMessages: () => Promise<unknown>;
}

export function useChatResumeBuilder({
	chatId,
	refetchMessages,
}: UseChatResumeBuilderOptions) {
	const { t } = useTranslation(["common", "toasts"]);
	const [mobileShowResumePanel, setMobileShowResumePanel] = useState(false);
	const [downloadingFormat, setDownloadingFormat] = useState<
		"json" | "pdf" | "docx" | null
	>(null);

	const { mutateAsync: saveResumeFormMutation, isPending: isSavingResumeForm } =
		useCustomMutation(
			({ id, data }: { id: number; data: ResumeSchema }) =>
				chatAPI.updateResumeBuilderData(id, data),
			{
				onSuccess: async () => {
					await refetchMessages();
					toast.success(t("toasts:resumeBuilder.success.formSaved"));
				},
			},
		);

	const handleSaveResumeForm = useCallback(
		async (updated: ResumeSchema) => {
			if (!chatId) return;
			await saveResumeFormMutation({ id: chatId, data: updated });
		},
		[chatId, saveResumeFormMutation],
	);

	const handleExportResume = useCallback(
		async (format: "json" | "pdf" | "docx") => {
			if (!chatId || downloadingFormat) return;
			setDownloadingFormat(format);
			try {
				if (format === "json") {
					await chatAPI.exportChatResumeJson(chatId);
				} else {
					await chatAPI.downloadChatResumeFile(chatId, format);
				}
			} catch {
				toast.error(t("toasts:resumeBuilder.error.exportFailed"));
			} finally {
				setDownloadingFormat(null);
			}
		},
		[chatId, downloadingFormat, t],
	);

	return {
		mobileShowResumePanel,
		setMobileShowResumePanel,
		isSavingResumeForm,
		downloadingFormat,
		handleSaveResumeForm,
		handleExportResume,
	};
}
