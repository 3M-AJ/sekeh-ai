import type { SupportTicket } from "@/apps/user/features/contact/types";

export interface AdminDailyTrendItem {
	date: string;
	users: number;
	chats: number;
	messages: number;
	errors: number;
	tickets: number;
}

export interface AdminDashboardLogSummary {
	log_id: number;
	created_at: string;
	level: string;
	category: string;
	action: string;
	actor_username: string | null;
	http_method: string | null;
	path: string | null;
	status_code: number | null;
	duration_ms: number | null;
	message: string | null;
}

export interface AdminStats {
	total_users: number;
	total_jobs: number;
	total_chats: number;
	total_messages: number;
	users: {
		total: number;
		admins: number;
		new_24h: number;
		new_7d: number;
		by_provider: Record<string, number>;
	};
	jobs: {
		total: number;
		with_embedding: number;
		without_embedding: number;
		by_source: Array<{ source_site: string; count: number }>;
	};
	chats: {
		total: number;
		messages_total: number;
		by_mode: Record<string, number>;
		new_7d: number;
	};
	resumes: {
		total: number;
		builder_sessions_total: number;
	};
	bookmarks: {
		total: number;
	};
	tickets: {
		total: number;
		open: number;
		in_progress: number;
		answered: number;
		closed: number;
	};
	billing: {
		mode: string;
		enabled: boolean;
		job_search_cost_coins: number;
		total_wallet_balance: number;
		active_reservations: number;
		total_captured_coins: number;
	};
	operations: {
		total: number;
		succeeded: number;
		processing: number;
		failed: number;
	};
	logs: {
		total_24h: number;
		errors_24h: number;
		warnings_24h: number;
		avg_duration_ms_24h: number;
	};
	daily_trend: AdminDailyTrendItem[];
	recent_tickets: SupportTicket[];
	recent_logs: AdminDashboardLogSummary[];
}
