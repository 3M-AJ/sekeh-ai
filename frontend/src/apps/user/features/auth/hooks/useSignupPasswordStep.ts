import { useState } from "react";
import { useNavigate } from "react-router";

import { authAPI } from "@/apps/user/features/auth/service/authService";
import useProfile from "@/apps/user/features/profile/store/profileStore";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { addTokens } from "@/shared/lib/authTokens";
import { getPasswordError } from "@/shared/lib/formValidation";
import i18n from "@/shared/i18n";

export interface SignupPasswordForm {
	password: string;
	confirm: string;
}

type TouchedPassword = Partial<Record<keyof SignupPasswordForm, boolean>>;

export function useSignupPasswordStep(options: { signupToken: string }) {
	const { signupToken } = options;
	const [form, setForm] = useState<SignupPasswordForm>({
		password: "",
		confirm: "",
	});
	const [touched, setTouched] = useState<TouchedPassword>({});
	const { setProfile } = useProfile();
	const navigate = useNavigate();

	const mutation = useCustomMutation(authAPI.completeSignup, {
		onSuccess: (response) => {
			const { access_token, refresh_token, user } = response.data;
			addTokens({ access: access_token, refresh: refresh_token });
			setProfile(user);
			navigate("/chats");
		},
	});

	const errors = {
		password: getPasswordError(form.password),
		confirm: !form.confirm
			? i18n.t("auth.signup.confirmRequired")
			: form.password !== form.confirm
				? i18n.t("auth.signup.confirmMismatch")
				: "",
	};
	const isValid = Object.values(errors).every((error) => !error);

	const onChange = <K extends keyof SignupPasswordForm>(
		key: K,
		value: SignupPasswordForm[K],
	) => setForm((current) => ({ ...current, [key]: value }));

	const markTouched = (key: keyof SignupPasswordForm) =>
		setTouched((current) => ({ ...current, [key]: true }));

	const submit = () => {
		setTouched({ password: true, confirm: true });
		if (!isValid || mutation.isPending || !signupToken) return;
		mutation.mutate({
			signup_token: signupToken,
			password: form.password,
			confirm_password: form.confirm,
		});
	};

	return {
		form,
		touched,
		errors,
		isValid,
		isPending: mutation.isPending,
		onChange,
		markTouched,
		submit,
	};
}
