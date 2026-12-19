import type {
	SupportTicket,
	SupportTicketMessage,
	TicketCategory,
	TicketPriority,
	TicketStatus,
} from "@/apps/user/features/contact/types";

export type {
	SupportTicket,
	SupportTicketMessage,
	TicketCategory,
	TicketPriority,
	TicketStatus,
};

export interface AdminSupportTicket extends SupportTicket {
	admin_note: string | null;
}

export interface AdminTicketsResponse {
	tickets: AdminSupportTicket[];
	counts_by_status: Record<TicketStatus, number>;
	total: number;
	page: number;
	pages: number;
}

export interface AdminTicketsQuery {
	q?: string;
	status?: string;
	priority?: string;
	category?: string;
	page?: number;
	per_page?: number;
}
