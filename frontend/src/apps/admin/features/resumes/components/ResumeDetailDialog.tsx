import { useState } from "react";
import { Eye, Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useDialogContext } from "@/app/contexts/useDialogContext";
import { adminResumesAPI } from "@/apps/admin/features/resumes/service/resumesService";
import type { AdminResume } from "@/apps/admin/features/resumes/types";
import LoadingBlock from "@/shared/components/feedback/LoadingBlock";
import Button from "@/shared/components/ui/Button";
import Dialog from "@/shared/components/ui/Dialog";
import DialogIconTrigger from "@/shared/components/ui/DialogIconTrigger";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { toast } from "@/shared/lib/toast";

interface ResumeDetailDialogProps {
	resume: AdminResume;
}

export default function ResumeDetailDialog({
	resume,
}: ResumeDetailDialogProps) {
	const { t } = useTranslation("common");
	const { closeDialog } = useDialogContext();
	const [shouldLoad, setShouldLoad] = useState(false);

	const { data, isPending } = useCustomQuery(
		() => adminResumesAPI.detail(resume.id),
		{
			queryKey: ["adminResumeDetail", resume.id],
			enabled: shouldLoad,
			suppressErrorToast: true,
		},
	);

	const deleteMutation = useCustomMutation(adminResumesAPI.remove, {
		invalidateKeys: [["adminResumes"], ["adminStats"]],
		onSuccess: () => {
			toast.success(t("toasts:admin.success.resumeDeleted"));
			closeDialog();
		},
	});

	const content = data?.data?.resume.content ?? resume.content_preview;

	return (
		<Dialog
			variant="fullscreen"
			trigger={
				<DialogIconTrigger
					label={t("admin.resumes.viewDetails")}
					icon={<Eye />}
					onClick={() => setShouldLoad(true)}
				/>
			}
			title={resume.title}
			footer={
				<Button
					variant="destructive"
					size="sm"
					disabled={deleteMutation.isPending}
					onClick={() => deleteMutation.mutate(resume.id)}>
					<Trash2 className="size-4" />
					<span>{t("actions.delete")}</span>
				</Button>
			}>
			<div className="flex flex-col gap-3">
				<div className="rounded-lg border border-border bg-surface/40 p-3 text-xs text-text-muted">
					{resume.user.username} ({resume.user.phone_number ?? "—"}) •{" "}
					{resume.content_length} {t("admin.resumes.chars")}
				</div>

				{isPending ? (
					<LoadingBlock />
				) : (
					<pre className="whitespace-pre-wrap rounded-lg border border-border bg-surface/20 p-4 font-sans text-sm leading-7 text-primary-text">
						{content}
					</pre>
				)}
			</div>
		</Dialog>
	);
}
