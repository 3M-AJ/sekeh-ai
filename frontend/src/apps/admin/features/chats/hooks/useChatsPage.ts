import { useState } from "react";
import { adminChatsAPI } from "@/apps/admin/features/chats/service/chatsService";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useChatsPage() {
	const [tab, setTab] = useState<"chats" | "operations">("chats");
	const [search, setSearch] = useState("");
	const [mode, setMode] = useState("");
	const [status, setStatus] = useState("");
	const [page, setPage] = useState(1);

	const chatsQuery = useCustomQuery(
		() =>
			adminChatsAPI.chats({
				q: search || undefined,
				mode: mode || undefined,
				workflow_status: status || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminChats", search, mode, status, page],
			enabled: tab === "chats",
			suppressErrorToast: true,
		},
	);

	const opsQuery = useCustomQuery(
		() =>
			adminChatsAPI.operations({
				q: search || undefined,
				mode: mode || undefined,
				status: status || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminOperations", search, mode, status, page],
			enabled: tab === "operations",
			suppressErrorToast: true,
		},
	);

	return {
		tab,
		setTab: (next: "chats" | "operations") => {
			setTab(next);
			setPage(1);
			setStatus("");
		},
		search,
		setSearch: (v: string) => {
			setPage(1);
			setSearch(v);
		},
		mode,
		setMode: (v: string) => {
			setPage(1);
			setMode(v);
		},
		status,
		setStatus: (v: string) => {
			setPage(1);
			setStatus(v);
		},
		page,
		setPage,
		chatsData: chatsQuery.data?.data,
		chats: chatsQuery.data?.data.chats ?? [],
		chatsPending: chatsQuery.isPending,
		opsData: opsQuery.data?.data,
		operations: opsQuery.data?.data.operations ?? [],
		opsPending: opsQuery.isPending,
	};
}
