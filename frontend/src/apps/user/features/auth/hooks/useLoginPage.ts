import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router";
import { useTranslation } from "react-i18next";

// Services
import { authAPI } from "@/apps/user/features/auth/service/authService";

// Hooks
import useProfile from "@/apps/user/features/profile/store/profileStore";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";

// Utils
import { resolveApiError } from "@/shared/api/resolveApiError";
import { addTokens } from "@/shared/lib/authTokens";
import {
	getIranianPhoneError,
	getOtpCodeError,
	normalizeIranianMobile,
	sanitizeOtpCode,
} from "@/shared/lib/formValidation";
import { toast } from "@/shared/lib/toast";

export type LoginStep = "phone" | "otp";

const DEFAULT_CODE_LENGTH = 6;

export function useLoginPage() {
	const { t } = useTranslation("common");
	const { setProfile } = useProfile();
	const navigate = useNavigate();

	const [step, setStep] = useState<LoginStep>("phone");
	const [phoneInput, setPhoneInput] = useState("");
	const [normalizedPhone, setNormalizedPhone] = useState("");
	const [otpCode, setOtpCode] = useState("");
	const [codeLength, setCodeLength] = useState(DEFAULT_CODE_LENGTH);
	const [resendCooldown, setResendCooldown] = useState(0);
	const [phoneError, setPhoneError] = useState("");
	const [otpError, setOtpError] = useState("");

	useEffect(() => {
		if (resendCooldown <= 0) return;
		const timerId = window.setInterval(() => {
			setResendCooldown((prev) => (prev <= 1 ? 0 : prev - 1));
		}, 1000);
		return () => window.clearInterval(timerId);
	}, [resendCooldown]);

	const requestOtpMutation = useCustomMutation(authAPI.requestOtp, {
		onSuccess: (response) => {
			const data = response.data;
			setNormalizedPhone(data.phone_number);
			setCodeLength(data.code_length || DEFAULT_CODE_LENGTH);
			setResendCooldown(data.resend_after ?? 60);
			setOtpCode("");
			setOtpError("");
			setStep("otp");
			toast.success(t("toasts:auth.success.otpSent"));
		},
		onError: (error) => {
			const resolved = resolveApiError(error?.response?.data ?? error);
			if (resolved.errorKey === "auth.otpCooldown") {
				const retryAfter = Number(
					(resolved.data as { retry_after?: number } | undefined)
						?.retry_after ?? 0,
				);
				if (retryAfter > 0) {
					setResendCooldown(retryAfter);
				}
			} else if (
				resolved.errorKey === "auth.phoneRequired" ||
				resolved.errorKey === "auth.invalidIranianPhone"
			) {
				setPhoneError(resolved.message);
			}
		},
	});

	const verifyOtpMutation = useCustomMutation(authAPI.verifyOtp, {
		onSuccess: (response) => {
			const { access_token, refresh_token, user } = response.data;
			addTokens({ access: access_token, refresh: refresh_token });
			setProfile(user);
			navigate("/chats", { replace: true });
		},
		onError: (error) => {
			const resolved = resolveApiError(error?.response?.data ?? error);
			if (
				resolved.errorKey === "auth.otpCodeRequired" ||
				resolved.errorKey === "auth.otpInvalid" ||
				resolved.errorKey === "auth.otpExpired" ||
				resolved.errorKey === "auth.otpExpiredOrInvalid" ||
				resolved.errorKey === "auth.otpTooManyAttempts"
			) {
				setOtpError(resolved.message);
			}
		},
	});

	const handlePhoneChange = useCallback((value: string) => {
		setPhoneInput(value);
		setPhoneError("");
	}, []);

	const handleOtpChange = useCallback(
		(value: string) => {
			setOtpCode(sanitizeOtpCode(value, codeLength));
			setOtpError("");
		},
		[codeLength],
	);

	const handleRequestOtp = useCallback(() => {
		if (requestOtpMutation.isPending) return;
		const error = getIranianPhoneError(phoneInput);
		if (error) {
			setPhoneError(error);
			return;
		}
		const canonical = normalizeIranianMobile(phoneInput);
		if (!canonical) {
			setPhoneError(t("validation.iranianPhoneInvalid"));
			return;
		}
		setPhoneError("");
		requestOtpMutation.mutate({ phone_number: canonical });
	}, [phoneInput, requestOtpMutation, t]);

	const handleResendOtp = useCallback(() => {
		if (requestOtpMutation.isPending || resendCooldown > 0) return;
		const target = normalizedPhone || normalizeIranianMobile(phoneInput);
		if (!target) {
			setStep("phone");
			return;
		}
		requestOtpMutation.mutate({ phone_number: target });
	}, [normalizedPhone, phoneInput, requestOtpMutation, resendCooldown]);

	const handleVerifyOtp = useCallback(() => {
		if (verifyOtpMutation.isPending) return;
		const error = getOtpCodeError(otpCode, codeLength);
		if (error) {
			setOtpError(error);
			return;
		}
		const target = normalizedPhone || normalizeIranianMobile(phoneInput);
		if (!target) {
			setStep("phone");
			return;
		}
		setOtpError("");
		verifyOtpMutation.mutate({
			phone_number: target,
			code: sanitizeOtpCode(otpCode, codeLength),
		});
	}, [
		codeLength,
		normalizedPhone,
		otpCode,
		phoneInput,
		verifyOtpMutation,
	]);

	const handleChangePhone = useCallback(() => {
		if (verifyOtpMutation.isPending || requestOtpMutation.isPending) return;
		setStep("phone");
		setOtpCode("");
		setOtpError("");
	}, [requestOtpMutation.isPending, verifyOtpMutation.isPending]);

	return {
		step,
		phoneInput,
		normalizedPhone,
		otpCode,
		codeLength,
		resendCooldown,
		phoneError,
		otpError,
		isRequestingOtp: requestOtpMutation.isPending,
		isVerifyingOtp: verifyOtpMutation.isPending,
		handlePhoneChange,
		handleOtpChange,
		handleRequestOtp,
		handleResendOtp,
		handleVerifyOtp,
		handleChangePhone,
	};
}
