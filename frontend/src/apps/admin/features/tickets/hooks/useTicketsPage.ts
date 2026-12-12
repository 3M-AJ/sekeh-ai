import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { adminTicketsAPI } from "@/apps/admin/features/tickets/service/ticketsService";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useTicketsPage() {
	const [search, setSearch] = useState("");
	const [status, setStatus] = useState("");
	const [priority, setPriority] = useState("");
	const [category, setCategory] = useState("");
	const [page, setPage] = useState(1);
	const queryClient = useQueryClient();

	const { data, isPending } = useCustomQuery(
		() =>
			adminTicketsAPI.list({
				q: search || undefined,
				status: status || undefined,
				priority: priority || undefined,
				category: category || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminTickets", search, status, priority, category, page],
			suppressErrorToast: true,
		},
	);

	const invalidate = () =>
		queryClient.invalidateQueries({ queryKey: ["adminTickets"] });

	return {
		search,
		status,
		priority,
		category,
		page,
		setPage,
		setSearch: (v: string) => {
			setPage(1);
			setSearch(v);
		},
		setStatus: (v: string) => {
			setPage(1);
			setStatus(v);
		},
		setPriority: (v: string) => {
			setPage(1);
			setPriority(v);
		},
		setCategory: (v: string) => {
			setPage(1);
			setCategory(v);
		},
		invalidate,
		data,
		tickets: data?.data.tickets ?? [],
		countsByStatus: data?.data.counts_by_status ?? {
			open: 0,
			in_progress: 0,
			answered: 0,
			closed: 0,
		},
		isPending,
	};
}
