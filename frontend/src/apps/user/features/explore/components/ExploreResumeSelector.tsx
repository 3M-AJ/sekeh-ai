import { FileText, Plus, Sparkles } from "lucide-react";
import { useNavigate } from "react-router";
import { useTranslation } from "react-i18next";

// Types
import type { ResumeItem } from "@/apps/user/features/resume/types";

// Components
import Button from "@/shared/components/ui/Button";
import EmptyState from "@/shared/components/feedback/EmptyState";
import { ResumeListSkeleton } from "@/shared/components/feedback/Skeleton";

interface ExploreResumeSelectorProps {
	resumes: ResumeItem[];
	isLoading: boolean;
	onSelectResume: (id: number | string) => void;
}

export default function ExploreResumeSelector({
	resumes,
	isLoading,
	onSelectResume,
}: ExploreResumeSelectorProps) {
	const { t } = useTranslation("common");
	const navigate = useNavigate();

	if (isLoading) {
		return <ResumeListSkeleton count={3} compact />;
	}

	if (resumes.length === 0) {
		return (
			<div className="flex flex-1 flex-col items-center justify-center gap-4">
				<EmptyState
					message={t("explore.noResumes")}
					icon={FileText}
					className="flex-none pb-2"
				/>
				<Button
					type="button"
					variant="default"
					onClick={() => navigate("/resume")}>
					<Plus className="size-4" />
					<span>{t("explore.goToResumes")}</span>
				</Button>
			</div>
		);
	}

	return (
		<div className="flex flex-col gap-4 rounded-xl border border-border bg-surface/40 p-5">
			<div className="flex items-start gap-3">
				<div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-accent-soft text-accent">
					<Sparkles className="size-5" aria-hidden="true" />
				</div>
				<div className="flex flex-col gap-1">
					<h2 className="text-base font-bold text-primary-text">
						{t("explore.pickResumeTitle")}
					</h2>
					<p className="text-sm text-text-muted">
						{t("explore.pickResumeDescription")}
					</p>
				</div>
			</div>

			<div className="grid w-full grid-cols-3 gap-3 max-lg:grid-cols-2 max-sm:grid-cols-1">
				{resumes.map((resume) => (
					<button
						type="button"
						key={resume.id}
						onClick={() => onSelectResume(resume.id)}
						className="flex cursor-pointer flex-col gap-2 rounded-lg border border-border bg-background p-4 text-start transition-colors duration-150 hover:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
						<div className="flex items-center gap-2 text-accent">
							<FileText className="size-4 shrink-0" aria-hidden="true" />
							<span className="truncate font-semibold text-primary-text">
								{resume.title}
							</span>
						</div>
						<p className="line-clamp-3 text-sm text-text-muted">
							{resume.content}
						</p>
					</button>
				))}
			</div>
		</div>
	);
}
