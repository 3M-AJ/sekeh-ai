import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { jobsAPI } from "@/apps/admin/features/jobs/service/jobsService";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useJobsPage() {
	const [search, setSearch] = useState("");
	const [sourceSite, setSourceSite] = useState("");
	const [embeddingFilter, setEmbeddingFilter] = useState("");
	const [page, setPage] = useState(1);
	const queryClient = useQueryClient();

	const { data, isPending } = useCustomQuery(
		() =>
			jobsAPI.jobs({
				q: search || undefined,
				source_site: sourceSite || undefined,
				has_embedding: embeddingFilter || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminJobs", search, sourceSite, embeddingFilter, page],
			suppressErrorToast: true,
		},
	);

	const handleSearchChange = (value: string) => {
		setPage(1);
		setSearch(value);
	};

	const handleSourceSiteChange = (value: string) => {
		setPage(1);
		setSourceSite(value);
	};

	const handleEmbeddingChange = (value: string) => {
		setPage(1);
		setEmbeddingFilter(value);
	};

	const handleDeleted = () =>
		queryClient.invalidateQueries({ queryKey: ["adminJobs"] });

	return {
		search,
		sourceSite,
		embeddingFilter,
		page,
		setPage,
		handleSearchChange,
		handleSourceSiteChange,
		handleEmbeddingChange,
		handleDeleted,
		data,
		jobs: data?.data.jobs ?? [],
		isPending,
	};
}
