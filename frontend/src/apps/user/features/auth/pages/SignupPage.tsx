import { LoaderCircle } from "lucide-react";
import { Link } from "react-router";
import { useTranslation } from "react-i18next";

import Button from "@/shared/components/ui/Button";
import SignupEmailStep from "@/apps/user/features/auth/components/SignupEmailStep";
import SignupOtpStep from "@/apps/user/features/auth/components/SignupOtpStep";
import SignupPasswordStep from "@/apps/user/features/auth/components/SignupPasswordStep";
import { useSignupPage } from "@/apps/user/features/auth/hooks/useSignupPage";

export default function SignupPage() {
	const { t } = useTranslation("common");
	const {
		step,
		stepIndex,
		totalSteps,
		skipOtp,
		isPending,
		emailStep,
		otpStep,
		passwordStep,
	} = useSignupPage();

	const titleKey =
		step === "email"
			? "auth.signup.emailTitle"
			: step === "otp"
				? "auth.signup.otpTitle"
				: "auth.signup.passwordTitle";
	const subtitleKey =
		step === "email"
			? skipOtp
				? "auth.signup.emailSubtitleSkipOtp"
				: "auth.signup.emailSubtitle"
			: step === "otp"
				? "auth.signup.otpSubtitle"
				: "auth.signup.passwordSubtitle";

	const primaryDisabled =
		isPending ||
		(step === "email" && !emailStep.isValid) ||
		(step === "password" && !passwordStep.isValid);

	const primaryLabel =
		step === "email"
			? isPending
				? skipOtp
					? t("auth.signup.continuing")
					: t("auth.signup.sendingCode")
				: skipOtp
					? t("auth.signup.continue")
					: t("auth.signup.sendCode")
			: isPending
				? t("auth.signup.submitting")
				: t("auth.signup.submit");

	return (
		<div className="flex h-full flex-col justify-center gap-7 py-5">
			<div className="space-y-3 px-10 text-center">
				<p className="text-xs font-semibold uppercase tracking-[0.16em] text-text-muted">
					{t("auth.signup.stepIndicator", {
						current: stepIndex,
						total: totalSteps,
					})}
				</p>
				<h1 className="text-4xl font-bold text-primary-text">{t(titleKey)}</h1>
				<p className="text-sm text-text-muted">{t(subtitleKey)}</p>
			</div>

			<section className="relative">
				<form
					id="signup-form"
					noValidate
					onSubmit={(event) => {
						event.preventDefault();
						if (step === "email") emailStep.submit();
						else if (step === "password") passwordStep.submit();
					}}
					className="flex max-h-[400px] flex-col gap-4 overflow-y-auto px-10 pb-6 text-primary-text max-md:max-h-[300px]">
					{step === "email" ? (
						<SignupEmailStep
							email={emailStep.email}
							touched={emailStep.touched}
							error={emailStep.error}
							onChange={emailStep.onChange}
							onBlur={emailStep.markTouched}
						/>
					) : null}

					{step === "otp" ? (
						<SignupOtpStep
							email={otpStep.email}
							otp={otpStep.otp}
							otpError={otpStep.otpError || undefined}
							isPending={otpStep.isPending}
							resendSecondsLeft={otpStep.resendSecondsLeft}
							onOtpChange={otpStep.setOtp}
							onFinish={otpStep.finish}
							onResend={otpStep.resend}
						/>
					) : null}

					{step === "password" ? (
						<SignupPasswordStep
							form={passwordStep.form}
							touched={passwordStep.touched}
							errors={passwordStep.errors}
							onChange={passwordStep.onChange}
							onBlur={passwordStep.markTouched}
						/>
					) : null}
				</form>
				<div className="pointer-events-none absolute bottom-0 start-0 h-10 w-full bg-linear-to-t from-background to-transparent md:hidden" />
			</section>

			{step !== "otp" ? (
				<Button
					disabled={primaryDisabled}
					type="submit"
					form="signup-form"
					className="mx-10 h-12 rounded-full text-xl">
					{isPending ? (
						<>
							<LoaderCircle className="size-5 animate-spin" />
							<span>{primaryLabel}</span>
						</>
					) : (
						primaryLabel
					)}
				</Button>
			) : isPending ? (
				<div className="mx-10 flex h-12 items-center justify-center gap-2 text-primary-text">
					<LoaderCircle className="size-5 animate-spin" />
					<span>{t("auth.signup.verifying")}</span>
				</div>
			) : null}

			<footer className="flex flex-col items-center">
				<p className="text-primary-action">
					{t("auth.signup.hasAccountPrompt")}
				</p>
				<Link to="../login" className="font-semibold text-accent">
					{t("auth.signup.loginLink")}
				</Link>
			</footer>
		</div>
	);
}
