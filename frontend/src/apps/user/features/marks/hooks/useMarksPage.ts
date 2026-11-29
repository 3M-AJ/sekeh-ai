import { MarkAPI } from "@/apps/user/features/marks/service/marksService";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useMarksPage() {
	const { data, isPending } = useCustomQuery(MarkAPI.allMarked, {
		queryKey: ["allMarked"],
		suppressErrorToast: true,
	});

	return {
		all: data?.data.bookmarks ?? [],
		isPending,
	};
}
