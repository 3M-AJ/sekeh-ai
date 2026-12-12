import { useTranslation } from "react-i18next";

// Components
import PhoneOtpForm from "@/apps/user/features/auth/components/PhoneOtpForm";

// Hooks
import { useLoginPage } from "@/apps/user/features/auth/hooks/useLoginPage";

export default function LoginPage() {
	const { t } = useTranslation("common");
	const {
		step,
		phoneInput,
		normalizedPhone,
		otpCode,
		codeLength,
		resendCooldown,
		phoneError,
		otpError,
		isRequestingOtp,
		isVerifyingOtp,
		handlePhoneChange,
		handleOtpChange,
		handleRequestOtp,
		handleResendOtp,
		handleVerifyOtp,
		handleChangePhone,
	} = useLoginPage();

	return (
		<div className="flex h-full flex-col justify-center gap-8 px-10 py-5 max-sm:px-6">
			<div className="space-y-3 text-center">
				<h1 className="text-4xl font-bold text-primary-text">
					{t("auth.login.title")}
				</h1>
				<p className="text-sm leading-relaxed text-text-muted">
					{step === "phone"
						? t("auth.login.subtitle")
						: t("auth.login.otpSubtitle")}
				</p>
			</div>

			<PhoneOtpForm
				step={step}
				phoneInput={phoneInput}
				normalizedPhone={normalizedPhone}
				otpCode={otpCode}
				codeLength={codeLength}
				resendCooldown={resendCooldown}
				phoneError={phoneError}
				otpError={otpError}
				isRequestingOtp={isRequestingOtp}
				isVerifyingOtp={isVerifyingOtp}
				onPhoneChange={handlePhoneChange}
				onOtpChange={handleOtpChange}
				onRequestOtp={handleRequestOtp}
				onResendOtp={handleResendOtp}
				onVerifyOtp={handleVerifyOtp}
				onChangePhone={handleChangePhone}
			/>
		</div>
	);
}
