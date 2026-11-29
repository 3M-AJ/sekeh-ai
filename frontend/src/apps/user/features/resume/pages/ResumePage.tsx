import { useState } from "react";
import {
	Download,
	Eye,
	FileText,
	LoaderCircle,
	Plus,
} from "lucide-react";
import { useTranslation } from "react-i18next";

// Components
import ResumeForm from "@/apps/user/features/resume/components/ResumeForm";
import ResumeDetailsDialog from "@/apps/user/features/resume/components/ResumeDetailsDialog";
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
import { toast } from "@/shared/lib/toast";
import { cn } from "@/shared/lib/cn";

export default function ResumePage() {
	const { t } = useTranslation("common");
	const [downloadingId, setDownloadingId] = useState<number | string | null>(
		null,
	);

	const {
		formData,
		errors,
		resumes,
		isLoading,
		validate,
		handleChange,
		isCreateOpen,
		openCreate,
		closeCreate,
		handleCreateSubmit,
		isCreatePending,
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
		isUpdatePending,
		isDeletePending,
	} = useResumePage();

	async function handleDownload(id: number | string, title: string) {
		if (downloadingId) return;
		setDownloadingId(id);
		try {
			await resumeAPI.downloadResumePdf(id, title);
		} catch {
			toast.error(
				t("resume.downloadFailed", {
					defaultValue: "دانلود فایل PDF رزومه با خطا مواجه شد.",
				}),
			);
		} finally {
			setDownloadingId(null);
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
						onClick={openCreate}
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
					<div className="flex flex-col gap-2">
						{resumes.map((resume) => {
							const isDownloading = downloadingId === resume.id;
							const cardBusy = isDownloading;

							return (
								<div
									key={resume.id}
									className={cn(
										"flex flex-col gap-2 rounded-lg border border-border bg-background px-3 py-2.5 transition-opacity",
										cardBusy && "pointer-events-none opacity-60",
									)}>
									<div className="min-w-0">
										<p className="truncate font-semibold text-primary-text">
											{resume.title}
										</p>
										<p className="mt-0.5 line-clamp-2 text-sm text-text-muted">
											{resume.content}
										</p>
									</div>

									<div className="flex flex-wrap items-center gap-1.5">
										<Button
											type="button"
											variant="outline"
											size="sm"
											onClick={() =>
												void handleDownload(resume.id, resume.title)
											}
											disabled={cardBusy}
											aria-busy={isDownloading}>
											{isDownloading ? (
												<LoaderCircle className="size-4 animate-spin" />
											) : (
												<Download className="size-4" />
											)}
											<span>{t("resume.downloadPdf")}</span>
										</Button>
										<Button
											type="button"
											variant="outline"
											size="sm"
											onClick={() => openDetails(resume.id)}
											disabled={cardBusy}>
											<Eye className="size-4" />
											<span>{t("resume.viewDetails")}</span>
										</Button>
										<DeleteDialog id={resume.id} disabled={cardBusy} />
									</div>
								</div>
							);
						})}
					</div>
				)}
			</Section>

			<ResumeForm
				open={isCreateOpen}
				onClose={closeCreate}
				formData={formData}
				onChange={handleChange}
				onSubmit={handleCreateSubmit}
				validate={validate}
				isPending={isCreatePending}
				errors={errors}
			/>

			<ResumeDetailsDialog
				open={viewingId !== null}
				onClose={closeDetails}
				mode={detailsMode}
				resume={detailResume}
				isLoading={isDetailPending}
				formData={formData}
				onChange={handleChange}
				onSubmit={handleEditSubmit}
				validate={validate}
				errors={errors}
				isSaving={isUpdatePending}
				isDeleting={isDeletePending}
				isDownloading={
					viewingId !== null && downloadingId === viewingId
				}
				onStartEdit={startEdit}
				onCancelEdit={cancelEdit}
				onRequestDelete={requestDelete}
				onCancelDelete={cancelDelete}
				onConfirmDelete={confirmDelete}
				onDownload={() => {
					if (!detailResume) return;
					void handleDownload(detailResume.id, detailResume.title);
				}}
			/>
		</>
	);
}
