import { api, type ApiResponse } from "@/shared/api/client";
import type {
	AllChatsReturn,
	ChatObject,
	ChatResumeBuilderState,
	ChatReturn,
	CreateChatPayload,
	MessagesReturn,
	UpdateDraftPayload,
} from "@/apps/user/features/chat/types";
import type { ResumeSchema } from "@/apps/user/features/resume-builder/types";
import type { CatalogJobItem } from "@/shared/types";
import i18n from "@/shared/i18n";
import { getStorageItem } from "@/shared/lib/storage";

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

	updateResumeBuilderData: (
		chatId: number | string,
		structuredData: ResumeSchema,
	) =>
		api.patch<
			ApiResponse<{
				chat: ChatObject;
				resume_builder_state: ChatResumeBuilderState;
			}>
		>(`/chats/${chatId}/resume-builder/data`, {
			structured_data: structuredData,
		}),

	exportChatResumeJson: async (chatId: number | string) => {
		const res = await api.get<ApiResponse<Record<string, unknown>>>(
			`/chats/${chatId}/resume-builder/export/json`,
		);
		const payload = res.data;
		const blob = new Blob([JSON.stringify(payload, null, 2)], {
			type: "application/json;charset=utf-8",
		});
		const url = URL.createObjectURL(blob);
		const link = document.createElement("a");
		link.href = url;
		link.download = `resume-chat-${chatId}-latest.json`;
		document.body.appendChild(link);
		link.click();
		setTimeout(() => {
			URL.revokeObjectURL(url);
			link.remove();
		}, 1000);
	},

	downloadChatResumeFile: async (
		chatId: number | string,
		format: "pdf" | "docx",
	) => {
		const baseUrl = String(import.meta.env.VITE_API_URL ?? "").replace(
			/\/+$/,
			"",
		);
		const accessToken = getStorageItem("accessToken");
		const response = await fetch(
			`${baseUrl}/api/chats/${encodeURIComponent(String(chatId))}/resume-builder/export/${format}?fresh=${Date.now()}`,
			{
				method: "GET",
				cache: "no-store",
				headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
			},
		);
		if (!response.ok) {
			throw new Error(i18n.t("errors:resume.exportRenderFailed"));
		}
		const blob = await response.blob();
		const url = URL.createObjectURL(blob);
		const link = document.createElement("a");
		link.href = url;
		link.download = `resume-chat-${chatId}-latest.${format}`;
		document.body.appendChild(link);
		link.click();
		setTimeout(() => {
			URL.revokeObjectURL(url);
			link.remove();
		}, 1000);
	},
};

export { chatAPI };
