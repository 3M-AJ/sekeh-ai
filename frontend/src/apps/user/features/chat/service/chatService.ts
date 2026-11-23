import { api, type ApiResponse } from "@/shared/api/client";
import type {
	AllChatsReturn,
	ChatReturn,
	CreateChatPayload,
	MessagesReturn,
	UpdateDraftPayload,
} from "@/apps/user/features/chat/types";
import type { CatalogJobItem } from "@/shared/types";

export interface CatalogJobsListReturn {
	jobs: CatalogJobItem[];
	total: number;
	page: number;
	per_page: number;
	pages: number;
}

export interface CatalogJobDetailReturn {
	job: CatalogJobItem;
}

export function createIdempotencyKey(prefix = "req"): string {
	if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
		return `${prefix}-${crypto.randomUUID()}`;
	}
	return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

const chatAPI = {
	chatHistory: () => api.get<ApiResponse<AllChatsReturn>>("/chats"),

	newChat: (
		payload?: CreateChatPayload,
		idempotencyKey?: string,
	) => {
		const mode = payload?.mode ?? "general";
		const headers: Record<string, string> = {};
		if (mode !== "general") {
			headers["Idempotency-Key"] = idempotencyKey || createIdempotencyKey("chat");
		}
		return api.post<ApiResponse<ChatReturn>>(
			"/chats",
			payload ?? { mode: "general" },
			{ headers },
		);
	},

	updateDraft: ({
		chatId,
		payload,
	}: {
		chatId: number | string;
		payload: UpdateDraftPayload;
	}) => api.patch<ApiResponse<ChatReturn>>(`/chats/${chatId}/draft`, payload),

	deleteChat: (chatId: number) =>
		api.delete<ApiResponse<string>>(`/chats/${chatId}`),

	editTitle: ({ chat_id, payload }: { chat_id: number; payload: string }) =>
		api.patch<ApiResponse<ChatReturn>>(`/chats/${chat_id}/title`, {
			title: payload,
		}),

	allMessages: (chatId: string) =>
		api.get<ApiResponse<MessagesReturn>>(`/chats/${chatId}/messages`),

	listCatalogJobs: (params?: { q?: string; page?: number; per_page?: number }) =>
		api.get<ApiResponse<CatalogJobsListReturn>>("/jobs", { params }),

	getCatalogJobById: (jobId: number | string) =>
		api.get<ApiResponse<CatalogJobDetailReturn>>(`/jobs/${jobId}`),
};

export { chatAPI };
