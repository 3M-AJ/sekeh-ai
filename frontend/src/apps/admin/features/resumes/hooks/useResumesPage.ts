import { useState } from "react";
import { adminResumesAPI } from "@/apps/admin/features/resumes/service/resumesService";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useResumesPage() {
	const [search, setSearch] = useState("");
	const [page, setPage] = useState(1);

	const { data, isPending } = useCustomQuery(
		() =>
			adminResumesAPI.list({
				q: search || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminResumes", search, page],
			suppressErrorToast: true,
		},
	);

	return {
		search,
		setSearch: (v: string) => {
			setPage(1);
			setSearch(v);
		},
		page,
		setPage,
		data: data?.data,
		resumes: data?.data.resumes ?? [],
		isPending,
	};
}
