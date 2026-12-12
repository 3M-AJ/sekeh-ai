import type { Job } from "@/shared/types";
import type {
	CoverageGraph,
	CurrentQuestion,
	GapAnalysis,
	QuestionHistoryItem,
	ResumeSchema,
} from "@/apps/user/features/resume-builder/types";

export interface ChatResumeBuilderState {
	status: WorkflowStatus;
	saved_resume_id?: number | null;
	structured_data: ResumeSchema;
	resume_data?: ResumeSchema | Record<string, unknown> | null;
	gaps?: GapAnalysis;
	deficiencies: string[];
	coverage_score: number;
	coverage_graph: CoverageGraph | null;
	current_question?: CurrentQuestion | null;
	next_question?: string | null;
	qa_history?: QuestionHistoryItem[];
	question_count: number;
	max_questions: number;
	is_complete: boolean;
	has_content: boolean;
	rendered_preview?: string;
	conversation_summary?: string;
}

export type ChatMode = "general" | "resume_builder" | "job_search" | "interview";

export type WorkflowStatus =
	| "active"
	| "draft"
	| "collecting"
	| "awaiting_confirmation"
	| "in_progress"
	| "ready"
	| "completed";

export type MessageRole = "user" | "assistant";

export type MessageStatus =
	| "sending"
	| "sent"
	| "waiting"
	| "streaming"
	| "failed"
	| "stopped";

export interface ResumeCardAction {
	type: "download_resume" | "search_jobs_with_resume" | string;
	label: string;
	url?: string;
	resume_id?: number;
}

export interface ResumeCardPayload {
	resume_id: number;
	title: string;
	download_url: string;
	actions: ResumeCardAction[];
}

export interface ResumePreviewPayload {
	resume_data: {
		title?: string;
		target_role?: string;
		summary?: string;
		experience?: string[];
		skills?: string[];
		education?: string[];
		projects?: string[];
		links?: string[];
	};
	rendered_text: string;
}

export interface InterviewReport {
	type?: string;
	summary: string;
	strengths: string[];
	improvements: string[];
	not_assessed: string[];
	practice_suggestion: string;
}

export interface InterviewState {
	status: WorkflowStatus;
	main_question_number: number;
	total_main_questions: number;
	current_question_id: string | null;
	current_question_text: string | null;
	current_competency: string | null;
	is_followup: boolean;
	follow_up_count: number;
	answered_count: number;
	skipped_count: number;
	report?: InterviewReport | null;
}

export interface DraftAttachment {
	type: "resume" | "job";
	id: number;
	title: string;
	company_name?: string | null;
	location?: string | null;
	source?: "catalog" | "manual";
	preview_endpoint: string;
}

export interface DraftBilling {
	enabled: boolean | null;
	cost_coins?: number;
	price_version?: string;
	price_token?: string;
	mode?: string;
	configured?: boolean;
	errorKey?: string;
	errorCode?: number;
	message?: string;
}

export interface ChatDraft {
	version: number;
	suggested_content: string;
	guidance: string;
	attachments: DraftAttachment[];
	missing_attachments?: Array<{ type: string; id: number; reason: string }>;
	billing?: DraftBilling;
	provenance?: { source_search_chat_id?: number };
}

export interface MessageObject {
	message_id: string;
	created_at: string;
	content: string;
	role: MessageRole;
	job_cards?: Job[];
	resume_card?: ResumeCardPayload;
	resume_preview?: ResumePreviewPayload;
	interview_state?: InterviewState;
	rank_basis?: "resume_match" | "search_relevance";
	status?: MessageStatus;
	error?: string;
}

export interface ChatObject {
	chat_id: number;
	created_at: string;
	title: string;
	updated_at: string;
	mode?: ChatMode;
	workflow_status?: WorkflowStatus;
	draft_version?: number;
}

export interface CreateChatPayload {
	mode?: ChatMode;
	title?: string;
	resume_id?: number;
	job_id?: number;
	source_search_chat_id?: number;
}

export interface UpdateDraftPayload {
	draft_version: number;
	resume_id?: number | null;
	job_id?: number | null;
}

export interface SendMessagePayload {
	action?: "message" | "confirm_resume" | "start" | "answer" | "skip" | "clarify" | "finish";
	draft_version?: number;
	content?: string;
	resume_text?: string;
	resume_data?: Record<string, unknown>;
	import_resume_id?: number;
	title?: string;
	manual_job?: { title: string; description: string };
	question_id?: string;
	price_token?: string;
}

export interface AllChatsReturn {
	chats: ChatObject[];
}

export interface ChatReturn {
	chat: ChatObject;
	draft?: ChatDraft | null;
}

export interface MessagesReturn {
	chat: ChatObject;
	messages: MessageObject[];
	draft?: ChatDraft | null;
	interview_state?: InterviewState | null;
	interview_job?: {
		title?: string;
		company_name?: string | null;
		source?: "catalog" | "manual";
		job_id?: number | null;
	} | null;
	resume_builder_state?: ChatResumeBuilderState | null;
	latest_operation?: {
		operation_id: number;
		status: string;
		/** Catalog errorKey (dotted), e.g. billing.insufficientCoins */
		error_code?: string | null;
		error_message?: string | null;
	} | null;
}
