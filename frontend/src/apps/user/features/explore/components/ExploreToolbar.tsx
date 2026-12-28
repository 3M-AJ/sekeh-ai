import { Clock, FileText, Rows3, Sparkles } from "lucide-react";
import { useTranslation } from "react-i18next";

// Types
import type {
	ExploreLayoutMode,
	ExploreSortMode,
} from "@/apps/user/features/explore/types";
import type { ResumeItem } from "@/apps/user/features/resume/types";

// Components
import Badge from "@/shared/components/ui/Badge";
import Switch from "@/shared/components/ui/Switch";
import Tabs from "@/shared/components/ui/Tabs";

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
	hideLayoutSwitch?: boolean;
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
	hideLayoutSwitch = false,
}: ExploreToolbarProps) {
	const { t } = useTranslation("common");

	return (
		<div className="flex shrink-0 flex-col gap-3 rounded-xl border border-border bg-surface/60 p-3">
			<div className="flex flex-wrap items-center justify-between gap-3">
				<Tabs
					variant="pills"
					aria-label={t("explore.sortLabel")}
					value={sort}
					onValueChange={(value) => onSortChange(value as ExploreSortMode)}
					items={[
						{
							value: "newest",
							label: t("explore.sortNewest"),
							icon: <Clock className="size-4" aria-hidden="true" />,
						},
						{
							value: "resume_match",
							label: t("explore.sortResumeMatch"),
							icon: <Sparkles className="size-4" aria-hidden="true" />,
						},
					]}
				/>

				<div className="flex items-center gap-2">
					{showCount ? (
						<Badge variant={sort === "resume_match" ? "accent" : "muted"}>
							{t("explore.jobsCount", { count: total })}
						</Badge>
					) : null}

					{hideLayoutSwitch ? null : (
						<Switch
							variant="accent"
							checked={layoutMode === "feed"}
							onCheckedChange={(checked) =>
								onLayoutChange(checked ? "feed" : "grid")
							}
							label={
								<>
									<Rows3 className="size-4" aria-hidden="true" />
									<span className="sr-only">
										{t("explore.layoutSwitchFeed")}
									</span>
								</>
							}
							aria-label={t("explore.layoutLabel")}
						/>
					)}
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
