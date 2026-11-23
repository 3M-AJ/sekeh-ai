import { useRef, useState } from "react";
import {
	BriefcaseBusiness,
	Download,
	FileText,
	LoaderCircle,
	Pencil,
	Plus,
} from "lucide-react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

// Components
import ResumeForm from "@/apps/user/features/resume/components/ResumeForm";
import DeleteDialog from "@/apps/user/features/resume/components/DeleteResumeDialog";
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import GrowableButton from "@/shared/components/ui/GrowableButton";
import Button from "@/shared/components/ui/Button";
import EmptyState from "@/shared/components/feedback/EmptyState";
import { ResumeListSkeleton } from "@/shared/components/feedback/Skeleton";

// Hooks & Services
import { useResumePage } from "@/apps/user/features/resume/hooks/useResumePage";
import { resumeAPI } from "@/apps/user/features/resume/service/resumeService";
import {
	chatAPI,
	createIdempotencyKey,
} from "@/apps/user/features/chat/service/chatService";
import { toast } from "@/shared/lib/toast";

export default function ResumePage() {
	const { t } = useTranslation("common");
	const navigate = useNavigate();
	const queryClient = useQueryClient();
	const [downloadingId, setDownloadingId] = useState<number | string | null>(null);
	const [searchingId, setSearchingId] = useState<number | string | null>(null);
	const searchKeyRef = useRef<Record<string, string>>({});

	const {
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
		isPending,
	} = useResumePage();

	async function handleDownload(id: number | string, title: string) {
		if (downloadingId) return;
		setDownloadingId(id);
		try {
			await resumeAPI.downloadResumePdf(id, title);
		} catch {
			toast.error(
				t("resume.downloadFailed", { defaultValue: "دانلود فایل PDF رزومه با خطا مواجه شد." }),
			);
		} finally {
			setDownloadingId(null);
		}
	}

	async function handleSearchWithResume(id: number) {
		if (searchingId) return;
		setSearchingId(id);
		const mapKey = String(id);
		const idemKey =
			searchKeyRef.current[mapKey] ?? createIdempotencyKey(`js-res-${id}`);
		searchKeyRef.current[mapKey] = idemKey;
		try {
			const res = await chatAPI.newChat(
				{ mode: "job_search", resume_id: id },
				idemKey,
			);
			delete searchKeyRef.current[mapKey];
			await queryClient.invalidateQueries({ queryKey: ["chatHistory"] });
			navigate(`/chats/${res.data.chat.chat_id}`);
		} catch {
			toast.error(
				t("resume.searchShortcutFailed", {
					defaultValue: "ایجاد چت جستجوی شغل با این رزومه با خطا مواجه شد.",
				}),
			);
		} finally {
			setSearchingId(null);
		}
	}

	return (
		<>
			<Section
				title={
					<PageTitle
						icon={FileText}
						title={t("resume.pageTitle")}
						desc={t("resume.pageDescription")}
					/>
				}
				header={
					<GrowableButton
						onClick={openDialog}
						label={t("resume.add")}
						icon={
							<Plus
								strokeWidth={1.5}
								className="size-5 text-primary-action transition-colors duration-200 group-hover:text-on-accent group-focus-visible:text-on-accent"
							/>
						}
					/>
				}>
				{isLoading ? (
					<ResumeListSkeleton />
				) : resumes.length === 0 ? (
					<EmptyState message={t("resume.empty")} icon={FileText} />
				) : (
					<div className="flex flex-col gap-3">
						{resumes.map((resume) => (
							<div
								key={resume.id}
								className="flex flex-col gap-3 rounded-lg border border-border bg-background p-4">
								<div>
									<p className="font-semibold text-primary-text">
										{resume.title}
									</p>
									<p className="mt-1 line-clamp-3 text-sm text-text-muted">
										{resume.content}
									</p>
								</div>

								<div className="flex flex-wrap gap-2">
									<Button
										type="button"
										variant="primary"
										size="sm"
										onClick={() => void handleSearchWithResume(Number(resume.id))}
										disabled={searchingId === resume.id}>
										{searchingId === resume.id ? (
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
									<Button
										type="button"
										variant="outline"
										size="sm"
										onClick={() => void handleDownload(resume.id, resume.title)}
										disabled={downloadingId === resume.id}>
										{downloadingId === resume.id ? (
											<LoaderCircle className="size-4 animate-spin" />
										) : (
											<>
												<Download className="size-4" />
												<span>
													{t("resume.downloadPdf", { defaultValue: "دانلود PDF" })}
												</span>
											</>
										)}
									</Button>
									<Button
										type="button"
										variant="outline"
										size="sm"
										onClick={() => setEditingId(resume.id)}
										disabled={isSinglePending}>
										{!isSinglePending ? (
											<>
												<Pencil className="size-4" />
												<span>{t("resume.edit")}</span>
											</>
										) : (
											<LoaderCircle className="size-5 animate-spin" />
										)}
									</Button>
									<DeleteDialog id={resume.id} />
								</div>
							</div>
						))}
					</div>
				)}
			</Section>

			<ResumeForm
				open={isOpen}
				onClose={closeDialog}
				editingId={editingId}
				formData={formData}
				onChange={handleChange}
				onSubmit={handleSubmit}
				validate={validate}
				isPending={isPending}
				errors={errors}
			/>
		</>
	);
}
