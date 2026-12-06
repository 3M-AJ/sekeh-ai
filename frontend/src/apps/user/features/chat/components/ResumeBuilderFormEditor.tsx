import { useEffect, useState } from "react";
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
				className="flex w-full cursor-pointer items-center justify-between gap-2 px-3 py-2.5 text-right transition-colors hover:bg-surface/40">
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
	const [draft, setDraft] = useState<ResumeSchema>(data);
	const [isDirty, setIsDirty] = useState(false);
	const [openSection, setOpenSection] = useState<string>("personal");

	useEffect(() => {
		setDraft(data);
		setIsDirty(false);
	}, [data]);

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
				title="اطلاعات فردی و تماس"
				isOpen={openSection === "personal"}
				onToggle={() => toggle("personal")}>
				<div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
					<div className="sm:col-span-2">
						<label className={LABEL_CLASS}>نام و نام خانوادگی</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder="مثلاً: علی رضایی"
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
						<label className={LABEL_CLASS}>ایمیل</label>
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
						<label className={LABEL_CLASS}>شماره تماس</label>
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
						<label className={LABEL_CLASS}>شهر</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder="مثلاً: تهران"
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
						<label className={LABEL_CLASS}>کشور</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder="مثلاً: ایران"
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
						<label className={LABEL_CLASS}>لینکدین</label>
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
						<label className={LABEL_CLASS}>گیت‌هاب</label>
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
						<label className={LABEL_CLASS}>وب‌سایت شخصی</label>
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
				title="خلاصه حرفه‌ای و هدف شغلی"
				isOpen={openSection === "summary"}
				onToggle={() => toggle("summary")}>
				<div className="flex flex-col gap-2.5">
					<div>
						<label className={LABEL_CLASS}>خلاصه حرفه‌ای (درباره من)</label>
						<textarea
							rows={3}
							className={INPUT_CLASS}
							placeholder="خلاصه‌ای کوتاه از تخصص و تجربه‌های شما..."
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
						<label className={LABEL_CLASS}>هدف شغلی</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder="مثلاً: توسعه‌دهنده بک‌اند پایتون"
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
							نقاط قوت کلیدی (با ویرگول جدا کنید)
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder="حل مسئله، کار تیمی، مدیریت زمان"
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
				title="سوابق کاری و کارآموزی"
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
									سابقه کاری #{idx + 1}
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
									placeholder="عنوان شغلی"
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
									placeholder="نام شرکت"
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
								placeholder="مدت یا بازه زمانی (مثلاً: ۱۴۰۱ تا اکنون / ۲ سال)"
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
								placeholder="مسئولیت‌ها (هر مورد در یک خط)"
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
								placeholder="دستاوردها (هر مورد در یک خط)"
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
							<span>افزودن سابقه کاری</span>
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
							<span>افزودن کارآموزی</span>
						</Button>
					</div>

					{draft.internships.map((intern, idx) => (
						<div
							key={`intern-${idx}`}
							className="flex flex-col gap-2 rounded-lg border border-border bg-surface/25 p-2.5">
							<div className="flex items-center justify-between">
								<span className="text-[11px] font-semibold text-informational">
									کارآموزی #{idx + 1}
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
									placeholder="نقش"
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
									placeholder="شرکت"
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
									placeholder="مدت"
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
				title="تحصیلات"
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
									تحصیلات #{idx + 1}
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
									placeholder="مقطع (مثلاً: کارشناسی)"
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
									placeholder="رشته تحصیلی"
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
								placeholder="نام دانشگاه یا مؤسسه"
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
								placeholder="دروس یا دوره‌های مرتبط (با ویرگول جدا کنید)"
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
								placeholder="پروژه‌های دانشگاهی یا دستاوردها (با ویرگول جدا کنید)"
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
						<span>افزودن مدرک تحصیلی</span>
					</Button>
				</div>
			</AccordionSection>

			{/* 5. Skills, Tools & Languages */}
			<AccordionSection
				title="مهارت‌ها، ابزارها و زبان‌ها"
				badge={String(draft.skills.length)}
				isOpen={openSection === "skills"}
				onToggle={() => toggle("skills")}>
				<div className="flex flex-col gap-3">
					<div className="flex flex-col gap-2">
						<span className="text-[11px] font-semibold text-primary-text">
							مهارت‌های فنی
						</span>
						{draft.skills.map((skill, idx) => (
							<div
								key={`skill-${idx}`}
								className="flex items-center gap-1.5">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder="نام مهارت (مثلاً: Python)"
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
									placeholder="سطح (مقدماتی/متوسط/پیشرفته)"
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
							<span>افزودن مهارت</span>
						</Button>
					</div>

					<div>
						<label className={LABEL_CLASS}>
							ابزارها و پلتفرم‌ها (با ویرگول جدا کنید)
						</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder="Git، Docker، PostgreSQL، Linux"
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
							زبان‌ها
						</span>
						{draft.languages.map((lang, idx) => (
							<div
								key={`lang-${idx}`}
								className="flex items-center gap-1.5">
								<input
									type="text"
									className={INPUT_CLASS}
									placeholder="زبان (مثلاً: انگلیسی)"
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
									placeholder="سطح (مثلاً: پیشرفته / B2)"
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
							<span>افزودن زبان</span>
						</Button>
					</div>
				</div>
			</AccordionSection>

			{/* 6. Projects, Certificates & Interests */}
			<AccordionSection
				title="پروژه‌ها، گواهینامه‌ها و علایق"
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
									پروژه #{idx + 1}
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
									placeholder="عنوان پروژه"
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
									placeholder="نقش شما"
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
								placeholder="توضیح پروژه و مسئله حل‌شده"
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
								placeholder="فناوری‌ها (با ویرگول جدا کنید)"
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
								placeholder="لینک GitHub یا دمو (https://...)"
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
							<span>افزودن پروژه</span>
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
							<span>افزودن گواهینامه</span>
						</Button>
					</div>

					{draft.certificates.map((cert, idx) => (
						<div
							key={`cert-${idx}`}
							className="flex items-center gap-1.5">
							<input
								type="text"
								className={INPUT_CLASS}
								placeholder="عنوان گواهینامه"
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
								placeholder="صادرکننده"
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
						<label className={LABEL_CLASS}>علایق (با ویرگول جدا کنید)</label>
						<input
							type="text"
							className={INPUT_CLASS}
							placeholder="هوش مصنوعی، نرم‌افزار متن‌باز"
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
						<span>در حال ذخیره و محاسبه درصد...</span>
					</>
				) : (
					<>
						<Save className="size-4" />
						<span>ذخیره تغییرات و محاسبه مجدد درصد</span>
					</>
				)}
			</Button>
		</form>
	);
}
