import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import type { AxiosError } from "axios";

// Types
import type { ApiResponse } from "@/shared/api/client";
import type {
	ExploreJobsResponse,
	ExploreLayoutMode,
	ExploreSortMode,
} from "@/apps/user/features/explore/types";
import type { ResumeItem } from "@/apps/user/features/resume/types";

// Services
import { exploreAPI } from "@/apps/user/features/explore/service/exploreService";
import { resumeAPI } from "@/apps/user/features/resume/service/resumeService";

// Hooks
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { useResponsive } from "@/shared/hooks/useResponsive";

// Utils
import {
	extractApiErrorPayload,
	reportApiError,
} from "@/shared/api/resolveApiError";
import {
	buildExploreQueryParams,
	EXPLORE_PER_PAGE,
	flattenExplorePages,
	parseExploreSortParam,
	parsePositiveIntParam,
} from "@/apps/user/features/explore/utils/exploreHelpers";

const SEARCH_DEBOUNCE_MS = 350;

function toastDedupeKey(error: unknown): string {
	const axiosLike = error as { response?: { data?: unknown; status?: number } };
	const payload = extractApiErrorPayload(axiosLike?.response?.data ?? error);
	return [
		payload?.errorKey ?? "",
		String(payload?.errorCode ?? ""),
		String(payload?.status ?? axiosLike?.response?.status ?? ""),
		typeof payload?.error === "string" ? payload.error : "",
	].join("|");
}

export function useExplorePage() {
	const [searchParams, setSearchParams] = useSearchParams();
	const [sort, setSort] = useState<ExploreSortMode>(() =>
		parseExploreSortParam(searchParams.get("sort")),
	);
	const [selectedResumeId, setSelectedResumeId] = useState<number | null>(() =>
		parsePositiveIntParam(searchParams.get("resume_id")),
	);
	const [search, setSearch] = useState(() => searchParams.get("q") ?? "");
	const [debouncedSearch, setDebouncedSearch] = useState(
		() => searchParams.get("q")?.trim() ?? "",
	);
	const [layoutMode, setLayoutMode] = useState<ExploreLayoutMode>("grid");
	const { isMobile } = useResponsive();
	const effectiveLayoutMode: ExploreLayoutMode = isMobile ? "feed" : layoutMode;

	const lastToastedKeyRef = useRef<string | null>(null);
	const sentinelRef = useRef<HTMLDivElement | null>(null);

	// Debounce text search before querying the backend
	useEffect(() => {
		const timer = setTimeout(() => {
			setDebouncedSearch(search.trim());
		}, SEARCH_DEBOUNCE_MS);
		return () => clearTimeout(timer);
	}, [search]);

	// Fetch user's saved resumes for resume-match mode
	const resumesQuery = useCustomQuery(resumeAPI.getResumes, {
		queryKey: ["resumes"],
		suppressErrorToast: true,
	});

	const resumes = useMemo(
		() => ((resumesQuery.data?.data ?? []) as ResumeItem[]),
		[resumesQuery.data],
	);

	// Derive active resume ID so a deleted resume clears without calling setState in an effect
	const activeResumeId = useMemo(() => {
		if (selectedResumeId === null) return null;
		if (
			resumesQuery.isSuccess &&
			!resumes.some((r) => Number(r.id) === selectedResumeId)
		) {
			return null;
		}
		return selectedResumeId;
	}, [selectedResumeId, resumesQuery.isSuccess, resumes]);

	// Keep URL query params cleanly synced with active view controls
	useEffect(() => {
		const next = new URLSearchParams();
		if (sort !== "newest") {
			next.set("sort", sort);
		}
		if (sort === "resume_match" && activeResumeId !== null) {
			next.set("resume_id", String(activeResumeId));
		}
		if (debouncedSearch) {
			next.set("q", debouncedSearch);
		}
		setSearchParams(next, { replace: true });
	}, [sort, activeResumeId, debouncedSearch, setSearchParams]);

	const needsResumeSelection =
		sort === "resume_match" && activeResumeId === null;
	const isQueryEnabled = !needsResumeSelection;

	const exploreQuery = useInfiniteQuery<
		ApiResponse<ExploreJobsResponse>,
		AxiosError
	>({
		queryKey: [
			"exploreJobs",
			sort,
			sort === "resume_match" ? activeResumeId : null,
			debouncedSearch,
		],
		initialPageParam: 1,
		enabled: isQueryEnabled,
		retry: 1,
		refetchOnWindowFocus: false,
		staleTime: 1000 * 30,
		queryFn: ({ pageParam }) =>
			exploreAPI.getExploreJobs(
				buildExploreQueryParams({
					sort,
					resumeId: activeResumeId,
					search: debouncedSearch,
					page: Number(pageParam) || 1,
					perPage: EXPLORE_PER_PAGE,
				}),
			),
		getNextPageParam: (lastPage) =>
			lastPage.data.has_more ? lastPage.data.page + 1 : undefined,
	});

	// Central deduped API error toast matching useCustomQuery behavior
	useEffect(() => {
		if (!exploreQuery.isError || !exploreQuery.error) {
			lastToastedKeyRef.current = null;
			return;
		}
		const key = toastDedupeKey(exploreQuery.error);
		if (lastToastedKeyRef.current === key) return;
		lastToastedKeyRef.current = key;
		reportApiError(exploreQuery.error);
	}, [exploreQuery.isError, exploreQuery.error]);

	const pagesData = useMemo(
		() => (exploreQuery.data?.pages ?? []).map((p) => p.data),
		[exploreQuery.data],
	);

	const jobs = useMemo(() => flattenExplorePages(pagesData), [pagesData]);
	const latestPage = pagesData[pagesData.length - 1] ?? null;
	const total = latestPage?.total ?? 0;
	const unscoredCount = latestPage?.unscored_count ?? 0;
	const degraded = latestPage?.degraded ?? false;
	const activeResume = useMemo(
		() =>
			resumes.find((r) => Number(r.id) === activeResumeId) ?? null,
		[resumes, activeResumeId],
	);

	const {
		hasNextPage,
		isFetchingNextPage,
		isPending,
		isError,
		fetchNextPage,
		refetch,
	} = exploreQuery;

	// Instagram-style automatic infinite scroll via IntersectionObserver
	useEffect(() => {
		const target = sentinelRef.current;
		if (!target || !isQueryEnabled) return;
		if (typeof IntersectionObserver === "undefined") return;

		const observer = new IntersectionObserver(
			(entries) => {
				if (
					entries[0]?.isIntersecting &&
					hasNextPage &&
					!isFetchingNextPage &&
					!isPending &&
					!isError
				) {
					void fetchNextPage();
				}
			},
			{ rootMargin: "320px 0px" },
		);

		observer.observe(target);
		return () => observer.disconnect();
	}, [
		isQueryEnabled,
		hasNextPage,
		isFetchingNextPage,
		isPending,
		isError,
		fetchNextPage,
		jobs.length,
	]);

	const handleSortChange = useCallback((nextSort: ExploreSortMode) => {
		setSort(nextSort);
	}, []);

	const handleSelectResume = useCallback((resumeId: number | string) => {
		const numericId = Number(resumeId);
		if (!Number.isFinite(numericId) || numericId <= 0) return;
		setSort("resume_match");
		setSelectedResumeId(numericId);
	}, []);

	const handleSearchChange = useCallback((value: string) => {
		setSearch(value);
	}, []);

	const handleClearSearch = useCallback(() => {
		setSearch("");
		setDebouncedSearch("");
	}, []);

	const handleLoadMore = useCallback(() => {
		if (hasNextPage && !isFetchingNextPage) {
			void fetchNextPage();
		}
	}, [hasNextPage, isFetchingNextPage, fetchNextPage]);

	const handleRetry = useCallback(() => {
		void refetch();
	}, [refetch]);

	return {
		sort,
		selectedResumeId: activeResumeId,
		activeResume,
		search,
		debouncedSearch,
		layoutMode: effectiveLayoutMode,
		setLayoutMode,
		isMobile,
		resumes,
		isResumesLoading: resumesQuery.isPending,
		needsResumeSelection,
		jobs,
		total,
		unscoredCount,
		degraded,
		isPending: isQueryEnabled && isPending,
		isFetchingNextPage,
		hasNextPage: Boolean(hasNextPage),
		isError: isQueryEnabled && isError,
		sentinelRef,
		handleSortChange,
		handleSelectResume,
		handleSearchChange,
		handleClearSearch,
		handleLoadMore,
		handleRetry,
	};
}
