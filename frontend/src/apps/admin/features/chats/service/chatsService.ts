import { api, type ApiResponse } from "@/shared/api/client";
import type {
	AdminChatDetailResponse,
	AdminChatsResponse,
	AdminOperationsResponse,
} from "@/apps/admin/features/chats/types";

export const adminChatsAPI = {
	chats: (params: {
		q?: string;
		mode?: string;
		workflow_status?: string;
		page?: number;
		per_page?: number;
	}) => api.get<ApiResponse<AdminChatsResponse>>("/admin/chats", { params }),

	chatDetail: (chatId: number) =>
		api.get<ApiResponse<AdminChatDetailResponse>>(`/admin/chats/${chatId}`),

	deleteChat: (chatId: number) =>
		api.delete<ApiResponse<null>>(`/admin/chats/${chatId}`),

	operations: (params: {
		q?: string;
		status?: string;
		mode?: string;
		page?: number;
		per_page?: number;
	}) =>
		api.get<ApiResponse<AdminOperationsResponse>>("/admin/operations", {
			params,
		}),
};
