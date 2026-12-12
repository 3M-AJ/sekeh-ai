export interface AdminChat {
	chat_id: number;
	user_id: number;
	title: string;
	mode: string;
	workflow_status: string;
	draft_version: number;
	has_summary: boolean;
	messages_count: number;
	created_at: string;
	updated_at: string;
	user: {
		user_id: number;
		username: string;
		full_name: string | null;
		phone_number: string | null;
	};
}

export interface AdminChatsResponse {
	chats: AdminChat[];
	total: number;
	page: number;
	pages: number;
}

export interface AdminChatDetailResponse {
	chat: AdminChat & {
		messages: Array<{
			message_id: number;
			role: string;
			content: string;
			created_at: string;
		}>;
	};
	user: {
		user_id: number;
		username: string;
		phone_number: string | null;
		email: string | null;
	} | null;
	workflow_context: Record<string, unknown> | null;
	operations: AdminWorkflowOperation[];
}

export interface AdminWorkflowOperation {
	operation_id: number;
	chat_id: number;
	user_id: number;
	username: string;
	phone_number: string | null;
	mode: string;
	action: string;
	status: string;
	error_code: string | null;
	error_message: string | null;
	created_at: string;
	finished_at: string | null;
}

export interface AdminOperationsResponse {
	operations: AdminWorkflowOperation[];
	total: number;
	page: number;
	pages: number;
}
