import { useState } from "react";
import { Plus } from "lucide-react";
import { useTranslation } from "react-i18next";

import { useDialogContext } from "@/app/contexts/useDialogContext";
import { jobsAPI } from "@/apps/admin/features/jobs/service/jobsService";
import Button from "@/shared/components/ui/Button";
import Dialog from "@/shared/components/ui/Dialog";
import DialogFooterActions from "@/shared/components/ui/DialogFooterActions";
import Input, { fieldClassName } from "@/shared/components/ui/Input";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { cn } from "@/shared/lib/cn";
import { toast } from "@/shared/lib/toast";

const EMPTY_FORM = {
	job_url: "",
	job_title: "",
	company_name: "",
	location: "",
	paycheck: "",
	source_site: "",
	requirements: "",
	raw_text: "",
};

export default function CreateJobDialog() {
	const { t } = useTranslation("common");
	const { closeDialog } = useDialogContext();
	const [form, setForm] = useState(EMPTY_FORM);

	const { mutate, isPending } = useCustomMutation(jobsAPI.createJob, {
		invalidateKeys: [["adminJobs"], ["adminStats"]],
		onSuccess: () => {
			setForm(EMPTY_FORM);
			toast.success(t("toasts:admin.success.jobCreated"));
			closeDialog();
		},
	});

	function handleSubmit() {
		mutate({
			job_url: form.job_url.trim(),
			job_title: form.job_title.trim(),
			company_name: form.company_name.trim(),
			location: form.location.trim() || undefined,
			paycheck: form.paycheck.trim() || undefined,
			source_site: form.source_site.trim() || undefined,
			requirements: form.requirements
				.split(",")
				.map((r) => r.trim())
				.filter(Boolean),
			raw_text: form.raw_text.trim(),
		});
	}

	return (
		<Dialog
			variant="fullscreen"
			trigger={
				<Button size="sm">
					<Plus className="size-4" />
					<span>{t("admin.createJobButton")}</span>
				</Button>
			}
			title={t("admin.createJobTitle")}
			footer={
				<DialogFooterActions
					onConfirm={handleSubmit}
					isPending={isPending}
					confirmLabel={t("actions.save")}
					confirmVariant="default"
				/>
			}>
			<div className="flex flex-col gap-3">
				<Input
					label={t("admin.fieldJobUrl")}
					placeholder="https://example.com/jobs/123"
					value={form.job_url}
					onChange={(e) => setForm({ ...form, job_url: e.target.value })}
					required
				/>
				<div className="grid grid-cols-2 gap-3 max-md:grid-cols-1">
					<Input
						label={t("admin.fieldTitle")}
						value={form.job_title}
						onChange={(e) => setForm({ ...form, job_title: e.target.value })}
						required
					/>
					<Input
						label={t("admin.fieldCompany")}
						value={form.company_name}
						onChange={(e) => setForm({ ...form, company_name: e.target.value })}
						required
					/>
					<Input
						label={t("admin.fieldLocation")}
						value={form.location}
						onChange={(e) => setForm({ ...form, location: e.target.value })}
					/>
					<Input
						label={t("admin.fieldPaycheck")}
						value={form.paycheck}
						onChange={(e) => setForm({ ...form, paycheck: e.target.value })}
					/>
					<Input
						label={t("admin.fieldSource")}
						value={form.source_site}
						onChange={(e) => setForm({ ...form, source_site: e.target.value })}
					/>
				</div>

				<Input
					label={t("admin.fieldRequirements")}
					value={form.requirements}
					onChange={(e) => setForm({ ...form, requirements: e.target.value })}
				/>

				<div className="flex flex-col gap-2">
					<label className="font-semibold text-primary-text">
						{t("admin.fieldRawText")}
						<span className="ms-1 text-primary-red" aria-hidden="true">
							*
						</span>
					</label>
					<textarea
						value={form.raw_text}
						onChange={(e) => setForm({ ...form, raw_text: e.target.value })}
						rows={6}
						className={cn(fieldClassName, "h-auto resize-none border-border py-2")}
					/>
				</div>
			</div>
		</Dialog>
	);
}
