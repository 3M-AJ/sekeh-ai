import { useState } from "react";

import { authAPI } from "@/apps/user/features/auth/service/authService";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { getEmailError, sanitizeText } from "@/shared/lib/formValidation";

export function useSignupEmailStep(options: {
	email: string;
	onEmailChange: (email: string) => void;
	onCodeSent: () => void;
}) {
	const { email, onEmailChange, onCodeSent } = options;
	const [touched, setTouched] = useState(false);

	const mutation = useCustomMutation(authAPI.requestOtp, {
		onSuccess: () => onCodeSent(),
	});

	const error = getEmailError(email);
	const isValid = !error;

	const submit = () => {
		setTouched(true);
		if (!isValid || mutation.isPending) return;
		mutation.mutate({ email: sanitizeText(email).toLowerCase() });
	};

	return {
		email,
		touched,
		error,
		isValid,
		isPending: mutation.isPending,
		onChange: onEmailChange,
		markTouched: () => setTouched(true),
		submit,
	};
}
