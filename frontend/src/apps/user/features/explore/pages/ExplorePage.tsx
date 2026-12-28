import {
	AlertCircle,
	Compass,
	LoaderCircle,
	RefreshCw,
	Search,
	X,
} from "lucide-react";
import { useTranslation } from "react-i18next";

// Components
import ExploreToolbar from "@/apps/user/features/explore/components/ExploreToolbar";
import ExploreResumeSelector from "@/apps/user/features/explore/components/ExploreResumeSelector";
import JobCard from "@/shared/components/jobs/JobCard";
import PageTitle from "@/shared/components/layout/PageTitle";
import Section from "@/shared/components/layout/Section";
import Button from "@/shared/components/ui/Button";
import Input from "@/shared/components/ui/Input";
import EmptyState from "@/shared/components/feedback/EmptyState";
import {
	JobCardSkeleton,
	JobGridSkeleton,
} from "@/shared/components/feedback/Skeleton";

// Hooks
import { useExplorePage } from "@/apps/user/features/explore/hooks/useExplorePage";

// Utils
import { cn } from "@/shared/lib/cn";

const GRID_LAYOUT_CLASS =
	"grid w-full auto-rows-75 grid-cols-4 gap-5 max-xl:grid-cols-3 max-lg:grid-cols-2 max-sm:grid-cols-1";
const FEED_LAYOUT_CLASS = "mx-auto flex w-full max-w-2xl flex-col gap-5";

export default function ExplorePage() {
	const { t } = useTranslation("common");
	const {
		sort,
		selectedResumeId,
		activeResume,
		search,
		debouncedSearch,
		layoutMode,
		setLayoutMode,
		isMobile,
		resumes,
		isResumesLoading,
		needsResumeSelection,
		jobs,
		total,
		unscoredCount,
		degraded,
		isPending,
		isFetchingNextPage,
		hasNextPage,
		isError,
		sentinelRef,
		handleSortChange,
		handleSelectResume,
		handleSearchChange,
		handleClearSearch,
		handleLoadMore,
		handleRetry,
	} = useExplorePage();

	const listClassName =
		layoutMode === "grid" ? GRID_LAYOUT_CLASS : FEED_LAYOUT_CLASS;

	return (
		<Section
			title={
				<PageTitle
					icon={Compass}
					title={t("explore.title")}
					desc={t("explore.description")}
				/>
			}
			header={
				<div className="relative w-72 max-md:w-full">
					<Search
						aria-hidden="true"
						className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-text-muted"
					/>
					<Input
						value={search}
						onChange={(e) => handleSearchChange(e.target.value)}
						placeholder={t("explore.searchPlaceholder")}
						aria-label={t("explore.searchPlaceholder")}
						className={cn("ps-9", search && "pe-9")}
					/>
					{search ? (
						<button
							type="button"
							onClick={handleClearSearch}
							aria-label={t("explore.clearSearch")}
							className="absolute end-2 top-1/2 flex size-6 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full text-text-muted transition-colors hover:bg-surface hover:text-primary-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
							<X className="size-3.5" />
						</button>
					) : null}
				</div>
			}>
			<ExploreToolbar
				sort={sort}
				onSortChange={handleSortChange}
				layoutMode={layoutMode}
				onLayoutChange={setLayoutMode}
				hideLayoutSwitch={isMobile}
				total={total}
				showCount={!needsResumeSelection && !isPending && !isError}
				resumes={resumes}
				selectedResumeId={selectedResumeId}
				onSelectResume={handleSelectResume}
				unscoredCount={unscoredCount}
			/>

			{needsResumeSelection ? (
				<ExploreResumeSelector
					resumes={resumes}
					isLoading={isResumesLoading}
					onSelectResume={handleSelectResume}
				/>
			) : isPending ? (
				<div className="flex flex-col gap-4">
					{sort === "resume_match" ? (
						<div className="flex items-center gap-2 text-sm text-text-muted">
							<LoaderCircle className="size-4 animate-spin text-accent" />
							<span>
								{activeResume
									? t("explore.matchingWithResume", {
											title: activeResume.title,
										})
									: t("explore.matchingLoading")}
							</span>
						</div>
					) : null}
					<JobGridSkeleton
						count={layoutMode === "grid" ? 8 : 3}
						className={listClassName}
					/>
				</div>
			) : isError && jobs.length === 0 ? (
				<div className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
					<div className="flex size-14 items-center justify-center rounded-full bg-primary-red/10 text-primary-red">
						<AlertCircle className="size-7" aria-hidden="true" />
					</div>
					<p className="max-w-md text-text-muted">{t("explore.loadError")}</p>
					<Button type="button" variant="outline" onClick={handleRetry}>
						<RefreshCw className="size-4" />
						<span>{t("explore.retry")}</span>
					</Button>
				</div>
			) : jobs.length === 0 ? (
				<EmptyState
					message={
						degraded
							? t("explore.degradedEmpty")
							: debouncedSearch
								? t("explore.searchEmpty")
								: t("explore.empty")
					}
					icon={Compass}
				/>
			) : (
				<div className="flex flex-col gap-5 pb-4">
					<div className={listClassName}>
						{jobs.map((job) => (
							<JobCard
								{...job}
								key={`explore-${sort}-${selectedResumeId ?? "all"}-${job.job_id ?? job.job_url}`}
								bookmarked={job.bookmarked}
								className={
									layoutMode === "grid"
										? "h-full min-h-0 overflow-hidden"
										: undefined
								}
							/>
						))}

						{isFetchingNextPage
							? Array.from({ length: layoutMode === "grid" ? 4 : 2 }).map(
									(_, index) => <JobCardSkeleton key={`next-skel-${index}`} />,
								)
							: null}
					</div>

					<div
						ref={sentinelRef}
						aria-hidden="true"
						className="h-1 w-full shrink-0"
					/>

					{hasNextPage ? (
						<div className="flex justify-center pt-1">
							<Button
								type="button"
								variant="outline"
								onClick={handleLoadMore}
								disabled={isFetchingNextPage}>
								{isFetchingNextPage ? (
									<>
										<LoaderCircle className="size-4 animate-spin" />
										<span>{t("explore.loadingMore")}</span>
									</>
								) : (
									<span>{t("explore.loadMore")}</span>
								)}
							</Button>
						</div>
					) : (
						<p className="py-2 text-center text-xs text-text-muted">
							{t("explore.endOfList")}
						</p>
					)}
				</div>
			)}
		</Section>
	);
}
