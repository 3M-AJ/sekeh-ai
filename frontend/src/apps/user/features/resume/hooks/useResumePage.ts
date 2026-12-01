import { useState, type FormEvent } from "react";

// Services
import {
	resumeAPI,
	type ResumeFormObject,
	type ResumeItem,
} from "@/apps/user/features/resume/service/resumeService";

// Hooks
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

// Utils
import { getRequiredError, sanitizeText } from "@/shared/lib/formValidation";
import { toast } from "@/shared/lib/toast";
import i18n from "@/shared/i18n";

export type ResumeDetailsMode = "view" | "edit" | "confirmDelete";

const emptyForm: ResumeFormObject = {
	title: "",
	content: "",
};

function buildPayloadErrors(formData: ResumeFormObject) {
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
	if (payload.title.length > 80) nextErrors.title = i18n.t("resume.titleMax");
	if (payload.content.length > 4000)
		nextErrors.content = i18n.t("resume.contentMax");
	return { payload, nextErrors };
}

export function useResumePage() {
	const [formData, setFormData] = useState<ResumeFormObject>(emptyForm);
	const [errors, setErrors] = useState<{ title?: string; content?: string }>(
		{},
	);
	const [isCreateOpen, setIsCreateOpen] = useState(false);
	const [viewingId, setViewingId] = useState<number | string | null>(null);
	const [detailsMode, setDetailsMode] =
		useState<ResumeDetailsMode>("view");

	const { data, isLoading } = useCustomQuery(resumeAPI.getResumes, {
		queryKey: ["resumes"],
		suppressErrorToast: true,
	});
	const resumes = (data?.data ?? []) as ResumeItem[];

	const {
		data: singleResume,
		isLoading: isDetailLoading,
		isFetching: isDetailFetching,
	} = useCustomQuery(() => resumeAPI.getResumeById(viewingId ?? 0), {
		queryKey: ["single.resume", viewingId],
		enabled: !!viewingId,
		suppressErrorToast: true,
	});

	const detailResume = singleResume?.data ?? null;
	const isDetailPending =
		!!viewingId && (isDetailLoading || (isDetailFetching && !detailResume));

	const openCreate = () => {
		setViewingId(null);
		setDetailsMode("view");
		setErrors({});
		setFormData(emptyForm);
		setIsCreateOpen(true);
	};

	const closeCreate = () => {
		setIsCreateOpen(false);
		setErrors({});
		setFormData(emptyForm);
	};

	const openDetails = (id: number | string) => {
		setIsCreateOpen(false);
		setErrors({});
		setFormData(emptyForm);
		setDetailsMode("view");
		setViewingId(id);
	};

	const closeDetails = () => {
		setViewingId(null);
		setDetailsMode("view");
		setErrors({});
		setFormData(emptyForm);
	};

	const startEdit = () => {
		if (!detailResume) return;
		setFormData({
			title: detailResume.title,
			content: detailResume.content,
		});
		setErrors({});
		setDetailsMode("edit");
	};

	const cancelEdit = () => {
		setErrors({});
		setFormData(emptyForm);
		setDetailsMode("view");
	};

	const requestDelete = () => setDetailsMode("confirmDelete");
	const cancelDelete = () => setDetailsMode("view");

	const createMutation = useCustomMutation(resumeAPI.createResume, {
		invalidateKeys: ["resumes"],
		onSuccess: () => {
			toast.success(i18n.t("toasts:resume.success.created"));
			closeCreate();
		},
	});

	const updateMutation = useCustomMutation(
		(vars: { id: number | string; form: ResumeFormObject }) =>
			resumeAPI.updateResume(vars.id, vars.form),
		{
			invalidateKeys: [["resumes"], ["single.resume", viewingId]],
			onSuccess: () => {
				toast.success(i18n.t("toasts:resume.success.updated"));
				setErrors({});
				setDetailsMode("view");
			},
		},
	);

	const deleteMutation = useCustomMutation(resumeAPI.deleteResume, {
		invalidateKeys: ["resumes"],
		onSuccess: () => {
			toast.success(i18n.t("toasts:resume.success.deleted"));
			closeDetails();
		},
	});

	const downloadMutation = useCustomMutation(
		(vars: { id: number | string; title: string }) =>
			resumeAPI.downloadResumePdf(vars.id, vars.title),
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

	const handleCreateSubmit = (event: FormEvent<HTMLFormElement>) => {
		event.preventDefault();
		const { payload, nextErrors } = buildPayloadErrors(formData);
		setErrors(nextErrors);
		if (Object.keys(nextErrors).length > 0) return;
		createMutation.mutate(payload);
	};

	const handleEditSubmit = (event: FormEvent<HTMLFormElement>) => {
		event.preventDefault();
		if (viewingId === null) return;
		const { payload, nextErrors } = buildPayloadErrors(formData);
		setErrors(nextErrors);
		if (Object.keys(nextErrors).length > 0) return;
		updateMutation.mutate({ id: viewingId, form: payload });
	};

	const confirmDelete = () => {
		if (viewingId === null) return;
		deleteMutation.mutate(viewingId);
	};

	const handleDownload = (id: number | string, title: string) => {
		if (downloadMutation.isPending) return;
		downloadMutation.mutate({ id, title });
	};

	const downloadingId = downloadMutation.isPending
		? (downloadMutation.variables?.id ?? null)
		: null;

	return {
		formData,
		errors,
		resumes,
		isLoading,
		validate,
		handleChange,
		handleDownload,
		downloadingId,

		isCreateOpen,
		openCreate,
		closeCreate,
		handleCreateSubmit,
		isCreatePending: createMutation.isPending,

		viewingId,
		detailsMode,
		detailResume,
		isDetailPending,
		openDetails,
		closeDetails,
		startEdit,
		cancelEdit,
		requestDelete,
		cancelDelete,
		confirmDelete,
		handleEditSubmit,
		isUpdatePending: updateMutation.isPending,
		isDeletePending: deleteMutation.isPending,
	};
}
