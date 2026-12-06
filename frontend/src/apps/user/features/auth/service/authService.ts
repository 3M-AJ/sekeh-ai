import { api, type ApiResponse } from "@/shared/api/client";
import type {
	AuthVariables,
	CompleteSignupPayload,
	LoginReturn,
	RequestOtpPayload,
	RequestOtpReturn,
	SignupReturn,
	VerifyOtpPayload,
	VerifyOtpReturn,
} from "@/apps/user/features/auth/types";

const authNameSpace = "/auth";

export const authAPI = {
	requestOtp: (payload: RequestOtpPayload) =>
		api.post<ApiResponse<RequestOtpReturn>>(
			`${authNameSpace}/request-otp`,
			payload,
		),

	verifyOtp: (payload: VerifyOtpPayload) =>
		api.post<ApiResponse<VerifyOtpReturn>>(
			`${authNameSpace}/verify-otp`,
			payload,
		),

	completeSignup: (payload: CompleteSignupPayload) =>
		api.post<ApiResponse<SignupReturn>>(
			`${authNameSpace}/complete-signup`,
			payload,
		),

	login: (payload: AuthVariables) =>
		api.post<ApiResponse<LoginReturn>>(`${authNameSpace}/login`, payload),

	logout: () => api.post<ApiResponse<string>>(`${authNameSpace}/logout`),
};

export type {
	AuthVariables,
	UserInfo,
	UserForm,
} from "@/apps/user/features/auth/types";
