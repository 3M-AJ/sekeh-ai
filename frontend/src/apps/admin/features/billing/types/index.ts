export interface BillingOverview {
	mode: string;
	enabled: boolean;
	job_search_cost_coins: number;
	wallets_count: number;
	total_balance: number;
	active_reservations: number;
	captured_total: number;
	released_total: number;
}

export interface BillingLedgerEntry {
	ledger_id: number;
	user_id: number;
	username: string;
	phone_number: string | null;
	reservation_id: number | null;
	event_type: string;
	amount_delta: number;
	balance_after: number;
	metadata: Record<string, unknown> | null;
	created_at: string;
}

export interface BillingLedgerResponse {
	entries: BillingLedgerEntry[];
	total: number;
	page: number;
	pages: number;
}

export interface BillingReservationEntry {
	reservation_id: number;
	user_id: number;
	username: string;
	phone_number: string | null;
	chat_id: number | null;
	operation_id: number | null;
	amount: number;
	status: string;
	expires_at: string;
	created_at: string;
	finalized_at: string | null;
}

export interface BillingReservationsResponse {
	reservations: BillingReservationEntry[];
	total: number;
	page: number;
	pages: number;
}
