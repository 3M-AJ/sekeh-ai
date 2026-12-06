import { useTranslation } from "react-i18next";

import OtpInput from "@/shared/components/ui/OtpInput";

interface SignupOtpStepProps {
	email: string;
	otp: string[];
	otpError?: string;
	isPending: boolean;
	resendSecondsLeft: number;
	onOtpChange: (otp: string[]) => void;
	onFinish: (code: string) => void;
	onResend: () => void;
}

export default function SignupOtpStep({
	email,
	otp,
	otpError,
	isPending,
	resendSecondsLeft,
	onOtpChange,
	onFinish,
	onResend,
}: SignupOtpStepProps) {
	const { t } = useTranslation("common");

	return (
		<>
			<p className="text-center text-sm font-semibold text-primary-text">
				{email}
			</p>

			<OtpInput
				label={t("auth.signup.otpLabel")}
				value={otp}
				onChange={onOtpChange}
				onFinish={onFinish}
				error={otpError}
				disabled={isPending}
				autoFocus
			/>

			<div className="flex items-center justify-between gap-3 text-sm">
				<button
					type="button"
					disabled={resendSecondsLeft > 0 || isPending}
					onClick={onResend}
					className="font-semibold text-accent disabled:cursor-not-allowed disabled:opacity-50">
					{t("auth.signup.resendCode")}
				</button>
				{resendSecondsLeft > 0 ? (
					<span className="text-text-muted">
						{t("auth.signup.resendCooldown", { seconds: resendSecondsLeft })}
					</span>
				) : null}
			</div>
		</>
	);
}
