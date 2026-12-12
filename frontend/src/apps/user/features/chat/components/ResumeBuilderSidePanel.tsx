import { useState } from "react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import {
	CheckCircle2,
	ClipboardList,
	Eye,
	FileCode2,
	FileDown,
	FileText,
	LoaderCircle,
	PenLine,
	Save,
} from "lucide-react";

import Button from "@/shared/components/ui/Button";
import Badge from "@/shared/components/ui/Badge";
import { cn } from "@/shared/lib/cn";
import { toPersianDigits } from "@/apps/user/features/resume-builder/hooks/useResumeBuilder";
import type { ChatResumeBuilderState } from "@/apps/user/features/chat/types";
import type { ResumeSchema } from "@/apps/user/features/resume-builder/types";
import ResumeBuilderFormEditor from "./ResumeBuilderFormEditor";

interface ResumeBuilderSidePanelProps {
	state: ChatResumeBuilderState | null;
	isBusy: boolean;
	isSavingForm: boolean;
	downloadingFormat: "json" | "pdf" | "docx" | null;
	onSaveForm: (updated: ResumeSchema) => Promise<void> | void;
	onConfirmResume: (customTitle?: string) => Promise<void> | void;
	onExportJson: () => Promise<void> | void;
	onExportPdf: () => Promise<void> | void;
	onExportDocx: () => Promise<void> | void;
}

type PanelTab = "gaps" | "form" | "preview";

function LiveResumePreview({ data }: { data: ResumeSchema }) {
	const { t } = useTranslation("common");
	const listSeparator = t("resumeBuilder.preview.listSeparator");
	const fullName =
		data.personal_info.full_name ||
		[data.personal_info.first_name, data.personal_info.last_name]
			.filter(Boolean)
			.join(" ");

	const contacts = [
		[data.contact_info.city, data.contact_info.country]
			.filter(Boolean)
			.join(listSeparator),
		data.contact_info.phone,
		data.contact_info.email,
		data.contact_info.linkedin,
		data.contact_info.github,
		data.contact_info.website,
	].filter(Boolean) as string[];

	const hasAnyContent =
		Boolean(fullName) ||
		contacts.length > 0 ||
		Boolean(data.professional_summary) ||
		Boolean(data.career_objective) ||
		data.work_experiences.length > 0 ||
		data.internships.length > 0 ||
		data.educations.length > 0 ||
		data.skills.length > 0 ||
		data.tools_platforms.length > 0 ||
		data.projects.length > 0 ||
		data.certificates.length > 0 ||
		data.languages.length > 0 ||
		data.interests.length > 0;

	if (!hasAnyContent) {
		return (
			<p className="py-4 text-center text-xs text-text-muted">
				{t("resumeBuilder.preview.emptyChat")}
			</p>
		);
	}

	return (
		<div className="flex flex-col gap-3.5 text-xs text-primary-text">
			{(fullName || contacts.length > 0) && (
				<div className="border-b border-border pb-2.5">
					{fullName ? (
						<h4 className="text-sm font-bold text-primary-text">{fullName}</h4>
					) : null}
					{contacts.length > 0 ? (
						<div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-text-muted">
							{contacts.map((c) => (
								<span key={c} dir="auto">
									{c}
								</span>
							))}
						</div>
					) : null}
				</div>
			)}

			{data.professional_summary ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.professionalSummary")}
					</h5>
					<p className="mt-1 leading-relaxed">{data.professional_summary}</p>
				</div>
			) : null}

			{data.career_objective ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.careerObjective")}
					</h5>
					<p className="mt-1 leading-relaxed">{data.career_objective}</p>
				</div>
			) : null}

			{data.work_experiences.length > 0 ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.workExperiences")}
					</h5>
					<div className="mt-1.5 flex flex-col gap-2">
						{data.work_experiences.map((job, idx) => {
							const dateLabel =
								job.duration ||
								[
									job.start_date || job.start_date_raw?.raw_value,
									job.is_current
										? t("resumeBuilder.preview.present")
										: job.end_date || job.end_date_raw?.raw_value,
								]
									.filter(Boolean)
									.join(t("resumeBuilder.preview.dateRangeSeparator"));
							return (
								<div
									key={`pv-work-${idx}`}
									className="rounded-lg border border-border bg-surface/40 p-2.5">
									<div className="flex flex-wrap items-center justify-between gap-1">
										<span className="font-semibold">
											{[job.job_title, job.company_name]
												.filter(Boolean)
												.join(" — ") ||
												t("resumeBuilder.preview.workFallbackTitle")}
										</span>
										{dateLabel ? (
											<span className="text-[11px] text-text-muted">
												{toPersianDigits(dateLabel)}
											</span>
										) : null}
									</div>
									{job.description ? (
										<p className="mt-1 text-[11px] text-text-muted">
											{job.description}
										</p>
									) : null}
									{job.key_responsibilities.length > 0 ||
									job.achievements.length > 0 ? (
										<ul className="mt-1 list-inside list-disc space-y-0.5 text-[11px]">
											{job.key_responsibilities
												.filter((r) => r !== job.description)
												.map((r) => (
													<li key={r}>{r}</li>
												))}
											{job.achievements.map((a) => (
												<li key={a}>{a}</li>
											))}
										</ul>
									) : null}
								</div>
							);
						})}
					</div>
				</div>
			) : null}

			{data.educations.length > 0 ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.educations")}
					</h5>
					<div className="mt-1.5 flex flex-col gap-1.5">
						{data.educations.map((edu, idx) => (
							<div
								key={`pv-edu-${idx}`}
								className="rounded-lg border border-border bg-surface/40 p-2.5">
								<p className="font-semibold">
									{[edu.degree, edu.field_of_study, edu.institution_name]
										.filter(Boolean)
										.join(" | ")}
								</p>
								{edu.relevant_courses.length > 0 ? (
									<p className="mt-0.5 text-[11px] text-text-muted">
										{t("resumeBuilder.preview.relevantCoursesPrefix")}
										{edu.relevant_courses.join(listSeparator)}
									</p>
								) : null}
							</div>
						))}
					</div>
				</div>
			) : null}

			{data.skills.length > 0 ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.skills")}
					</h5>
					<div className="mt-1.5 flex flex-wrap gap-1.5">
						{data.skills.map((skill) => (
							<span
								key={skill.name}
								className="rounded-full border border-border bg-accent-soft px-2 py-0.5 text-[11px] font-medium text-primary-text">
								{skill.name}
								{skill.level ? ` (${skill.level})` : ""}
							</span>
						))}
					</div>
				</div>
			) : null}

			{data.tools_platforms.length > 0 ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.toolsPlatforms")}
					</h5>
					<p className="mt-1">{data.tools_platforms.join(listSeparator)}</p>
				</div>
			) : null}

			{data.projects.length > 0 ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.projects")}
					</h5>
					<div className="mt-1.5 flex flex-col gap-1.5">
						{data.projects.map((proj, idx) => (
							<div
								key={`pv-proj-${idx}`}
								className="rounded-lg border border-border bg-surface/40 p-2.5">
								<p className="font-semibold">
									{[proj.name, proj.role].filter(Boolean).join(" — ")}
								</p>
								{proj.description || proj.problem_statement ? (
									<p className="mt-0.5 text-[11px] text-text-muted">
										{proj.description || proj.problem_statement}
									</p>
								) : null}
								{proj.tech_stack.length > 0 ? (
									<p className="mt-0.5 text-[11px] text-text-muted">
										{t("resumeBuilder.preview.techStackPrefix")}
										{proj.tech_stack.join(listSeparator)}
									</p>
								) : null}
							</div>
						))}
					</div>
				</div>
			) : null}

			{data.languages.length > 0 ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.languages")}
					</h5>
					<div className="mt-1 flex flex-wrap gap-1.5">
						{data.languages.map((lang) => (
							<span
								key={lang.name}
								className="rounded-md border border-border px-2 py-0.5 text-[11px]">
								{lang.name}
								{lang.level ? ` — ${lang.level}` : ""}
							</span>
						))}
					</div>
				</div>
			) : null}

			{data.certificates.length > 0 ? (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.certificates")}
					</h5>
					<ul className="mt-1 list-inside list-disc space-y-0.5 text-[11px]">
						{data.certificates.map((cert, idx) => (
							<li key={`pv-cert-${idx}`}>
								{[cert.name, cert.issuer].filter(Boolean).join(" — ")}
							</li>
						))}
					</ul>
				</div>
			) : null}
		</div>
	);
}

export default function ResumeBuilderSidePanel({
	state,
	isBusy,
	isSavingForm,
	downloadingFormat,
	onSaveForm,
	onConfirmResume,
	onExportJson,
	onExportPdf,
	onExportDocx,
}: ResumeBuilderSidePanelProps) {
	const { t } = useTranslation("common");
	const [activeTab, setActiveTab] = useState<PanelTab>("gaps");
	const [customTitle, setCustomTitle] = useState("");

	const scoreRounded = Math.round(state?.coverage_score ?? 0);
	const deficiencies = state?.deficiencies ?? [];
	const nodes = state?.coverage_graph?.nodes ?? null;
	const hasContent = Boolean(state?.has_content);
	const isSaved = state?.status === "ready" || Boolean(state?.saved_resume_id);

	return (
		<aside
			dir="rtl"
			className="scrollbar-gray flex h-full flex-col gap-3.5 overflow-y-auto border-border/70 bg-background/60 p-3.5 lg:border-s">
			{/* Coverage Score & 5-Node Progress Card */}
			<div className="rounded-2xl border border-border bg-background p-4 shadow-sm">
				<div className="flex items-center justify-between gap-2">
					<div className="flex items-center gap-2">
						<span className="size-2.5 rounded-full bg-match ring-4 ring-match-soft" />
						<h2 className="text-sm font-bold text-primary-text">
							{t("resumeBuilder.panel.statusTitle")}
						</h2>
					</div>
					<Badge variant={isSaved ? "success" : "info"} className="text-[11px]">
						{isSaved
							? t("resumeBuilder.statusFinalized")
							: state?.is_complete
								? t("resumeBuilder.panel.readyToSave")
								: t("resumeBuilder.questionCounter", {
										current: toPersianDigits(state?.question_count ?? 0),
										total: toPersianDigits(state?.max_questions ?? 8),
									})}
					</Badge>
				</div>

				{/* Overall Coverage Score */}
				<div className="mt-3 flex items-center gap-3 rounded-xl bg-accent-soft/60 p-3">
					<div className="flex size-14 shrink-0 items-center justify-center rounded-full bg-background text-base font-extrabold text-accent shadow-xs ring-2 ring-accent/25">
						{hasContent || scoreRounded > 0
							? t("resumeBuilder.percentValue", {
									value: toPersianDigits(scoreRounded),
								})
							: "—"}
					</div>
					<div className="min-w-0 flex-1">
						<p className="text-xs font-bold text-primary-text">
							{t("resumeBuilder.coverageTitle")}
						</p>
						<p className="mt-0.5 text-[11px] leading-relaxed text-text-muted">
							{t("resumeBuilder.panel.coverageHint")}
						</p>
						<div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-surface">
							<div
								className="h-full rounded-full bg-accent transition-all duration-300"
								style={{
									width: `${Math.min(100, Math.max(0, scoreRounded))}%`,
								}}
							/>
						</div>
					</div>
				</div>

				{/* 5-Node Section Breakdown */}
				{nodes ? (
					<div className="mt-3.5 flex flex-col gap-2">
						{Object.entries(nodes).map(([nodeKey, node]) => {
							const pct = Math.round(node.score ?? 0);
							return (
								<div key={nodeKey} className="text-[11px]">
									<div className="flex items-center justify-between text-text-muted">
										<span className="font-medium text-primary-text">
											{node.label}
										</span>
										<span>
											{toPersianDigits(node.filled_fields)}/
											{toPersianDigits(node.total_fields)} (
											{t("resumeBuilder.percentValue", {
												value: toPersianDigits(pct),
											})}
											)
										</span>
									</div>
									<div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-surface">
										<div
											className="h-full rounded-full bg-match transition-all duration-300"
											style={{ width: `${Math.min(100, Math.max(0, pct))}%` }}
										/>
									</div>
								</div>
							);
						})}
					</div>
				) : null}

				{/* Quick Export Buttons */}
				<div className="mt-3.5 grid grid-cols-3 gap-1.5 border-t border-border/70 pt-3">
					<Button
						type="button"
						variant="outline"
						size="sm"
						className="justify-center px-2 text-[11px]"
						disabled={!hasContent || Boolean(downloadingFormat)}
						onClick={() => void onExportPdf()}>
						{downloadingFormat === "pdf" ? (
							<LoaderCircle className="size-3.5 animate-spin" />
						) : (
							<FileDown className="size-3.5" />
						)}
						<span>PDF</span>
					</Button>
					<Button
						type="button"
						variant="outline"
						size="sm"
						className="justify-center px-2 text-[11px]"
						disabled={!hasContent || Boolean(downloadingFormat)}
						onClick={() => void onExportDocx()}>
						{downloadingFormat === "docx" ? (
							<LoaderCircle className="size-3.5 animate-spin" />
						) : (
							<FileText className="size-3.5" />
						)}
						<span>Word</span>
					</Button>
					<Button
						type="button"
						variant="outline"
						size="sm"
						className="justify-center px-2 text-[11px]"
						disabled={!hasContent || Boolean(downloadingFormat)}
						onClick={() => void onExportJson()}>
						{downloadingFormat === "json" ? (
							<LoaderCircle className="size-3.5 animate-spin" />
						) : (
							<FileCode2 className="size-3.5" />
						)}
						<span>JSON</span>
					</Button>
				</div>
			</div>

			{/* Tab Switcher */}
			<div className="grid grid-cols-3 gap-1 rounded-xl border border-border bg-surface/60 p-1">
				{(
					[
						{
							id: "gaps",
							label: t("resumeBuilder.panel.tabGaps", {
								count: toPersianDigits(deficiencies.length),
							}),
							icon: ClipboardList,
						},
						{
							id: "form",
							label: t("resumeBuilder.panel.tabForm"),
							icon: PenLine,
						},
						{
							id: "preview",
							label: t("resumeBuilder.panel.tabPreview"),
							icon: Eye,
						},
					] as const
				).map(({ id, label, icon: Icon }) => (
					<button
						key={id}
						type="button"
						onClick={() => setActiveTab(id)}
						className={cn(
							"flex cursor-pointer items-center justify-center gap-1 rounded-lg px-2 py-1.5 text-[11px] font-semibold transition-all",
							activeTab === id
								? "bg-background text-accent shadow-xs"
								: "text-text-muted hover:text-primary-text",
						)}>
						<Icon className="size-3.5 shrink-0" />
						<span className="truncate">{label}</span>
					</button>
				))}
			</div>

			{/* Tab Body */}
			<div className="rounded-2xl border border-border bg-background p-3.5 shadow-sm">
				{activeTab === "gaps" ? (
					<div>
						<h3 className="mb-2.5 text-xs font-bold text-primary-text">
							{t("resumeBuilder.gapsHeading")}
						</h3>
						{deficiencies.length === 0 ? (
							<div className="flex items-center gap-2 rounded-xl bg-match-soft p-3 text-xs text-match">
								<CheckCircle2 className="size-4 shrink-0" />
								<span>{t("resumeBuilder.panel.noGaps")}</span>
							</div>
						) : (
							<ul className="space-y-2">
								{deficiencies.map((item) => (
									<li
										key={item}
										className="flex items-start gap-2 text-xs leading-relaxed text-text-muted">
										<span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-warning" />
										<span>{item}</span>
									</li>
								))}
							</ul>
						)}
					</div>
				) : null}

				{activeTab === "form" && state?.structured_data ? (
					<ResumeBuilderFormEditor
						data={state.structured_data}
						isSaving={isSavingForm}
						onSave={onSaveForm}
					/>
				) : null}

				{activeTab === "preview" && state?.structured_data ? (
					<div className="flex flex-col gap-3.5">
						<LiveResumePreview data={state.structured_data} />

						{/* Save to My Resumes */}
						<div className="border-t border-border pt-3">
							<label className="mb-1 block text-[11px] font-medium text-text-muted">
								{t("resumeBuilder.panel.saveTitleLabel")}
							</label>
							<div className="flex flex-col gap-2 sm:flex-row">
								<input
									type="text"
									maxLength={120}
									value={customTitle}
									onChange={(e) => setCustomTitle(e.target.value)}
									placeholder={t("resumeBuilder.panel.saveTitlePlaceholder")}
									className="h-9 flex-1 rounded-lg border border-border bg-surface/40 px-2.5 text-xs text-primary-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
								/>
								<Button
									type="button"
									size="sm"
									disabled={isBusy || !hasContent}
									onClick={() =>
										void onConfirmResume(customTitle.trim() || undefined)
									}>
									<Save className="size-3.5" />
									<span>
										{isSaved
											? t("resumeBuilder.panel.updateResume")
											: t("resumeBuilder.panel.saveToResumes")}
									</span>
								</Button>
							</div>
							{isSaved ? (
								<div className="mt-2 flex items-center justify-between rounded-lg bg-match-soft px-2.5 py-2 text-[11px] text-primary-text">
									<span>{t("resumeBuilder.panel.savedInMyResumes")}</span>
									<Link
										to="/resume"
										className="font-semibold text-accent underline underline-offset-4">
										{t("resumeBuilder.panel.viewResumes")}
									</Link>
								</div>
							) : null}
						</div>
					</div>
				) : null}
			</div>
		</aside>
	);
}
