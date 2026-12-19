import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { usersAPI } from "@/apps/admin/features/users/service/usersService";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useUsersPage() {
	const [search, setSearch] = useState("");
	const [roleFilter, setRoleFilter] = useState("");
	const [providerFilter, setProviderFilter] = useState("");
	const [page, setPage] = useState(1);
	const queryClient = useQueryClient();

	const { data, isPending } = useCustomQuery(
		() =>
			usersAPI.users({
				q: search || undefined,
				role: roleFilter || undefined,
				auth_provider: providerFilter || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminUsers", search, roleFilter, providerFilter, page],
			suppressErrorToast: true,
		},
	);

	const handleSearchChange = (value: string) => {
		setPage(1);
		setSearch(value);
	};

	const handleRoleFilterChange = (value: string) => {
		setPage(1);
		setRoleFilter(value);
	};

	const handleProviderFilterChange = (value: string) => {
		setPage(1);
		setProviderFilter(value);
	};

	const handleDeleted = () =>
		queryClient.invalidateQueries({ queryKey: ["adminUsers"] });

	return {
		search,
		roleFilter,
		providerFilter,
		page,
		setPage,
		handleSearchChange,
		handleRoleFilterChange,
		handleProviderFilterChange,
		handleDeleted,
		data,
		users: data?.data.users ?? [],
		isPending,
	};
}
