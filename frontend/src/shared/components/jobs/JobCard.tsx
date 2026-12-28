import { useState } from "react";
import { Bookmark, BriefcaseBusiness } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

// Types
import type { Job } from "@/shared/types";

// Services
import { MarkAPI } from "@/apps/user/features/marks/service/marksService";

// Components
import MatchCircle from "@/shared/components/jobs/MatchCircle";
import Button from "@/shared/components/ui/Button";

// Hooks
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";

// Utils
import { toast } from "@/shared/lib/toast";
import { cn } from "@/shared/lib/cn";

interface JobCardProps extends Job {
	bookmarked?: boolean;
	jobFetchKey?: string;
	sourceSearchChatId?: number;
	className?: string;
}

export default function JobCard(props: JobCardProps) {
	const { t } = useTranslation("common");
	const [showDetails, setShowDetails] = useState(false);
	const baseBookmarked = props.bookmarked ?? false;
	const [savedOverride, setSavedOverride] = useState<{
		base: boolean;
		value: boolean;
	} | null>(null);
	const saved =
		savedOverride && savedOverride.base === baseBookmarked
			? savedOverride.value
			: baseBookmarked;
	const queryClient = useQueryClient();
	const { markCard } = MarkAPI;

	const { mutate: mark } = useCustomMutation(markCard, {
		onSuccess: (data) => {
			if (!data.data.bookmarked)
				toast.success(t("toasts:marks.success.removed"));
			else toast.success(t("toasts:marks.success.saved"));
			setSavedOverride({
				base: baseBookmarked,
				value: data.data.bookmarked,
			});
			queryClient.invalidateQueries({ queryKey: ["allMarked"] });
			if (props.jobFetchKey && props.jobFetchKey !== "allMarked") {
				queryClient.refetchQueries({ queryKey: [props.jobFetchKey] });
			}
		},
	});

	const resolvedTitle = props.job_title || props.title || "";
	const hasMatchScore =
		typeof props.match_percent === "number" &&
		Number.isFinite(props.match_percent);
	const scoreBasisLabel =
		props.score_label ||
		(props.rank_basis === "search_relevance"
			? t("jobs.searchRelevance", { defaultValue: "میزان ارتباط جستجو" })
			: t("jobs.resumeMatch", { defaultValue: "تطابق رزومه" }));

	const hasReviews =
		props.company_reviews != null &&
		typeof props.company_reviews.rating === "number" &&
		Number.isFinite(props.company_reviews.rating);
	const canShowDetails = Boolean(hasReviews || props.paycheck || props.location);

	const subtitleParts = [
		props.company_name?.trim(),
		props.location?.trim(),
		props.source_site?.trim(),
	].filter(Boolean);

	return (
		<div
			className={cn(
				"flex min-h-75 w-full flex-col gap-2.5 rounded-lg border border-border bg-background px-2.5 py-2 transition-colors duration-150 hover:border-accent/50",
				props.className,
			)}>
			<div className="flex shrink-0 items-center gap-4">
				{hasMatchScore ? (
					<div className="flex w-14 shrink-0 flex-col items-center gap-0.5">
						<MatchCircle percentage={props.match_percent as number} />
						<span className="text-center text-[10px] leading-tight text-text-muted">
							{scoreBasisLabel}
						</span>
					</div>
				) : (
					<div
						aria-hidden="true"
						className="flex size-12 shrink-0 items-center justify-center rounded-full bg-accent-soft text-accent">
						<BriefcaseBusiness className="size-5" />
					</div>
				)}
				<div className="flex min-w-0 flex-col gap-0.5">
					<h2 className="line-clamp-2 text-base font-bold text-primary-text">
						{resolvedTitle}
					</h2>
					{subtitleParts.length > 0 ? (
						<p className="line-clamp-2 text-sm text-text-muted">
							{subtitleParts.join(" · ")}
						</p>
					) : null}
				</div>
			</div>
			{showDetails ? (
				<DetailsView
					paycheck={props.paycheck ?? undefined}
					location={props.location ?? undefined}
					company_name={props.company_name}
					source_site={props.source_site}
					company_reviews={hasReviews ? props.company_reviews ?? undefined : undefined}
				/>
			) : (
				<OverView requirements={props.requirements ?? []} />
			)}

			<div className="flex h-7 shrink-0 items-center justify-between gap-2 text-xs">
				<Button
					onClick={() => setShowDetails((prev) => !prev)}
					disabled={!canShowDetails}
					className="h-full w-full rounded-full text-xs">
					{showDetails ? t("jobs.back") : t("jobs.details")}
				</Button>

				<Button
					variant="outline"
					onClick={() =>
						window.open(props.job_url, "_blank", "noopener,noreferrer")
					}
					className="h-full w-full rounded-full text-xs">
					{t("jobs.link")}
				</Button>

				<button
					type="button"
					onClick={() => mark(props)}
					aria-label={t("jobs.bookmark", { defaultValue: "Bookmark job" })}
					aria-pressed={saved}
					className="cursor-pointer rounded-full p-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
					<Bookmark
						strokeWidth={1.5}
						className={cn(
							"size-5 text-primary-action",
							saved && "fill-primary-action/60",
						)}
					/>
				</button>
			</div>
		</div>
	);
}

interface DetailsViewProps {
	company_name: string;
	location?: string;
	source_site: string;
	company_reviews?: { rating: number; count: number };
	paycheck?: string;
}

function DetailsView({
	company_name,
	location,
	source_site,
	paycheck,
	company_reviews,
}: DetailsViewProps) {
	const { t } = useTranslation("common");

	return (
		<div className="flex min-h-0 flex-1 flex-col justify-start gap-2.5 overflow-auto text-sm text-primary-text *:not-first:ps-5">
			<h3 className="text-sm font-medium text-text-muted">
				{t("jobs.detailsHeading")}
			</h3>

			<div className="grid grid-cols-[1fr_2fr] gap-3">
				{!!company_name && (
					<>
						<span className="text-nowrap text-text-muted">
							{t("jobs.company")}
						</span>
						<span className="line-clamp-2 text-end font-semibold">
							{company_name}
						</span>
					</>
				)}
				{!!location && (
					<>
						<span className="text-nowrap text-text-muted">
							{t("jobs.location")}
						</span>
						<span className="line-clamp-2 text-end font-semibold">
							{location}
						</span>
					</>
				)}
				{!!source_site && (
					<>
						<span className="text-nowrap text-text-muted">
							{t("jobs.source")}
						</span>
						<span className="text-end font-semibold">{source_site}</span>
					</>
				)}
				{!!paycheck && (
					<>
						<span className="text-nowrap text-text-muted">
							{t("jobs.salaryRange")}
						</span>
						<span className="text-end font-semibold">{paycheck}</span>
					</>
				)}
				{!!company_reviews && (
					<>
						<span className="text-text-muted">{t("jobs.reviews")}</span>
						<span className="text-end font-semibold">
							{company_reviews.rating.toFixed(1)} ⭐{" "}
							{company_reviews.count ? (
								<span className="font-normal text-text-muted">
									{t("jobs.reviewParticipants", {
										count: company_reviews.count,
									})}
								</span>
							) : null}
						</span>
					</>
				)}
			</div>
		</div>
	);
}

interface OverViewProps {
	requirements: string[];
}

function OverView({ requirements }: OverViewProps) {
	const { t } = useTranslation("common");

	return (
		<div className="flex min-h-0 flex-1 flex-col justify-start gap-2.5">
			<div className="flex min-h-0 flex-1 flex-col text-sm">
				<p className="shrink-0 font-medium text-text-muted">
					{t("jobs.requirements")}
				</p>
				{requirements.length > 0 ? (
					<ul className="flex min-h-0 flex-1 list-disc flex-col gap-1 overflow-y-auto ps-8 text-primary-text">
						{requirements.map((requirement, index) => (
							<li key={`${index}-${requirement}`}>{requirement}</li>
						))}
					</ul>
				) : (
					<p className="ps-4 text-text-muted">{t("jobs.emptyValue")}</p>
				)}
			</div>
		</div>
	);
}
