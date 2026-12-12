import type { FormEvent, KeyboardEvent } from "react";
import {
	AlertCircle,
	CheckCircle2,
	Download,
	FileCode2,
	FileDown,
	FileSpreadsheet,
	LoaderCircle,
	RotateCcw,
	Save,
	Send,
	Sparkles,
} from "lucide-react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";

import Section from "@/shared/components/layout/Section";
import PageTitle from "@/shared/components/layout/PageTitle";
import Button from "@/shared/components/ui/Button";
import LoadingBlock from "@/shared/components/feedback/LoadingBlock";
import {
	toPersianDigits,
	useResumeBuilder,
} from "@/apps/user/features/resume-builder/hooks/useResumeBuilder";
import type { ResumeSchema } from "@/apps/user/features/resume-builder/types";

function StructuredResumePreview({ data }: { data: ResumeSchema }) {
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
			<p className="text-sm text-text-muted">
				{t("resumeBuilder.preview.empty")}
			</p>
		);
	}

	return (
		<div className="flex flex-col gap-4 text-sm text-primary-text">
			{(fullName || contacts.length > 0) && (
				<div className="border-b border-border pb-3">
					{fullName && (
						<h4 className="text-base font-bold text-primary-text">
							{fullName}
						</h4>
					)}
					{contacts.length > 0 && (
						<div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-text-muted">
							{contacts.map((item) => (
								<span key={item} dir="auto">
									{item}
								</span>
							))}
						</div>
					)}
				</div>
			)}

			{data.professional_summary && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.professionalSummary")}
					</h5>
					<p className="mt-1 leading-relaxed text-primary-text">
						{data.professional_summary}
					</p>
				</div>
			)}

			{data.career_objective && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.careerObjective")}
					</h5>
					<p className="mt-1 leading-relaxed text-primary-text">
						{data.career_objective}
					</p>
				</div>
			)}

			{data.work_experiences.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.workExperiences")}
					</h5>
					<div className="mt-2 flex flex-col gap-3">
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
									key={`${job.company_name ?? "job"}-${idx}`}
									className="rounded-lg border border-border bg-surface/50 p-3">
									<div className="flex flex-wrap items-center justify-between gap-2">
										<span className="font-semibold">
											{[job.job_title, job.company_name]
												.filter(Boolean)
												.join(" — ") ||
												t("resumeBuilder.preview.workFallbackTitle")}
										</span>
										{dateLabel && (
											<span className="text-xs text-text-muted">
												{toPersianDigits(dateLabel)}
											</span>
										)}
									</div>
									{job.description && (
										<p className="mt-1 text-xs leading-relaxed text-text-muted">
											{job.description}
										</p>
									)}
									{(job.key_responsibilities.length > 0 ||
										job.achievements.length > 0) && (
										<ul className="mt-1.5 list-inside list-disc space-y-0.5 text-xs">
											{job.key_responsibilities
												.filter((r) => r !== job.description)
												.map((r) => (
													<li key={r}>{r}</li>
												))}
											{job.achievements.map((a) => (
												<li key={a}>{a}</li>
											))}
										</ul>
									)}
								</div>
							);
						})}
					</div>
				</div>
			)}

			{data.internships.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.internships")}
					</h5>
					<div className="mt-2 flex flex-col gap-2">
						{data.internships.map((intern, idx) => (
							<div
								key={`${intern.company_name ?? "intern"}-${idx}`}
								className="rounded-lg border border-border bg-surface/50 p-3 text-xs">
								<p className="font-semibold text-sm">
									{[intern.role, intern.company_name, intern.duration]
										.filter(Boolean)
										.join(" | ")}
								</p>
							</div>
						))}
					</div>
				</div>
			)}

			{data.educations.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.educations")}
					</h5>
					<div className="mt-2 flex flex-col gap-2">
						{data.educations.map((edu, idx) => (
							<div
								key={`${edu.institution_name ?? "edu"}-${idx}`}
								className="rounded-lg border border-border bg-surface/50 p-3">
								<p className="font-semibold">
									{[edu.degree, edu.field_of_study, edu.institution_name]
										.filter(Boolean)
										.join(" | ")}
								</p>
								{edu.relevant_courses.length > 0 && (
									<p className="mt-1 text-xs text-text-muted">
										{t("resumeBuilder.preview.relevantCoursesPrefix")}
										{edu.relevant_courses.join(listSeparator)}
									</p>
								)}
							</div>
						))}
					</div>
				</div>
			)}

			{data.skills.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.skills")}
					</h5>
					<div className="mt-2 flex flex-wrap gap-1.5">
						{data.skills.map((skill) => (
							<span
								key={skill.name}
								className="rounded-full border border-border bg-accent-soft px-2.5 py-1 text-xs font-medium text-primary-text">
								{skill.name}
								{skill.level ? ` (${skill.level})` : ""}
							</span>
						))}
					</div>
				</div>
			)}

			{data.tools_platforms.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.toolsPlatforms")}
					</h5>
					<p className="mt-1 text-xs text-primary-text">
						{data.tools_platforms.join(listSeparator)}
					</p>
				</div>
			)}

			{data.projects.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.projects")}
					</h5>
					<div className="mt-2 flex flex-col gap-2">
						{data.projects.map((proj, idx) => (
							<div
								key={`${proj.name}-${idx}`}
								className="rounded-lg border border-border bg-surface/50 p-3">
								<p className="font-semibold">
									{[proj.name, proj.role].filter(Boolean).join(" — ")}
								</p>
								{(proj.description || proj.problem_statement) && (
									<p className="mt-1 text-xs text-text-muted">
										{proj.description || proj.problem_statement}
									</p>
								)}
								{proj.tech_stack.length > 0 && (
									<p className="mt-1 text-xs text-text-muted">
										{t("resumeBuilder.preview.techStackPrefix")}
										{proj.tech_stack.join(listSeparator)}
									</p>
								)}
							</div>
						))}
					</div>
				</div>
			)}

			{data.languages.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.languages")}
					</h5>
					<div className="mt-1 flex flex-wrap gap-2 text-xs">
						{data.languages.map((lang) => (
							<span
								key={lang.name}
								className="rounded-md border border-border px-2 py-0.5">
								{lang.name}
								{lang.level ? ` — ${lang.level}` : ""}
							</span>
						))}
					</div>
				</div>
			)}

			{data.certificates.length > 0 && (
				<div>
					<h5 className="font-semibold text-accent">
						{t("resumeBuilder.preview.certificates")}
					</h5>
					<ul className="mt-1 list-inside list-disc space-y-1 text-xs">
						{data.certificates.map((cert, idx) => (
							<li key={`${cert.name}-${idx}`}>
								{[cert.name, cert.issuer].filter(Boolean).join(" — ")}
							</li>
						))}
					</ul>
				</div>
			)}
		</div>
	);
}

export default function ResumeBuilderPage() {
	const { t } = useTranslation("common");
	const {
		session,
		savedResumes,
		selectedImportId,
		rawText,
		setRawText,
		answerText,
		setAnswerText,
		customTitle,
		setCustomTitle,
		finalizedResume,
		error,
		maxInputChars,
		isRestoring,
		isLoadingResumes,
		isImporting,
		isSubmitting,
		isFinalizing,
		isDownloadingJson,
		isDownloadingPdf,
		isDeleting,
		isBusy,
		handleImportSavedResume,
		startSession,
		submitAnswer,
		finalizeCurrentSession,
		downloadJson,
		downloadPdf,
		resetOrDeleteSession,
	} = useResumeBuilder();

	const handleStartSubmit = (e: FormEvent<HTMLFormElement>) => {
		e.preventDefault();
		void startSession();
	};

	const handleAnswerSubmit = (e: FormEvent<HTMLFormElement>) => {
		e.preventDefault();
		void submitAnswer();
	};

	const handleAnswerKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
		if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
			e.preventDefault();
			if (answerText.trim() && !isBusy) {
				void submitAnswer();
			}
		}
	};

	const scoreRounded = session
		? Math.round(session.coverage_score ?? 0)
		: 0;

	return (
		<Section
			title={
				<PageTitle
					icon={Sparkles}
					title={t("resumeBuilder.pageTitle")}
					desc={t("resumeBuilder.pageDescription")}
				/>
			}
			header={
				session ? (
					<div className="flex flex-wrap items-center gap-2">
						<Button
							variant="outline"
							size="sm"
							onClick={() => void downloadJson()}
							disabled={isDownloadingJson || isBusy}>
							{isDownloadingJson ? (
								<LoaderCircle className="size-4 animate-spin" />
							) : (
								<FileCode2 className="size-4" />
							)}
							<span>{t("resumeBuilder.downloadJson")}</span>
						</Button>

						<Button
							variant="outline"
							size="sm"
							onClick={() => void downloadPdf()}
							disabled={isDownloadingPdf || isBusy}>
							{isDownloadingPdf ? (
								<LoaderCircle className="size-4 animate-spin" />
							) : (
								<FileDown className="size-4" />
							)}
							<span>{t("resumeBuilder.downloadPdf")}</span>
						</Button>

						<Button
							variant="ghost"
							size="sm"
							onClick={() => void resetOrDeleteSession()}
							disabled={isBusy}>
							{isDeleting ? (
								<LoaderCircle className="size-4 animate-spin" />
							) : (
								<RotateCcw className="size-4" />
							)}
							<span>{t("resumeBuilder.newSession")}</span>
						</Button>
					</div>
				) : null
			}>
			{error && (
				<div
					role="alert"
					className="flex items-start gap-2 rounded-xl border border-primary-red/40 bg-primary-red/10 p-3.5 text-sm text-primary-text">
					<AlertCircle className="mt-0.5 size-4 shrink-0 text-primary-red" />
					<span>{error}</span>
				</div>
			)}

			{isRestoring ? (
				<div className="flex flex-col items-center justify-center gap-2 py-8">
					<LoadingBlock className="py-2" />
					<p className="text-sm text-text-muted">
						{t("resumeBuilder.restoringSession")}
					</p>
				</div>
			) : !session ? (
				<form
					onSubmit={handleStartSubmit}
					className="flex flex-col gap-5 rounded-2xl border border-border bg-background p-5 md:p-6">
					<div className="flex flex-col gap-2">
						<h2 className="text-lg font-semibold text-primary-text">
							{t("resumeBuilder.startHeading")}
						</h2>
						<p className="text-sm text-text-muted">
							{t("resumeBuilder.startSubheading")}
						</p>
					</div>

					<div className="flex flex-col gap-2">
						<label
							htmlFor="import-resume-select"
							className="text-sm font-medium text-primary-text">
							{t("resumeBuilder.importLabel")}
						</label>
						<div className="flex flex-wrap items-center gap-2">
							<select
								id="import-resume-select"
								value={selectedImportId}
								onChange={(e) =>
									void handleImportSavedResume(e.target.value)
								}
								disabled={isLoadingResumes || isBusy}
								className="h-10 min-w-[240px] flex-1 rounded-xl border border-border bg-surface/40 px-3 text-sm text-primary-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50">
								<option value="">
									{isLoadingResumes
										? t("resumeBuilder.loadingSavedResumes")
										: savedResumes.length === 0
											? t("resumeBuilder.noSavedResumes")
											: t("resumeBuilder.selectSavedResume")}
								</option>
								{savedResumes.map((item) => (
									<option key={item.id} value={String(item.id)}>
										{item.title}
									</option>
								))}
							</select>
							{isImporting && (
								<span className="inline-flex items-center gap-1.5 text-xs text-text-muted">
									<LoaderCircle className="size-4 animate-spin" />
									{t("resumeBuilder.importing")}
								</span>
							)}
						</div>
					</div>

					<div className="flex flex-col gap-2">
						<label
							htmlFor="raw-resume-textarea"
							className="text-sm font-medium text-primary-text">
							{t("resumeBuilder.rawTextLabel")}
						</label>
						<textarea
							id="raw-resume-textarea"
							rows={8}
							maxLength={maxInputChars}
							value={rawText}
							onChange={(e) => setRawText(e.target.value)}
							disabled={isBusy}
							placeholder={t("resumeBuilder.rawTextPlaceholder")}
							className="w-full resize-y rounded-xl border border-border bg-surface/30 p-3.5 text-sm leading-relaxed text-primary-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
						/>
						<div className="flex flex-wrap items-center justify-between gap-3 pt-1">
							<span className="text-xs text-text-muted">
								{toPersianDigits(rawText.length)} /{" "}
								{toPersianDigits(maxInputChars.toLocaleString("en-US"))}
							</span>
							<Button
								type="submit"
								disabled={
									isBusy ||
									(!rawText.trim() && !selectedImportId)
								}>
								{isSubmitting ? (
									<>
										<LoaderCircle className="size-4 animate-spin" />
										<span>{t("resumeBuilder.processing")}</span>
									</>
								) : (
									<>
										<FileSpreadsheet className="size-4" />
										<span>{t("resumeBuilder.startButton")}</span>
									</>
								)}
							</Button>
						</div>
					</div>
				</form>
			) : (
				<div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
					{/* Right Column (in RTL): Conversation, Current Question & Finalize */}
					<div className="flex flex-col gap-4 lg:col-span-7">
						{/* Current Question / Completion Card */}
						<div className="rounded-2xl border border-border bg-background p-4 md:p-5">
							<div className="flex items-center justify-between gap-2">
								<span className="text-xs font-semibold text-accent">
									{session.next_question
										? `${t("resumeBuilder.questionStep")} (${t(
												"resumeBuilder.questionProgress",
												{
													current: toPersianDigits(session.question_count),
													total: toPersianDigits(session.max_questions),
												},
											)})`
										: t("resumeBuilder.completedBadge")}
								</span>
								<span className="rounded-full bg-surface px-2.5 py-0.5 text-xs text-text-muted">
									{session.status === "finalized"
										? t("resumeBuilder.statusFinalized")
										: session.is_complete
											? t("resumeBuilder.statusCompleted")
											: t("resumeBuilder.statusCollecting")}
								</span>
							</div>

							{session.next_question ? (
								<p className="mt-3 text-base font-semibold leading-relaxed text-primary-text">
									{session.next_question}
								</p>
							) : (
								<div className="mt-3 flex items-start gap-2 rounded-xl bg-match-soft p-3 text-sm text-primary-text">
									<CheckCircle2 className="mt-0.5 size-4 shrink-0 text-match" />
									<span>{t("resumeBuilder.completedMessage")}</span>
								</div>
							)}

							<form
								onSubmit={handleAnswerSubmit}
								className="mt-4 flex flex-col gap-2.5">
								<textarea
									rows={3}
									maxLength={maxInputChars}
									value={answerText}
									onChange={(e) => setAnswerText(e.target.value)}
									onKeyDown={handleAnswerKeyDown}
									disabled={isBusy}
									placeholder={
										session.next_question
											? t("resumeBuilder.answerPlaceholder")
											: t("resumeBuilder.additionalDetailPlaceholder")
									}
									className="w-full resize-y rounded-xl border border-border bg-surface/30 p-3 text-sm leading-relaxed text-primary-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
								/>
								<div className="flex flex-wrap items-center justify-between gap-2">
									<span className="text-xs text-text-muted">
										{toPersianDigits(answerText.length)} /{" "}
										{toPersianDigits(maxInputChars.toLocaleString("en-US"))}
									</span>
									<Button
										type="submit"
										size="sm"
										disabled={isBusy || !answerText.trim()}>
										{isSubmitting ? (
											<>
												<LoaderCircle className="size-4 animate-spin" />
												<span>{t("resumeBuilder.processing")}</span>
											</>
										) : (
											<>
												<Send className="size-4" />
												<span>{t("resumeBuilder.sendAnswer")}</span>
											</>
										)}
									</Button>
								</div>
							</form>
						</div>

						{/* Finalize & Save to My Resumes Card */}
						<div className="rounded-2xl border border-border bg-background p-4 md:p-5">
							<h3 className="text-sm font-semibold text-primary-text">
								{t("resumeBuilder.finalizeHeading")}
							</h3>
							<p className="mt-1 text-xs text-text-muted">
								{t("resumeBuilder.finalizeDescription")}
							</p>

							<div className="mt-3 flex flex-col gap-2.5 sm:flex-row sm:items-center">
								<input
									type="text"
									maxLength={120}
									value={customTitle}
									onChange={(e) => setCustomTitle(e.target.value)}
									disabled={isBusy}
									placeholder={t("resumeBuilder.titleInputPlaceholder")}
									className="h-10 flex-1 rounded-xl border border-border bg-surface/30 px-3 text-sm text-primary-text placeholder:text-text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
								/>
								<Button
									type="button"
									onClick={() => void finalizeCurrentSession()}
									disabled={isBusy}>
									{isFinalizing ? (
										<>
											<LoaderCircle className="size-4 animate-spin" />
											<span>{t("resumeBuilder.saving")}</span>
										</>
									) : (
										<>
											<Save className="size-4" />
											<span>{t("resumeBuilder.finalizeButton")}</span>
										</>
									)}
								</Button>
							</div>

							{(finalizedResume || session.status === "finalized") && (
								<div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-match/40 bg-match-soft p-3 text-xs text-primary-text">
									<span>
										{finalizedResume
											? `${t("resumeBuilder.savedSuccessPrefix")} «${finalizedResume.title}»`
											: t("resumeBuilder.alreadySavedNote")}
									</span>
									<Link
										to="/resume"
										className="font-semibold text-accent underline underline-offset-4">
										{t("resumeBuilder.viewMyResumes")}
									</Link>
								</div>
							)}
						</div>

						{/* Conversation History */}
						<div className="rounded-2xl border border-border bg-background p-4 md:p-5">
							<h3 className="text-sm font-semibold text-primary-text">
								{t("resumeBuilder.historyHeading")}
							</h3>
							<div className="mt-3 flex max-h-80 flex-col gap-2.5 overflow-y-auto scrollbar-gray pe-1">
								{session.messages.map((msg, idx) => (
									<div
										key={`${msg.role}-${idx}`}
										className={
											msg.role === "user"
												? "ms-auto max-w-[88%] rounded-2xl rounded-ee-sm bg-accent-soft px-3.5 py-2.5 text-sm text-primary-text"
												: "me-auto max-w-[88%] rounded-2xl rounded-es-sm border border-border bg-surface/60 px-3.5 py-2.5 text-sm text-primary-text"
										}>
										<p className="whitespace-pre-wrap leading-relaxed">
											{msg.content}
										</p>
									</div>
								))}
							</div>
						</div>
					</div>

					{/* Left Column (in RTL): Coverage Score, Gaps & Live Structured Preview */}
					<div className="flex flex-col gap-4 lg:col-span-5">
						{/* Coverage Score & 5-Node Breakdown */}
						<div className="rounded-2xl border border-border bg-background p-4 md:p-5">
							<div className="flex items-center justify-between gap-3">
								<div>
									<h3 className="text-sm font-semibold text-primary-text">
										{t("resumeBuilder.coverageTitle")}
									</h3>
									<p className="mt-0.5 text-xs text-text-muted">
										{t("resumeBuilder.coverageSubtitle")}
									</p>
								</div>
								<div className="flex size-14 shrink-0 items-center justify-center rounded-full bg-accent-soft text-base font-bold text-accent">
									{t("resumeBuilder.percentValue", {
										value: toPersianDigits(scoreRounded),
									})}
								</div>
							</div>

							<div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-surface">
								<div
									className="h-full rounded-full bg-accent transition-all duration-300"
									style={{ width: `${Math.min(100, Math.max(0, scoreRounded))}%` }}
								/>
							</div>

							{session.coverage_graph?.nodes && (
								<div className="mt-4 flex flex-col gap-2">
									{Object.entries(session.coverage_graph.nodes).map(
										([nodeKey, node]) => {
											const pct = Math.round(node.score ?? 0);
											return (
												<div key={nodeKey} className="text-xs">
													<div className="flex items-center justify-between text-text-muted">
														<span>{node.label}</span>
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
															style={{
																width: `${Math.min(100, Math.max(0, pct))}%`,
															}}
														/>
													</div>
												</div>
											);
										},
									)}
								</div>
							)}
						</div>

						{/* Deficiencies / Gaps */}
						<div className="rounded-2xl border border-border bg-background p-4 md:p-5">
							<h3 className="text-sm font-semibold text-primary-text">
								{t("resumeBuilder.gapsHeading")} (
								{toPersianDigits(session.deficiencies.length)})
							</h3>
							{session.deficiencies.length === 0 ? (
								<p className="mt-2 text-xs text-match">
									{t("resumeBuilder.noGaps")}
								</p>
							) : (
								<ul className="mt-2.5 max-h-56 list-inside list-disc space-y-1.5 overflow-y-auto scrollbar-gray text-xs leading-relaxed text-text-muted">
									{session.deficiencies.map((gap) => (
										<li key={gap}>{gap}</li>
									))}
								</ul>
							)}
						</div>

						{/* Live Structured Data Preview */}
						<div className="rounded-2xl border border-border bg-background p-4 md:p-5">
							<div className="mb-3 flex items-center justify-between border-b border-border pb-2.5">
								<h3 className="text-sm font-semibold text-primary-text">
									{t("resumeBuilder.livePreviewHeading")}
								</h3>
								<div className="flex items-center gap-1.5">
									<button
										type="button"
										onClick={() => void downloadPdf()}
										disabled={isDownloadingPdf || isBusy}
										className="inline-flex cursor-pointer items-center gap-1 text-xs font-medium text-accent hover:underline disabled:opacity-50">
										<Download className="size-3.5" />
										<span>PDF</span>
									</button>
								</div>
							</div>
							<StructuredResumePreview data={session.structured_data} />
						</div>
					</div>
				</div>
			)}
		</Section>
	);
}
