import {
	Clock,
	FileText,
	LayoutGrid,
	Rows3,
	Sparkles,
} from "lucide-react";
import { useTranslation } from "react-i18next";

// Types
import type {
	ExploreLayoutMode,
	ExploreSortMode,
} from "@/apps/user/features/explore/types";
import type { ResumeItem } from "@/apps/user/features/resume/types";

// Components
import Badge from "@/shared/components/ui/Badge";
import Button from "@/shared/components/ui/Button";

// Utils
import { cn } from "@/shared/lib/cn";

interface ExploreToolbarProps {
	sort: ExploreSortMode;
	onSortChange: (sort: ExploreSortMode) => void;
	layoutMode: ExploreLayoutMode;
	onLayoutChange: (mode: ExploreLayoutMode) => void;
	total: number;
	showCount: boolean;
	resumes: ResumeItem[];
	selectedResumeId: number | null;
	onSelectResume: (id: number | string) => void;
	unscoredCount: number;
}

export default function ExploreToolbar({
	sort,
	onSortChange,
	layoutMode,
	onLayoutChange,
	total,
	showCount,
	resumes,
	selectedResumeId,
	onSelectResume,
	unscoredCount,
}: ExploreToolbarProps) {
	const { t } = useTranslation("common");

	return (
		<div className="flex shrink-0 flex-col gap-3 rounded-xl border border-border bg-surface/60 p-3">
			<div className="flex flex-wrap items-center justify-between gap-3">
				<div
					role="tablist"
					aria-label={t("explore.sortLabel")}
					className="inline-flex flex-wrap items-center gap-1.5 rounded-full border border-border bg-background p-1">
					<button
						type="button"
						role="tab"
						aria-selected={sort === "newest"}
						onClick={() => onSortChange("newest")}
						className={cn(
							"inline-flex cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
							sort === "newest"
								? "bg-accent text-on-accent"
								: "text-text-muted hover:bg-surface hover:text-primary-text",
						)}>
						<Clock className="size-4" aria-hidden="true" />
						<span>{t("explore.sortNewest")}</span>
					</button>

					<button
						type="button"
						role="tab"
						aria-selected={sort === "resume_match"}
						onClick={() => onSortChange("resume_match")}
						className={cn(
							"inline-flex cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
							sort === "resume_match"
								? "bg-accent text-on-accent"
								: "text-text-muted hover:bg-surface hover:text-primary-text",
						)}>
						<Sparkles className="size-4" aria-hidden="true" />
						<span>{t("explore.sortResumeMatch")}</span>
					</button>
				</div>

				<div className="flex items-center gap-2">
					{showCount ? (
						<Badge variant={sort === "resume_match" ? "accent" : "muted"}>
							{t("explore.jobsCount", { count: total })}
						</Badge>
					) : null}

					<div
						className="inline-flex items-center gap-1 rounded-full border border-border bg-background p-1"
						role="group"
						aria-label={t("explore.layoutLabel")}>
						<Button
							type="button"
							variant={layoutMode === "grid" ? "default" : "ghost"}
							size="icon"
							aria-pressed={layoutMode === "grid"}
							aria-label={t("explore.layoutGrid")}
							onClick={() => onLayoutChange("grid")}
							className="size-7">
							<LayoutGrid className="size-4" />
						</Button>
						<Button
							type="button"
							variant={layoutMode === "feed" ? "default" : "ghost"}
							size="icon"
							aria-pressed={layoutMode === "feed"}
							aria-label={t("explore.layoutFeed")}
							onClick={() => onLayoutChange("feed")}
							className="size-7">
							<Rows3 className="size-4" />
						</Button>
					</div>
				</div>
			</div>

			{sort === "resume_match" &&
			selectedResumeId !== null &&
			resumes.length > 0 ? (
				<div className="flex flex-col gap-2 border-t border-border pt-2.5">
					<div className="flex flex-wrap items-center gap-2">
						<span className="text-xs font-medium text-text-muted">
							{t("explore.selectedResumeLabel")}
						</span>
						<div className="flex flex-wrap items-center gap-1.5">
							{resumes.map((resume) => {
								const isSelected = Number(resume.id) === selectedResumeId;
								return (
									<button
										type="button"
										key={resume.id}
										aria-pressed={isSelected}
										onClick={() => onSelectResume(resume.id)}
										className={cn(
											"inline-flex max-w-60 cursor-pointer items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
											isSelected
												? "border-accent bg-accent-soft text-accent"
												: "border-border bg-background text-primary-text hover:border-accent/60 hover:bg-surface",
										)}>
										<FileText className="size-3.5 shrink-0" aria-hidden="true" />
										<span className="truncate">{resume.title}</span>
									</button>
								);
							})}
						</div>
					</div>

					{unscoredCount > 0 ? (
						<p className="text-xs text-text-muted">
							{t("explore.unscoredNotice", { count: unscoredCount })}
						</p>
					) : null}
				</div>
			) : null}
		</div>
	);
}
