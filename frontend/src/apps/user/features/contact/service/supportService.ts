import { api, type ApiResponse } from "@/shared/api/client";
import type {
	CreateTicketPayload,
	SupportTicket,
	SupportTicketMessage,
	UserTicketsResponse,
} from "@/apps/user/features/contact/types";

export const supportAPI = {
	listTickets: (params?: { status?: string; page?: number; per_page?: number }) =>
		api.get<ApiResponse<UserTicketsResponse>>("/support/tickets", { params }),

	getTicket: (ticketId: number) =>
		api.get<ApiResponse<{ ticket: SupportTicket }>>(
			`/support/tickets/${ticketId}`,
		),

	createTicket: (payload: CreateTicketPayload) =>
		api.post<ApiResponse<{ ticket: SupportTicket }>>(
			"/support/tickets",
			payload,
		),

	replyTicket: ({ ticketId, body }: { ticketId: number; body: string }) =>
		api.post<
			ApiResponse<{ message: SupportTicketMessage; ticket: SupportTicket }>
		>(`/support/tickets/${ticketId}/messages`, { body }),

	closeTicket: (ticketId: number) =>
		api.patch<ApiResponse<{ ticket: SupportTicket }>>(
			`/support/tickets/${ticketId}/close`,
			{},
		),
};
