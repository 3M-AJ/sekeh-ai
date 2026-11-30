import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";

// Services
import {
	resumeAPI,
	type ResumeFormObject,
	type ResumeItem,
} from "@/apps/user/features/resume/service/resumeService";
import {
	chatAPI,
	createIdempotencyKey,
} from "@/apps/user/features/chat/service/chatService";

// Hooks
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

// Utils
import { getRequiredError, sanitizeText } from "@/shared/lib/formValidation";
import { toast } from "@/shared/lib/toast";
import i18n from "@/shared/i18n";

const emptyForm: ResumeFormObject = {
	title: "",
	content: "",
};

export function useResumePage() {
	const navigate = useNavigate();
	const [formData, setFormData] = useState<ResumeFormObject>(emptyForm);
	const [editingId, setEditingId] = useState<number | string | null>(null);
	const [errors, setErrors] = useState<{ title?: string; content?: string }>(
		{},
	);
	const [isOpen, setIsOpen] = useState(false);
	const searchKeyRef = useRef<Record<string, string>>({});

	const { data, isLoading } = useCustomQuery(resumeAPI.getResumes, {
		queryKey: ["resumes"],
		suppressErrorToast: true,
	});
	const resumes = (data?.data ?? []) as ResumeItem[];
	const { data: singleResume, isLoading: isSinglePending } = useCustomQuery(
		() => resumeAPI.getResumeById(editingId ?? 0),
		{
			queryKey: ["single.resume", editingId],
			enabled: !!editingId,
			suppressErrorToast: true,
		},
	);

	const openDialog = () => {
		setErrors({});
		setIsOpen(true);
	};

	const closeDialog = () => {
		setIsOpen(false);
		setEditingId(null);
		setErrors({});
		setFormData(emptyForm);
	};

	useEffect(() => {
		if (!singleResume || !editingId) return;
		setFormData({
			title: singleResume.data.title,
			content: singleResume.data.content,
		});
		setIsOpen(true);
	}, [singleResume, editingId]);

	const createMutation = useCustomMutation(resumeAPI.createResume, {
		invalidateKeys: ["resumes"],
		onSuccess: () => {
			toast.success(i18n.t("toasts:resume.success.created"));
			closeDialog();
		},
	});
	const updateMutation = useCustomMutation(
		(vars: { id: number | string; form: ResumeFormObject }) =>
			resumeAPI.updateResume(vars.id, vars.form),
		{
			invalidateKeys: ["resumes"],
			onSuccess: () => {
				toast.success(i18n.t("toasts:resume.success.updated"));
				closeDialog();
			},
		},
	);

	const downloadMutation = useCustomMutation(
		(vars: { id: number | string; title: string }) =>
			resumeAPI.downloadResumePdf(vars.id, vars.title),
	);

	const searchWithResumeMutation = useCustomMutation(
		(vars: { id: number; idemKey: string }) =>
			chatAPI.newChat({ mode: "job_search", resume_id: vars.id }, vars.idemKey),
		{
			invalidateKeys: ["chatHistory"],
			onSuccess: (res, variables) => {
				delete searchKeyRef.current[String(variables.id)];
				navigate(`/chats/${res.data.chat.chat_id}`);
			},
		},
	);

	const validate = !!(
		sanitizeText(formData.title) && sanitizeText(formData.content)
	);

	const handleChange = <K extends keyof ResumeFormObject>(
		key: K,
		value: ResumeFormObject[K],
	) => {
		setFormData((current) => ({ ...current, [key]: value }));
		setErrors((current) => ({ ...current, [key]: undefined }));
	};

	const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
		event.preventDefault();
		const payload = {
			title: sanitizeText(formData.title),
			content: sanitizeText(formData.content),
		};
		const nextErrors: { title?: string; content?: string } = {};
		if (!payload.title)
			nextErrors.title = getRequiredError(
				formData.title,
				i18n.t("resume.titleFieldName"),
			);
		if (!payload.content)
			nextErrors.content = getRequiredError(
				formData.content,
				i18n.t("resume.contentFieldName"),
			);
		if (payload.title.length > 80)
			nextErrors.title = i18n.t("resume.titleMax");
		if (payload.content.length > 4000)
			nextErrors.content = i18n.t("resume.contentMax");
		setErrors(nextErrors);
		if (Object.keys(nextErrors).length > 0) return;
		if (editingId !== null) {
			updateMutation.mutate({ id: editingId, form: payload });
			return;
		}
		createMutation.mutate(payload);
	};

	const handleDownload = (id: number | string, title: string) => {
		if (downloadMutation.isPending) return;
		downloadMutation.mutate({ id, title });
	};

	const handleSearchWithResume = (id: number) => {
		if (searchWithResumeMutation.isPending) return;
		const mapKey = String(id);
		const idemKey =
			searchKeyRef.current[mapKey] ?? createIdempotencyKey(`js-res-${id}`);
		searchKeyRef.current[mapKey] = idemKey;
		searchWithResumeMutation.mutate({ id, idemKey });
	};

	const downloadingId = downloadMutation.isPending
		? downloadMutation.variables?.id ?? null
		: null;
	const searchingId = searchWithResumeMutation.isPending
		? searchWithResumeMutation.variables?.id ?? null
		: null;

	return {
		formData,
		editingId,
		errors,
		isOpen,
		closeDialog,
		openDialog,
		resumes,
		isLoading,
		isSinglePending,
		setEditingId,
		validate,
		handleChange,
		handleSubmit,
		handleDownload,
		handleSearchWithResume,
		downloadingId,
		searchingId,
		isPending: createMutation.isPending || updateMutation.isPending,
	};
}
