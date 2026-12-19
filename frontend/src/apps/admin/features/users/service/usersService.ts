import { api, type ApiResponse } from "@/shared/api/client";
import type {
	AdjustWalletPayload,
	AdminUser,
	AdminUserDetailResponse,
	AdminUsersReturn,
	UpdateAdminUserPayload,
	UsersQuery,
} from "@/apps/admin/features/users/types";

export const usersAPI = {
	users: (params: UsersQuery) =>
		api.get<ApiResponse<AdminUsersReturn>>("/admin/users", { params }),

	userDetail: (user_id: number) =>
		api.get<ApiResponse<AdminUserDetailResponse>>(`/admin/users/${user_id}`),

	updateUser: ({
		user_id,
		payload,
	}: {
		user_id: number;
		payload: UpdateAdminUserPayload;
	}) =>
		api.patch<ApiResponse<{ user: AdminUser }>>(
			`/admin/users/${user_id}`,
			payload,
		),

	updateUserRole: ({
		user_id,
		role,
	}: {
		user_id: number;
		role: "user" | "admin";
	}) =>
		api.patch<ApiResponse<{ user: AdminUser }>>(
			`/admin/users/${user_id}/role`,
			{ role },
		),

	adjustWallet: ({
		user_id,
		payload,
	}: {
		user_id: number;
		payload: AdjustWalletPayload;
	}) =>
		api.post<
			ApiResponse<{
				user_id: number;
				balance: number;
				delta: number;
				ledger_id: number;
			}>
		>(`/admin/users/${user_id}/wallet`, payload),

	deleteUser: (user_id: number) =>
		api.delete<ApiResponse<null>>(`/admin/users/${user_id}`),
};
