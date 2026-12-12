import { useState } from "react";
import { useTranslation } from "react-i18next";

import { adminBillingAPI } from "@/apps/admin/features/billing/service/billingService";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { toast } from "@/shared/lib/toast";

export function useBillingPage() {
	const { t } = useTranslation("common");
	const [tab, setTab] = useState<"ledger" | "reservations">("ledger");
	const [search, setSearch] = useState("");
	const [eventType, setEventType] = useState("");
	const [resStatus, setResStatus] = useState("");
	const [page, setPage] = useState(1);

	const overviewQuery = useCustomQuery(adminBillingAPI.overview, {
		queryKey: ["adminBillingOverview"],
		suppressErrorToast: true,
	});

	const ledgerQuery = useCustomQuery(
		() =>
			adminBillingAPI.ledger({
				q: search || undefined,
				event_type: eventType || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminBillingLedger", search, eventType, page],
			enabled: tab === "ledger",
			suppressErrorToast: true,
		},
	);

	const reservationsQuery = useCustomQuery(
		() =>
			adminBillingAPI.reservations({
				status: resStatus || undefined,
				page,
				per_page: 20,
			}),
		{
			queryKey: ["adminBillingReservations", resStatus, page],
			enabled: tab === "reservations",
			suppressErrorToast: true,
		},
	);

	const reconcileMutation = useCustomMutation(adminBillingAPI.reconcile, {
		invalidateKeys: [
			["adminBillingOverview"],
			["adminBillingLedger"],
			["adminBillingReservations"],
			["adminStats"],
		],
		onSuccess: (res) => {
			toast.success(
				t("toasts:admin.success.reconciled", {
					count: res.data.reconciled_count,
				}),
			);
		},
	});

	return {
		tab,
		setTab: (next: "ledger" | "reservations") => {
			setTab(next);
			setPage(1);
		},
		search,
		setSearch: (v: string) => {
			setPage(1);
			setSearch(v);
		},
		eventType,
		setEventType: (v: string) => {
			setPage(1);
			setEventType(v);
		},
		resStatus,
		setResStatus: (v: string) => {
			setPage(1);
			setResStatus(v);
		},
		page,
		setPage,
		overview: overviewQuery.data?.data,
		overviewPending: overviewQuery.isPending,
		ledgerData: ledgerQuery.data?.data,
		entries: ledgerQuery.data?.data.entries ?? [],
		ledgerPending: ledgerQuery.isPending,
		reservationsData: reservationsQuery.data?.data,
		reservations: reservationsQuery.data?.data.reservations ?? [],
		reservationsPending: reservationsQuery.isPending,
		reconcile: () => reconcileMutation.mutate(),
		isReconciling: reconcileMutation.isPending,
	};
}
