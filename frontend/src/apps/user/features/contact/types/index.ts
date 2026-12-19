import type {
	TicketCategory,
	TicketPriority,
	TicketStatus,
} from "@/shared/lib/ticketBadges";

export type { TicketCategory, TicketPriority, TicketStatus };

export interface TicketUserSummary {
	user_id: number;
	username: string;
	full_name: string | null;
	phone_number: string | null;
	email: string | null;
}

export interface SupportTicketMessage {
	message_id: number;
	ticket_id: number;
	sender_user_id: number | null;
	sender_role: "user" | "admin";
	sender_name: string | null;
	body: string;
	created_at: string;
}

export interface SupportTicket {
	ticket_id: number;
	ticket_code: string;
	user_id: number;
	user: TicketUserSummary | null;
	subject: string;
	category: TicketCategory;
	priority: TicketPriority;
	status: TicketStatus;
	contact_email: string | null;
	contact_phone: string | null;
	assigned_admin_id: number | null;
	messages_count: number;
	last_reply_at: string | null;
	created_at: string;
	updated_at: string;
	messages?: SupportTicketMessage[];
}

export interface UserTicketsResponse {
	tickets: SupportTicket[];
	total: number;
	page: number;
	pages: number;
}

export interface CreateTicketPayload {
	subject: string;
	category: TicketCategory;
	priority: TicketPriority;
	contact_email?: string;
	contact_phone?: string;
	message: string;
}
