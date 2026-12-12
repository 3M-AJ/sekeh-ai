import { api, type ApiResponse } from "@/shared/api/client";
import type {
	AdminSupportTicket,
	AdminTicketsQuery,
	AdminTicketsResponse,
	SupportTicketMessage,
} from "@/apps/admin/features/tickets/types";

export const adminTicketsAPI = {
	list: (params: AdminTicketsQuery) =>
		api.get<ApiResponse<AdminTicketsResponse>>("/admin/tickets", { params }),

	detail: (ticketId: number) =>
		api.get<ApiResponse<{ ticket: AdminSupportTicket }>>(
			`/admin/tickets/${ticketId}`,
		),

	reply: ({
		ticketId,
		body,
		status,
	}: {
		ticketId: number;
		body: string;
		status?: string;
	}) =>
		api.post<
			ApiResponse<{
				message: SupportTicketMessage;
				ticket: AdminSupportTicket;
			}>
		>(`/admin/tickets/${ticketId}/reply`, { body, status }),

	update: ({
		ticketId,
		payload,
	}: {
		ticketId: number;
		payload: {
			status?: string;
			priority?: string;
			category?: string;
			admin_note?: string;
		};
	}) =>
		api.patch<ApiResponse<{ ticket: AdminSupportTicket }>>(
			`/admin/tickets/${ticketId}`,
			payload,
		),

	remove: (ticketId: number) =>
		api.delete<ApiResponse<null>>(`/admin/tickets/${ticketId}`),
};
