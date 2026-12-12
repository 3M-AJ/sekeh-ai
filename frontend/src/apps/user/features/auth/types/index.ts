export interface OtpRequestVariables {
	phone_number: string;
}

export interface OtpRequestReturn {
	phone_number: string;
	expires_in: number;
	resend_after: number;
	code_length: number;
}

export interface OtpVerifyVariables {
	phone_number: string;
	code: string;
}

export interface UserInfo {
	user_id?: number;
	phone_number: string | null;
	username: string;
	email: string | null;
	full_name?: string | null;
	avatar_url?: string | null;
	auth_provider?: string;
	role: "user" | "admin";
	created_at: string;
	updated_at: string | null;
}

export type UserForm = Pick<UserInfo, "phone_number" | "username">;

export interface LoginReturn {
	user: UserInfo;
	access_token: string;
	refresh_token: string;
	token_type: string;
	is_new_user?: boolean;
}
