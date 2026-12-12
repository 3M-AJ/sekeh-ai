export interface AdminUser {
	user_id: number;
	username: string;
	email: string | null;
	full_name: string | null;
	avatar_url?: string | null;
	phone_number: string | null;
	auth_provider?: string;
	role: string;
	wallet_balance?: number;
	chats_count?: number;
	resumes_count?: number;
	tickets_count?: number;
	created_at: string;
	updated_at: string;
}

export interface AdminUsersReturn {
	users: AdminUser[];
	total: number;
	page: number;
	pages: number;
}

export interface UsersQuery {
	q?: string;
	role?: string;
	auth_provider?: string;
	page?: number;
	per_page?: number;
}

export interface AdminUserDetailResponse {
	user: AdminUser;
	wallet_balance: number;
	counts: {
		chats: number;
		messages: number;
		resumes: number;
		bookmarks: number;
		tickets: number;
	};
	recent_ledger: Array<{
		ledger_id: number;
		event_type: string;
		amount_delta: number;
		balance_after: number;
		metadata: Record<string, unknown> | null;
		created_at: string;
	}>;
	recent_chats: Array<{
		chat_id: number;
		title: string;
		mode: string;
		workflow_status: string;
		updated_at: string;
	}>;
	recent_logs: Array<{
		log_id: number;
		level: string;
		category: string;
		action: string;
		message: string | null;
		status_code: number | null;
		created_at: string;
	}>;
}

export interface UpdateAdminUserPayload {
	full_name?: string;
	username?: string;
	email?: string;
	phone_number?: string;
}

export interface AdjustWalletPayload {
	amount_delta: number;
	reason: string;
}
