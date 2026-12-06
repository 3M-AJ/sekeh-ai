export interface AuthVariables {
	email: string;
	password: string;
}

export interface UserInfo {
	user_id?: number;
	phone_number: string | null;
	email: string;
	role: "user" | "admin";
	created_at: string;
	updated_at: string | null;
}

export type UserForm = Pick<UserInfo, "phone_number">;

export interface RequestOtpPayload {
	email: string;
}

export interface RequestOtpReturn {
	email: string;
	dev_otp?: string;
	signup_token?: string;
	otp_skipped?: boolean;
}

export interface VerifyOtpPayload {
	email: string;
	code: string;
}

export interface VerifyOtpReturn {
	email: string;
	signup_token: string;
}

export interface CompleteSignupPayload {
	signup_token: string;
	password: string;
	confirm_password: string;
}

export interface SignupReturn {
	user: UserInfo;
	access_token: string;
	refresh_token: string;
	token_type: string;
}

export interface LoginReturn {
	user: UserInfo;
	access_token: string;
	refresh_token: string;
	token_type: string;
}
