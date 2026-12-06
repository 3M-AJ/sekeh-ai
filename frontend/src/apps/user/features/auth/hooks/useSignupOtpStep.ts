import { useState } from "react";
import type { AxiosError } from "axios";

import { authAPI } from "@/apps/user/features/auth/service/authService";
import { useResendCooldown } from "@/apps/user/features/auth/hooks/useResendCooldown";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { emptyOtpValue } from "@/shared/components/ui/OtpInput";
import { resolveApiError } from "@/shared/api/resolveApiError";
import type { Exceptions } from "@/shared/api/client";
import { sanitizeText } from "@/shared/lib/formValidation";
import i18n from "@/shared/i18n";

export function useSignupOtpStep(options: {
	email: string;
	onVerified: (signupToken: string) => void;
}) {
	const { email, onVerified } = options;
	const [otp, setOtp] = useState<string[]>(emptyOtpValue());
	const [otpError, setOtpError] = useState("");
	const cooldown = useResendCooldown();

	const verifyMutation = useCustomMutation(authAPI.verifyOtp, {
		onSuccess: (response) => {
			setOtpError("");
			onVerified(response.data.signup_token);
		},
		onError: (error) => {
			const axiosError = error as AxiosError<Exceptions>;
			const resolved = resolveApiError(axiosError.response?.data ?? error);
			setOtpError(resolved.message || i18n.t("auth.signup.otpInvalid"));
			setOtp(emptyOtpValue());
		},
	});

	const resendMutation = useCustomMutation(authAPI.requestOtp, {
		onSuccess: () => {
			setOtp(emptyOtpValue());
			setOtpError("");
			cooldown.start();
		},
	});

	const normalizedEmail = () => sanitizeText(email).toLowerCase();

	const beginCooldown = () => cooldown.start();

	const reset = () => {
		setOtp(emptyOtpValue());
		setOtpError("");
		cooldown.reset();
	};

	const finish = (code: string) => {
		if (verifyMutation.isPending || resendMutation.isPending) return;
		setOtpError("");
		verifyMutation.mutate({ email: normalizedEmail(), code });
	};

	const resend = () => {
		if (cooldown.isCoolingDown || verifyMutation.isPending || resendMutation.isPending) {
			return;
		}
		setOtpError("");
		resendMutation.mutate({ email: normalizedEmail() });
	};

	return {
		email,
		otp,
		setOtp,
		otpError,
		isPending: verifyMutation.isPending || resendMutation.isPending,
		resendSecondsLeft: cooldown.secondsLeft,
		beginCooldown,
		reset,
		finish,
		resend,
	};
}
