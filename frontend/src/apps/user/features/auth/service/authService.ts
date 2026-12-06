import { api, type ApiResponse } from "@/shared/api/client";
import type {
	GoogleAuthVariables,
	LoginReturn,
} from "@/apps/user/features/auth/types";

const authNameSpace = "/auth";

export const authAPI = {
	googleAuth: (payload: GoogleAuthVariables) =>
		api.post<ApiResponse<LoginReturn>>(`${authNameSpace}/google`, payload),

	logout: () => api.post<ApiResponse<string>>(`${authNameSpace}/logout`),
};

export type {
	GoogleAuthVariables,
	UserInfo,
	UserForm,
} from "@/apps/user/features/auth/types";
