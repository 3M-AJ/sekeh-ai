import { useState } from "react";

import { useSignupEmailStep } from "@/apps/user/features/auth/hooks/useSignupEmailStep";
import { useSignupOtpStep } from "@/apps/user/features/auth/hooks/useSignupOtpStep";
import { useSignupPasswordStep } from "@/apps/user/features/auth/hooks/useSignupPasswordStep";

export type SignupStep = "email" | "otp" | "password";

export function useSignupPage() {
	const [step, setStep] = useState<SignupStep>("email");
	const [email, setEmail] = useState("");
	const [signupToken, setSignupToken] = useState("");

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
		onCodeSent: () => {
			otpStep.reset();
			otpStep.beginCooldown();
			setStep("otp");
		},
	});

	const passwordStep = useSignupPasswordStep({ signupToken });

	const stepIndex = step === "email" ? 1 : step === "otp" ? 2 : 3;
	const isPending =
		emailStep.isPending || otpStep.isPending || passwordStep.isPending;

	return {
		step,
		stepIndex,
		isPending,
		emailStep,
		otpStep,
		passwordStep,
	};
}
