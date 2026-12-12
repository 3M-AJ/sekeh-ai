import { KeyRound, LoaderCircle, Smartphone } from "lucide-react";
import { useTranslation } from "react-i18next";

// Components
import Button from "@/shared/components/ui/Button";
import Input from "@/shared/components/ui/Input";
import type { LoginStep } from "@/apps/user/features/auth/hooks/useLoginPage";

interface PhoneOtpFormProps {
	step: LoginStep;
	phoneInput: string;
	normalizedPhone: string;
	otpCode: string;
	codeLength: number;
	resendCooldown: number;
	phoneError: string;
	otpError: string;
	isRequestingOtp: boolean;
	isVerifyingOtp: boolean;
	onPhoneChange: (value: string) => void;
	onOtpChange: (value: string) => void;
	onRequestOtp: () => void;
	onResendOtp: () => void;
	onVerifyOtp: () => void;
	onChangePhone: () => void;
}

export default function PhoneOtpForm({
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
	onPhoneChange,
	onOtpChange,
	onRequestOtp,
	onResendOtp,
	onVerifyOtp,
	onChangePhone,
}: PhoneOtpFormProps) {
	const { t } = useTranslation("common");

	if (step === "phone") {
		return (
			<form
				onSubmit={(e) => {
					e.preventDefault();
					onRequestOtp();
				}}
				className="flex w-full flex-col gap-5">
				<Input
					type="tel"
					inputMode="tel"
					autoComplete="tel"
					dir="ltr"
					label={t("auth.login.phoneLabel")}
					placeholder={t("auth.login.phonePlaceholder")}
					hint={t("auth.login.phoneHint")}
					error={phoneError}
					value={phoneInput}
					onChange={(e) => onPhoneChange(e.target.value)}
					disabled={isRequestingOtp}
					className="h-12 text-start tracking-wide"
					required
				/>

				<Button
					type="submit"
					disabled={isRequestingOtp}
					className="h-12 w-full bg-accent text-base text-on-accent hover:bg-accent-hover">
					{isRequestingOtp ? (
						<>
							<LoaderCircle className="size-5 animate-spin" />
							<span>{t("auth.login.sendingCode")}</span>
						</>
					) : (
						<>
							<Smartphone className="size-5" />
							<span>{t("auth.login.sendCode")}</span>
						</>
					)}
				</Button>
			</form>
		);
	}

	return (
		<form
			onSubmit={(e) => {
				e.preventDefault();
				onVerifyOtp();
			}}
			className="flex w-full flex-col gap-5">
			<div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-3">
				<div className="flex flex-col gap-0.5 text-start">
					<span className="text-xs text-text-muted">
						{t("auth.login.codeSentTo")}
					</span>
					<span
						dir="ltr"
						className="text-sm font-semibold tracking-wide text-primary-text">
						{normalizedPhone}
					</span>
				</div>
				<Button
					type="button"
					variant="ghost"
					size="sm"
					onClick={onChangePhone}
					disabled={isVerifyingOtp || isRequestingOtp}
					className="text-accent hover:text-accent-hover">
					{t("auth.login.changePhone")}
				</Button>
			</div>

			<Input
				type="text"
				inputMode="numeric"
				autoComplete="one-time-code"
				dir="ltr"
				maxLength={codeLength}
				label={t("auth.login.otpLabel")}
				placeholder={t("auth.login.otpPlaceholder")}
				hint={t("auth.login.otpHint")}
				error={otpError}
				value={otpCode}
				onChange={(e) => onOtpChange(e.target.value)}
				disabled={isVerifyingOtp}
				className="h-12 text-center text-lg font-semibold tracking-[0.4em]"
				autoFocus
				required
			/>

			<Button
				type="submit"
				disabled={isVerifyingOtp}
				className="h-12 w-full bg-accent text-base text-on-accent hover:bg-accent-hover">
				{isVerifyingOtp ? (
					<>
						<LoaderCircle className="size-5 animate-spin" />
						<span>{t("auth.login.verifyingCode")}</span>
					</>
				) : (
					<>
						<KeyRound className="size-5" />
						<span>{t("auth.login.verifyAndLogin")}</span>
					</>
				)}
			</Button>

			<div className="flex items-center justify-center">
				{resendCooldown > 0 ? (
					<p className="text-xs text-text-muted">
						{t("auth.login.resendCountdown", { seconds: resendCooldown })}
					</p>
				) : (
					<Button
						type="button"
						variant="ghost"
						size="sm"
						onClick={onResendOtp}
						disabled={isRequestingOtp || isVerifyingOtp}>
						{isRequestingOtp ? (
							<>
								<LoaderCircle className="size-4 animate-spin" />
								<span>{t("auth.login.sendingCode")}</span>
							</>
						) : (
							<span>{t("auth.login.resendCode")}</span>
						)}
					</Button>
				)}
			</div>
		</form>
	);
}
