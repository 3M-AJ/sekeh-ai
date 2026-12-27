import type { Job } from "@/shared/types";

export type ExploreSortMode = "newest" | "resume_match";
export type ExploreLayoutMode = "grid" | "feed";

export interface ExploreResumeSummary {
	id: number;
	title: string;
}

export interface ExploreJobsParams {
	sort: ExploreSortMode;
	resume_id?: number;
	q?: string;
	page?: number;
	per_page?: number;
}

export interface ExploreJobsResponse {
	jobs: Job[];
	total: number;
	page: number;
	per_page: number;
	pages: number;
	has_more: boolean;
	sort: ExploreSortMode;
	resume: ExploreResumeSummary | null;
	unscored_count: number;
	degraded: boolean;
}
