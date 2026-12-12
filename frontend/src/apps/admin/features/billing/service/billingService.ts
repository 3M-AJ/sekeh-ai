import { api, type ApiResponse } from "@/shared/api/client";
import type {
	BillingLedgerResponse,
	BillingOverview,
	BillingReservationsResponse,
} from "@/apps/admin/features/billing/types";

export const adminBillingAPI = {
	overview: () =>
		api.get<ApiResponse<BillingOverview>>("/admin/billing/overview"),

	ledger: (params: {
		q?: string;
		event_type?: string;
		page?: number;
		per_page?: number;
	}) =>
		api.get<ApiResponse<BillingLedgerResponse>>("/admin/billing/ledger", {
			params,
		}),

	reservations: (params: {
		status?: string;
		page?: number;
		per_page?: number;
	}) =>
		api.get<ApiResponse<BillingReservationsResponse>>(
			"/admin/billing/reservations",
			{ params },
		),

	reconcile: () =>
		api.post<ApiResponse<{ reconciled_count: number }>>(
			"/admin/billing/reconcile",
			{},
		),
};
