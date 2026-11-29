import { type FormEvent } from "react";
import {
	Download,
	LoaderCircle,
	Pencil,
	SendHorizonal,
	Trash2,
} from "lucide-react";
import { useTranslation } from "react-i18next";

// Types
import type { ResumeFormObject, ResumeItem } from "@/apps/user/features/resume/types";
import type { ResumeDetailsMode } from "@/apps/user/features/resume/hooks/useResumePage";

// Components
import Dialog from "@/shared/components/ui/Dialog";
import Button from "@/shared/components/ui/Button";
import Input, { fieldClassName } from "@/shared/components/ui/Input";
import { Skeleton, SkeletonGroup } from "@/shared/components/feedback/Skeleton";
import { cn } from "@/shared/lib/cn";

interface Props {
	open: boolean;
	onClose: () => void;
	mode: ResumeDetailsMode;
	resume: ResumeItem | null;
	isLoading: boolean;
	formData: ResumeFormObject;
	onChange: <K extends keyof ResumeFormObject>(
		key: K,
		value: ResumeFormObject[K],
	) => void;
	onSubmit: (e: FormEvent<HTMLFormElement>) => void;
	validate: boolean;
	errors?: {
		title?: string;
		content?: string;
	};
	isSaving: boolean;
	isDeleting: boolean;
	isDownloading: boolean;
	onStartEdit: () => void;
	onCancelEdit: () => void;
	onRequestDelete: () => void;
	onCancelDelete: () => void;
	onConfirmDelete: () => void;
	onDownload: () => void;
}

function DetailSkeleton() {
	return (
		<SkeletonGroup className="flex flex-col gap-3" label="Loading resume">
			<Skeleton className="h-6 w-2/5" />
			<Skeleton className="h-4 w-full" />
			<Skeleton className="h-4 w-full" />
			<Skeleton className="h-4 w-11/12" />
			<Skeleton className="h-4 w-4/5" />
			<Skeleton className="h-4 w-full" />
			<Skeleton className="h-4 w-3/5" />
		</SkeletonGroup>
	);
}

export default function ResumeDetailsDialog({
	open,
	onClose,
	mode,
	resume,
	isLoading,
	formData,
	onChange,
	onSubmit,
	validate,
	errors,
	isSaving,
	isDeleting,
	isDownloading,
	onStartEdit,
	onCancelEdit,
	onRequestDelete,
	onCancelDelete,
	onConfirmDelete,
	onDownload,
}: Props) {
	const { t } = useTranslation("common");
	const busy = isLoading || isSaving || isDeleting || isDownloading;

	const title =
		mode === "edit"
			? t("resume.editTitle")
			: mode === "confirmDelete"
				? t("resume.deleteTitle")
				: t("resume.detailsTitle");

	const viewFooter = (
		<>
			<Button
				type="button"
				variant="outline"
				size="sm"
				onClick={onDownload}
				disabled={busy || !resume}
				className="rounded-md">
				{isDownloading ? (
					<LoaderCircle className="size-4 animate-spin" />
				) : (
					<Download className="size-4" />
				)}
				<span>{t("resume.downloadPdf")}</span>
			</Button>
			<Button
				type="button"
				variant="destructive"
				size="sm"
				onClick={onRequestDelete}
				disabled={busy || !resume}
				className="rounded-md">
				<Trash2 className="size-4" />
				<span>{t("actions.delete")}</span>
			</Button>
			<Button
				type="button"
				size="sm"
				onClick={onStartEdit}
				disabled={busy || !resume}
				className="rounded-md">
				<Pencil className="size-4" />
				<span>{t("resume.edit")}</span>
			</Button>
		</>
	);

	const editFooter = (
		<>
			<Button
				type="button"
				variant="outline"
				onClick={onCancelEdit}
				disabled={isSaving}
				className="rounded-md">
				{t("actions.back")}
			</Button>
			<Button
				form="resume-details-edit-form"
				type="submit"
				disabled={isSaving || !validate}
				className="rounded-md">
				{isSaving ? (
					<LoaderCircle className="size-4 animate-spin" />
				) : (
					<SendHorizonal className="size-4" />
				)}
				<span>{t("resume.submitEdit")}</span>
			</Button>
		</>
	);

	const deleteFooter = (
		<>
			<Button
				type="button"
				variant="outline"
				onClick={onCancelDelete}
				disabled={isDeleting}
				className="rounded-md">
				{t("actions.back")}
			</Button>
			<Button
				type="button"
				variant="destructive"
				onClick={onConfirmDelete}
				disabled={isDeleting}
				className="min-w-20 rounded-md">
				{isDeleting ? (
					<LoaderCircle className="size-4 animate-spin" />
				) : (
					<span>{t("actions.delete")}</span>
				)}
			</Button>
		</>
	);

	return (
		<Dialog
			open={open}
			onClose={onClose}
			variant="fullscreen"
			title={title}
			footer={
				mode === "edit"
					? editFooter
					: mode === "confirmDelete"
						? deleteFooter
						: viewFooter
			}>
			{mode === "confirmDelete" ? (
				<p className="text-primary-text">
					{t("resume.deleteConfirmPrefix")}{" "}
					<span className="font-semibold">
						{t("resume.deleteIrreversible")}
					</span>{" "}
					{t("resume.deleteConfirmSuffix")}
				</p>
			) : mode === "edit" ? (
				<form
					id="resume-details-edit-form"
					onSubmit={onSubmit}
					className={cn(
						"flex flex-col gap-6",
						isSaving && "pointer-events-none opacity-60",
					)}>
					<Input
						label={t("resume.titleLabel")}
						value={formData.title}
						onChange={(e) => onChange("title", e.target.value)}
						maxLength={80}
						placeholder={t("resume.titlePlaceholder")}
						error={errors?.title}
						disabled={isSaving}
					/>

					<div className="flex flex-col gap-2">
						<label className="font-semibold text-primary-text">
							{t("resume.contentLabel")}
						</label>
						<textarea
							value={formData.content}
							onChange={(e) => onChange("content", e.target.value)}
							rows={10}
							maxLength={4000}
							placeholder={t("resume.contentPlaceholder")}
							aria-invalid={Boolean(errors?.content)}
							disabled={isSaving}
							className={cn(
								fieldClassName,
								"h-auto resize-y py-2",
								errors?.content ? "border-primary-red" : "border-border",
							)}
						/>
						{errors?.content ? (
							<p className="text-sm text-primary-red">{errors.content}</p>
						) : null}
					</div>
				</form>
			) : isLoading || !resume ? (
				<DetailSkeleton />
			) : (
				<div
					className={cn(
						"flex flex-col gap-3",
						(isDownloading || isDeleting) && "opacity-60",
					)}>
					<p className="text-lg font-semibold text-primary-text">
						{resume.title}
					</p>
					<p className="whitespace-pre-wrap text-sm leading-relaxed text-primary-text">
						{resume.content}
					</p>
				</div>
			)}
		</Dialog>
	);
}
