import { api, type ApiResponse } from "@/shared/api/client";
import type {
	LoginReturn,
	OtpRequestReturn,
	OtpRequestVariables,
	OtpVerifyVariables,
} from "@/apps/user/features/auth/types";

const authNameSpace = "/auth";

export const authAPI = {
	requestOtp: (payload: OtpRequestVariables) =>
		api.post<ApiResponse<OtpRequestReturn>>(
			`${authNameSpace}/otp/request`,
			payload,
		),

	verifyOtp: (payload: OtpVerifyVariables) =>
		api.post<ApiResponse<LoginReturn>>(
			`${authNameSpace}/otp/verify`,
			payload,
		),

	logout: () => api.post<ApiResponse<string>>(`${authNameSpace}/logout`),
};

export type {
	OtpRequestReturn,
	OtpRequestVariables,
	OtpVerifyVariables,
	UserInfo,
	UserForm,
} from "@/apps/user/features/auth/types";
