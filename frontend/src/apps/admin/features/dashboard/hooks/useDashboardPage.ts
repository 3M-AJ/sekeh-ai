import { dashboardAPI } from "@/apps/admin/features/dashboard/service/dashboardService";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";

export function useDashboardPage() {
	const { data, isPending } = useCustomQuery(dashboardAPI.stats, {
		queryKey: ["adminStats"],
		suppressErrorToast: true,
	});
	return { stats: data?.data, isPending };
}
