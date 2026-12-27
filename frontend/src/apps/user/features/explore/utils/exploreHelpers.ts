import type { Job } from "@/shared/types";
import type {
	ExploreJobsParams,
	ExploreJobsResponse,
	ExploreSortMode,
} from "@/apps/user/features/explore/types";

export const EXPLORE_PER_PAGE = 12;

export function parseExploreSortParam(raw: string | null): ExploreSortMode {
	return raw === "resume_match" ? "resume_match" : "newest";
}

export function parsePositiveIntParam(raw: string | null): number | null {
	if (!raw) return null;
	const parsed = Number.parseInt(raw, 10);
	if (!Number.isFinite(parsed) || parsed <= 0 || String(parsed) !== raw.trim()) {
		return null;
	}
	return parsed;
}

export function buildExploreQueryParams({
	sort,
	resumeId,
	search,
	page,
	perPage = EXPLORE_PER_PAGE,
}: {
	sort: ExploreSortMode;
	resumeId: number | null;
	search: string;
	page: number;
	perPage?: number;
}): ExploreJobsParams {
	const params: ExploreJobsParams = {
		sort,
		page,
		per_page: perPage,
	};

	if (sort === "resume_match" && resumeId !== null) {
		params.resume_id = resumeId;
	}

	const trimmed = search.trim();
	if (trimmed) {
		params.q = trimmed;
	}

	return params;
}

export function flattenExplorePages(pages: ExploreJobsResponse[]): Job[] {
	const seen = new Set<string>();
	const items: Job[] = [];

	for (const page of pages) {
		for (const job of page.jobs ?? []) {
			const dedupeKey =
				job.job_id !== undefined ? `id:${job.job_id}` : `url:${job.job_url}`;
			if (seen.has(dedupeKey)) continue;
			seen.add(dedupeKey);
			items.push(job);
		}
	}

	return items;
}
