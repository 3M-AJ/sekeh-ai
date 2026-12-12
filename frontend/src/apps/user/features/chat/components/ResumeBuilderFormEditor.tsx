import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
	ChevronDown,
	ChevronUp,
	LoaderCircle,
	Plus,
	Save,
	Trash2,
} from "lucide-react";

import Button from "@/shared/components/ui/Button";
import type {
	Certificate,
	Education,
	Internship,
	LanguageSkill,
	Project,
	ResumeSchema,
	Skill,
	WorkExperience,
} from "@/apps/user/features/resume-builder/types";

interface ResumeBuilderFormEditorProps {
	data: ResumeSchema;
	isSaving: boolean;
	onSave: (updated: ResumeSchema) => Promise<void> | void;
}

const INPUT_CLASS =
	"w-full rounded-lg border border-border bg-surface/40 px-2.5 py-1.5 text-xs text-primary-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

const LABEL_CLASS = "mb-1 block text-[11px] font-medium text-text-muted";

function toLines(items: string[] | undefined): string {
	return (items ?? []).join("\n");
}

function fromLines(value: string): string[] {
	return value
		.split(/\r?\n/)
		.map((s) => s.trim())
		.filter(Boolean);
}

function toCommaList(items: string[] | undefined): string {
	return (items ?? []).join("، ");
}

function fromCommaList(value: string): string[] {
	return value
		.split(/[،,]+/)
		.map((s) => s.trim())
		.filter(Boolean);
}

function emptySectionBase() {
	return {
		status: "confirmed" as const,
		source_text: null,
		confidence: 1,
		evidence: [],
	};
}

function createEmptyWork(): WorkExperience {
	return {
		...emptySectionBase(),
		company_name: "",
		job_title: "",
		duration: "",
		start_date: null,
		end_date: null,
		start_date_raw: null,
		end_date_raw: null,
		is_current: false,
		description: "",
		key_responsibilities: [],
		achievements: [],
	};
}

function createEmptyInternship(): Internship {
	return {
		...emptySectionBase(),
		role: "",
		company_name: "",
		duration: "",
		responsibilities: [],
		key_learnings: [],
	};
}

function createEmptyEducation(): Education {
	return {
		...emptySectionBase(),
		institution_name: "",
		degree: "",
		field_of_study: "",
		start_date: null,
		end_date: null,
		start_date_raw: null,
		end_date_raw: null,
		relevant_courses: [],
		academic_projects: [],
		achievements: [],
	};
}

function createEmptySkill(): Skill {
	return {
		...emptySectionBase(),
		name: "",
		level: "",
	};
}

function createEmptyLanguage(): LanguageSkill {
	return {
		...emptySectionBase(),
		name: "",
		level: "",
	};
}

function createEmptyProject(): Project {
	return {
		...emptySectionBase(),
		name: "",
		description: "",
		role: "",
		problem_statement: "",
		tech_stack: [],
		key_features: [],
		outcomes: [],
		url: null,
		start_date: null,
		end_date: null,
		start_date_raw: null,
		end_date_raw: null,
	};
}

function createEmptyCertificate(): Certificate {
	return {
		...emptySectionBase(),
		name: "",
		issuer: "",
		issue_date: null,
		url: null,
	};
}

interface AccordionSectionProps {
	title: string;
	badge?: string;
	isOpen: boolean;
	onToggle: () => void;
	children: React.ReactNode;
}

function AccordionSection({
	title,
	badge,
	isOpen,
	onToggle,
	children,
}: AccordionSectionProps) {
	return (
		<div className="overflow-hidden rounded-xl border border-border bg-background">
			<button
				type="button"
				onClick={onToggle}
				className="flex w-full cursor-pointer items-center justify-between gap-2 px-3 py-2.5 text-start transition-colors hover:bg-surface/40">
				<div className="flex items-center gap-2">
					<span className="text-xs font-semibold text-primary-text">
						{title}
					</span>
					{badge ? (
						<span className="rounded-full bg-accent-soft px-2 py-0.5 text-[10px] font-medium text-accent">
							{badge}
						</span>
					) : null}
				</div>
				{isOpen ? (
					<ChevronUp className="size-4 text-text-muted" />
				) : (
					<ChevronDown className="size-4 text-text-muted" />
				)}
			</button>
			{isOpen ? (
				<div className="border-t border-border/70 p-3">{children}</div>
			) : null}
		</div>
	);
}

export default function ResumeBuilderFormEditor({
	data,
	isSaving,
	onSave,
}: ResumeBuilderFormEditorProps) {
	const { t } = useTranslation("common");
	const [syncedData, setSyncedData] = useState<ResumeSchema>(data);
	const [draft, setDraft] = useState<ResumeSchema>(data);
	const [isDirty, setIsDirty] = useState(false);
	const [openSection, setOpenSection] = useState<string>("personal");

	if (data !== syncedData) {
		setSyncedData(data);
		setDraft(data);
		setIsDirty(false);
	}

	const toggle = (key: string) =>
		setOpenSection((prev) => (prev === key ? "" : key));

	const updateDraft = (updater: (prev: ResumeSchema) => ResumeSchema) => {
		setDraft((prev) => updater(prev));
		setIsDirty(true);
	};

	const handleSubmit = async (e: React.FormEvent) => {
		e.preventDefault();
		const sanitized: ResumeSchema = {
			...draft,
			skills: draft.skills.filter((s) => s.name.trim().length > 0),
			languages: draft.languages.filter((l) => l.name.trim().length > 0),
			projects: draft.projects.filter((p) => p.name.trim().length > 0),
			other_projects: draft.other_projects.filter(
				(p) => p.name.trim().length > 0,
			),
			certificates: draft.certificates.filter((c) => c.name.trim().length > 0),
		};
		await onSave(sanitized);
		setIsDirty(false);
	};

	return (
		<form onSubmit={handleSubmit} className="flex flex-col gap-2.5" dir="rtl">
			{/* 1. Personal & Contact Info */}
			<AccordionSection
				title={t("resumeBuilder.form.sections.personal")}
				isOpen={openSection === "personal"}
				onToggle={() => toggle("personal")}>
				<div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
					<div className="sm:col-span-2">
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.fullName")}
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.fullNamePlaceholder")}
							value={draft.personal_info.full_name ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									personal_info: {
										...prev.personal_info,
										full_name: e.target.value || null,
									},
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.email")}
						</label>
						<input
							type="email"
							dir="ltr"
							className={INPUT_CLASS}
							placeholder="name@example.com"
							value={draft.contact_info.email ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									contact_info: {
										...prev.contact_info,
										email: e.target.value || null,
									},
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.phone")}
						</label>
						<input
							type="text"
							dir="ltr"
							className={INPUT_CLASS}
							placeholder="09123456789"
							value={draft.contact_info.phone ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									contact_info: {
										...prev.contact_info,
										phone: e.target.value || null,
									},
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.city")}
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.cityPlaceholder")}
							value={draft.contact_info.city ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									contact_info: {
										...prev.contact_info,
										city: e.target.value || null,
									},
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.country")}
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.countryPlaceholder")}
							value={draft.contact_info.country ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									contact_info: {
										...prev.contact_info,
										country: e.target.value || null,
									},
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.linkedin")}
						</label>
						<input
							type="text"
							dir="ltr"
							className={INPUT_CLASS}
							placeholder="https://linkedin.com/in/..."
							value={draft.contact_info.linkedin ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									contact_info: {
										...prev.contact_info,
										linkedin: e.target.value || null,
									},
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.github")}
						</label>
						<input
							type="text"
							dir="ltr"
							className={INPUT_CLASS}
							placeholder="https://github.com/..."
							value={draft.contact_info.github ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									contact_info: {
										...prev.contact_info,
										github: e.target.value || null,
									},
								}))
							}
						/>
					</div>
					<div className="sm:col-span-2">
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.website")}
						</label>
						<input
							type="text"
							dir="ltr"
							className={INPUT_CLASS}
							placeholder="https://example.com"
							value={draft.contact_info.website ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									contact_info: {
										...prev.contact_info,
										website: e.target.value || null,
									},
								}))
							}
						/>
					</div>
				</div>
			</AccordionSection>

			{/* 2. Summary & Objective */}
			<AccordionSection
				title={t("resumeBuilder.form.sections.summary")}
				isOpen={openSection === "summary"}
				onToggle={() => toggle("summary")}>
				<div className="flex flex-col gap-2.5">
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.professionalSummary")}
						</label>
						<textarea
							rows={3}
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.professionalSummaryPlaceholder")}
							value={draft.professional_summary ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									professional_summary: e.target.value || null,
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.careerObjective")}
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.careerObjectivePlaceholder")}
							value={draft.career_objective ?? ""}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									career_objective: e.target.value || null,
								}))
							}
						/>
					</div>
					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.keyStrengths")}
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.keyStrengthsPlaceholder")}
							value={toCommaList(draft.key_strengths)}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									key_strengths: fromCommaList(e.target.value),
								}))
							}
						/>
					</div>
				</div>
			</AccordionSection>

			{/* 3. Work Experiences & Internships */}
			<AccordionSection
				title={t("resumeBuilder.form.sections.work")}
				badge={String(
					draft.work_experiences.length + draft.internships.length,
				)}
				isOpen={openSection === "work"}
				onToggle={() => toggle("work")}>
				<div className="flex flex-col gap-3">
					{draft.work_experiences.map((job, idx) => (
						<div
							key={`work-${idx}`}
							className="flex flex-col gap-2 rounded-lg border border-border bg-surface/25 p-2.5">
							<div className="flex items-center justify-between">
								<span className="text-[11px] font-semibold text-accent">
									{t("resumeBuilder.form.workItemTitle", { index: idx + 1 })}
								</span>
								<button
									type="button"
									onClick={() =>
										updateDraft((prev) => ({
											...prev,
											work_experiences: prev.work_experiences.filter(
												(_, i) => i !== idx,
											),
										}))
									}
									className="cursor-pointer rounded p-1 text-primary-red hover:bg-surface">
									<Trash2 className="size-3.5" />
								</button>
							</div>
							<div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.jobTitlePlaceholder")}
									value={job.job_title ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.work_experiences];
											list[idx] = {
												...list[idx],
												job_title: e.target.value || null,
											};
											return { ...prev, work_experiences: list };
										})
									}
								/>
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.companyNamePlaceholder")}
									value={job.company_name ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.work_experiences];
											list[idx] = {
												...list[idx],
												company_name: e.target.value || null,
											};
											return { ...prev, work_experiences: list };
										})
									}
								/>
							</div>
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.durationPlaceholder")}
								value={job.duration ?? ""}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.work_experiences];
										list[idx] = {
											...list[idx],
											duration: e.target.value || null,
										};
										return { ...prev, work_experiences: list };
									})
								}
							/>
							<textarea
								rows={2}
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.responsibilitiesPlaceholder")}
								value={toLines(job.key_responsibilities)}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.work_experiences];
										list[idx] = {
											...list[idx],
											key_responsibilities: fromLines(e.target.value),
										};
										return { ...prev, work_experiences: list };
									})
								}
							/>
							<textarea
								rows={2}
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.achievementsPlaceholder")}
								value={toLines(job.achievements)}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.work_experiences];
										list[idx] = {
											...list[idx],
											achievements: fromLines(e.target.value),
										};
										return { ...prev, work_experiences: list };
									})
								}
							/>
						</div>
					))}

					<div className="flex flex-wrap gap-2">
						<Button
							type="button"
							variant="outline"
							size="sm"
							onClick={() =>
								updateDraft((prev) => ({
									...prev,
									work_experiences: [
										...prev.work_experiences,
										createEmptyWork(),
									],
								}))
							}>
							<Plus className="size-3.5" />
							<span>{t("resumeBuilder.form.addWork")}</span>
						</Button>
						<Button
							type="button"
							variant="outline"
							size="sm"
							onClick={() =>
								updateDraft((prev) => ({
									...prev,
									internships: [...prev.internships, createEmptyInternship()],
								}))
							}>
							<Plus className="size-3.5" />
							<span>{t("resumeBuilder.form.addInternship")}</span>
						</Button>
					</div>

					{draft.internships.map((intern, idx) => (
						<div
							key={`intern-${idx}`}
							className="flex flex-col gap-2 rounded-lg border border-border bg-surface/25 p-2.5">
							<div className="flex items-center justify-between">
								<span className="text-[11px] font-semibold text-informational">
									{t("resumeBuilder.form.internshipItemTitle", {
										index: idx + 1,
									})}
								</span>
								<button
									type="button"
									onClick={() =>
										updateDraft((prev) => ({
											...prev,
											internships: prev.internships.filter((_, i) => i !== idx),
										}))
									}
									className="cursor-pointer rounded p-1 text-primary-red hover:bg-surface">
									<Trash2 className="size-3.5" />
								</button>
							</div>
							<div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.rolePlaceholder")}
									value={intern.role ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.internships];
											list[idx] = {
												...list[idx],
												role: e.target.value || null,
											};
											return { ...prev, internships: list };
										})
									}
								/>
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.companyPlaceholder")}
									value={intern.company_name ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.internships];
											list[idx] = {
												...list[idx],
												company_name: e.target.value || null,
											};
											return { ...prev, internships: list };
										})
									}
								/>
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.shortDurationPlaceholder")}
									value={intern.duration ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.internships];
											list[idx] = {
												...list[idx],
												duration: e.target.value || null,
											};
											return { ...prev, internships: list };
										})
									}
								/>
							</div>
						</div>
					))}
				</div>
			</AccordionSection>

			{/* 4. Education */}
			<AccordionSection
				title={t("resumeBuilder.form.sections.education")}
				badge={String(draft.educations.length)}
				isOpen={openSection === "education"}
				onToggle={() => toggle("education")}>
				<div className="flex flex-col gap-3">
					{draft.educations.map((edu, idx) => (
						<div
							key={`edu-${idx}`}
							className="flex flex-col gap-2 rounded-lg border border-border bg-surface/25 p-2.5">
							<div className="flex items-center justify-between">
								<span className="text-[11px] font-semibold text-accent">
									{t("resumeBuilder.form.educationItemTitle", {
										index: idx + 1,
									})}
								</span>
								<button
									type="button"
									onClick={() =>
										updateDraft((prev) => ({
											...prev,
											educations: prev.educations.filter((_, i) => i !== idx),
										}))
									}
									className="cursor-pointer rounded p-1 text-primary-red hover:bg-surface">
									<Trash2 className="size-3.5" />
								</button>
							</div>
							<div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.degreePlaceholder")}
									value={edu.degree ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.educations];
											list[idx] = {
												...list[idx],
												degree: e.target.value || null,
											};
											return { ...prev, educations: list };
										})
									}
								/>
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.fieldOfStudyPlaceholder")}
									value={edu.field_of_study ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.educations];
											list[idx] = {
												...list[idx],
												field_of_study: e.target.value || null,
											};
											return { ...prev, educations: list };
										})
									}
								/>
							</div>
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.institutionPlaceholder")}
								value={edu.institution_name ?? ""}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.educations];
										list[idx] = {
											...list[idx],
											institution_name: e.target.value || null,
										};
										return { ...prev, educations: list };
									})
								}
							/>
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.relevantCoursesPlaceholder")}
								value={toCommaList(edu.relevant_courses)}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.educations];
										list[idx] = {
											...list[idx],
											relevant_courses: fromCommaList(e.target.value),
										};
										return { ...prev, educations: list };
									})
								}
							/>
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder={t(
									"resumeBuilder.form.academicProjectsPlaceholder",
								)}
								value={toCommaList(edu.academic_projects)}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.educations];
										list[idx] = {
											...list[idx],
											academic_projects: fromCommaList(e.target.value),
										};
										return { ...prev, educations: list };
									})
								}
							/>
						</div>
					))}
					<Button
						type="button"
						variant="outline"
						size="sm"
						className="self-start"
						onClick={() =>
							updateDraft((prev) => ({
								...prev,
								educations: [...prev.educations, createEmptyEducation()],
							}))
						}>
						<Plus className="size-3.5" />
						<span>{t("resumeBuilder.form.addEducation")}</span>
					</Button>
				</div>
			</AccordionSection>

			{/* 5. Skills, Tools & Languages */}
			<AccordionSection
				title={t("resumeBuilder.form.sections.skills")}
				badge={String(draft.skills.length)}
				isOpen={openSection === "skills"}
				onToggle={() => toggle("skills")}>
				<div className="flex flex-col gap-3">
					<div className="flex flex-col gap-2">
						<span className="text-[11px] font-semibold text-primary-text">
							{t("resumeBuilder.form.technicalSkills")}
						</span>
						{draft.skills.map((skill, idx) => (
							<div
								key={`skill-${idx}`}
								className="flex items-center gap-1.5">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.skillNamePlaceholder")}
									value={skill.name}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.skills];
											list[idx] = { ...list[idx], name: e.target.value };
											return { ...prev, skills: list };
										})
									}
								/>
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.skillLevelPlaceholder")}
									value={skill.level ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.skills];
											list[idx] = {
												...list[idx],
												level: e.target.value || null,
											};
											return { ...prev, skills: list };
										})
									}
								/>
								<button
									type="button"
									onClick={() =>
										updateDraft((prev) => ({
											...prev,
											skills: prev.skills.filter((_, i) => i !== idx),
										}))
									}
									className="shrink-0 cursor-pointer rounded p-1.5 text-primary-red hover:bg-surface">
									<Trash2 className="size-3.5" />
								</button>
							</div>
						))}
						<Button
							type="button"
							variant="outline"
							size="sm"
							className="self-start"
							onClick={() =>
								updateDraft((prev) => ({
									...prev,
									skills: [...prev.skills, createEmptySkill()],
								}))
							}>
							<Plus className="size-3.5" />
							<span>{t("resumeBuilder.form.addSkill")}</span>
						</Button>
					</div>

					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.toolsPlatforms")}
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.toolsPlatformsPlaceholder")}
							value={toCommaList(draft.tools_platforms)}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									tools_platforms: fromCommaList(e.target.value),
								}))
							}
						/>
					</div>

					<div className="flex flex-col gap-2">
						<span className="text-[11px] font-semibold text-primary-text">
							{t("resumeBuilder.form.languages")}
						</span>
						{draft.languages.map((lang, idx) => (
							<div
								key={`lang-${idx}`}
								className="flex items-center gap-1.5">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.languageNamePlaceholder")}
									value={lang.name}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.languages];
											list[idx] = { ...list[idx], name: e.target.value };
											return { ...prev, languages: list };
										})
									}
								/>
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.languageLevelPlaceholder")}
									value={lang.level ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.languages];
											list[idx] = {
												...list[idx],
												level: e.target.value || null,
											};
											return { ...prev, languages: list };
										})
									}
								/>
								<button
									type="button"
									onClick={() =>
										updateDraft((prev) => ({
											...prev,
											languages: prev.languages.filter((_, i) => i !== idx),
										}))
									}
									className="shrink-0 cursor-pointer rounded p-1.5 text-primary-red hover:bg-surface">
									<Trash2 className="size-3.5" />
								</button>
							</div>
						))}
						<Button
							type="button"
							variant="outline"
							size="sm"
							className="self-start"
							onClick={() =>
								updateDraft((prev) => ({
									...prev,
									languages: [...prev.languages, createEmptyLanguage()],
								}))
							}>
							<Plus className="size-3.5" />
							<span>{t("resumeBuilder.form.addLanguage")}</span>
						</Button>
					</div>
				</div>
			</AccordionSection>

			{/* 6. Projects, Certificates & Interests */}
			<AccordionSection
				title={t("resumeBuilder.form.sections.projects")}
				badge={String(draft.projects.length + draft.certificates.length)}
				isOpen={openSection === "projects"}
				onToggle={() => toggle("projects")}>
				<div className="flex flex-col gap-3">
					{draft.projects.map((proj, idx) => (
						<div
							key={`proj-${idx}`}
							className="flex flex-col gap-2 rounded-lg border border-border bg-surface/25 p-2.5">
							<div className="flex items-center justify-between">
								<span className="text-[11px] font-semibold text-accent">
									{t("resumeBuilder.form.projectItemTitle", { index: idx + 1 })}
								</span>
								<button
									type="button"
									onClick={() =>
										updateDraft((prev) => ({
											...prev,
											projects: prev.projects.filter((_, i) => i !== idx),
										}))
									}
									className="cursor-pointer rounded p-1 text-primary-red hover:bg-surface">
									<Trash2 className="size-3.5" />
								</button>
							</div>
							<div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.projectNamePlaceholder")}
									value={proj.name}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.projects];
											list[idx] = { ...list[idx], name: e.target.value };
											return { ...prev, projects: list };
										})
									}
								/>
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder={t("resumeBuilder.form.projectRolePlaceholder")}
									value={proj.role ?? ""}
									onChange={(e) =>
										updateDraft((prev) => {
											const list = [...prev.projects];
											list[idx] = {
												...list[idx],
												role: e.target.value || null,
											};
											return { ...prev, projects: list };
										})
									}
								/>
							</div>
							<textarea
								rows={2}
								className={INPUT_CLASS}
								placeholder={t(
									"resumeBuilder.form.projectDescriptionPlaceholder",
								)}
								value={proj.description ?? ""}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.projects];
										list[idx] = {
											...list[idx],
											description: e.target.value || null,
										};
										return { ...prev, projects: list };
									})
								}
							/>
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.techStackPlaceholder")}
								value={toCommaList(proj.tech_stack)}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.projects];
										list[idx] = {
											...list[idx],
											tech_stack: fromCommaList(e.target.value),
										};
										return { ...prev, projects: list };
									})
								}
							/>
							<input
								type="text"
								dir="ltr"
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.projectUrlPlaceholder")}
								value={proj.url ?? ""}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.projects];
										list[idx] = { ...list[idx], url: e.target.value || null };
										return { ...prev, projects: list };
									})
								}
							/>
						</div>
					))}

					<div className="flex flex-wrap gap-2">
						<Button
							type="button"
							variant="outline"
							size="sm"
							onClick={() =>
								updateDraft((prev) => ({
									...prev,
									projects: [...prev.projects, createEmptyProject()],
								}))
							}>
							<Plus className="size-3.5" />
							<span>{t("resumeBuilder.form.addProject")}</span>
						</Button>
						<Button
							type="button"
							variant="outline"
							size="sm"
							onClick={() =>
								updateDraft((prev) => ({
									...prev,
									certificates: [
										...prev.certificates,
										createEmptyCertificate(),
									],
								}))
							}>
							<Plus className="size-3.5" />
							<span>{t("resumeBuilder.form.addCertificate")}</span>
						</Button>
					</div>

					{draft.certificates.map((cert, idx) => (
						<div
							key={`cert-${idx}`}
							className="flex items-center gap-1.5">
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder={t("resumeBuilder.form.certificateNamePlaceholder")}
								value={cert.name}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.certificates];
										list[idx] = { ...list[idx], name: e.target.value };
										return { ...prev, certificates: list };
									})
								}
							/>
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder={t(
									"resumeBuilder.form.certificateIssuerPlaceholder",
								)}
								value={cert.issuer ?? ""}
								onChange={(e) =>
									updateDraft((prev) => {
										const list = [...prev.certificates];
										list[idx] = {
											...list[idx],
											issuer: e.target.value || null,
										};
										return { ...prev, certificates: list };
									})
								}
							/>
							<button
								type="button"
								onClick={() =>
									updateDraft((prev) => ({
										...prev,
										certificates: prev.certificates.filter((_, i) => i !== idx),
									}))
								}
								className="shrink-0 cursor-pointer rounded p-1.5 text-primary-red hover:bg-surface">
								<Trash2 className="size-3.5" />
							</button>
						</div>
					))}

					<div>
						<label className={LABEL_CLASS}>
							{t("resumeBuilder.form.interests")}
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder={t("resumeBuilder.form.interestsPlaceholder")}
							value={toCommaList(draft.interests)}
							onChange={(e) =>
								updateDraft((prev) => ({
									...prev,
									interests: fromCommaList(e.target.value),
								}))
							}
						/>
					</div>
				</div>
			</AccordionSection>

			<Button
				type="submit"
				size="sm"
				disabled={isSaving || !isDirty}
				className="mt-1 w-full justify-center">
				{isSaving ? (
					<>
						<LoaderCircle className="size-4 animate-spin" />
						<span>{t("resumeBuilder.form.savingAndRecalculating")}</span>
					</>
				) : (
					<>
						<Save className="size-4" />
						<span>{t("resumeBuilder.form.saveAndRecalculate")}</span>
					</>
				)}
			</Button>
		</form>
	);
}
