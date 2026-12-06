import { useState } from "react";

import { useSignupEmailStep } from "@/apps/user/features/auth/hooks/useSignupEmailStep";
import { useSignupOtpStep } from "@/apps/user/features/auth/hooks/useSignupOtpStep";
import { useSignupPasswordStep } from "@/apps/user/features/auth/hooks/useSignupPasswordStep";
import { SKIP_SIGNUP_OTP } from "@/apps/user/features/auth/lib/signupFlags";

export type SignupStep = "email" | "otp" | "password";

export function useSignupPage() {
	const [step, setStep] = useState<SignupStep>("email");
	const [email, setEmail] = useState("");
	const [signupToken, setSignupToken] = useState("");
	const skipOtp = SKIP_SIGNUP_OTP;
	const totalSteps = skipOtp ? 2 : 3;

	const otpStep = useSignupOtpStep({
		email,
		onVerified: (token) => {
			setSignupToken(token);
			setStep("password");
		},
	});

	const emailStep = useSignupEmailStep({
		email,
		onEmailChange: setEmail,
		onCodeSent: (payload) => {
			if (payload.otp_skipped && payload.signup_token) {
				setSignupToken(payload.signup_token);
				setStep("password");
				return;
			}
			otpStep.reset();
			otpStep.beginCooldown();
			setStep("otp");
		},
	});

	const passwordStep = useSignupPasswordStep({ signupToken });

	const stepIndex =
		step === "email" ? 1 : step === "password" ? totalSteps : 2;
	const isPending =
		emailStep.isPending || otpStep.isPending || passwordStep.isPending;

	return {
		step,
		stepIndex,
		totalSteps,
		skipOtp,
		isPending,
		emailStep,
		otpStep,
		passwordStep,
	};
}
