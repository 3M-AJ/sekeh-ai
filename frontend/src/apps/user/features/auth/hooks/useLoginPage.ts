import { useCallback, useState } from "react";
import { useNavigate } from "react-router";
import { useTranslation } from "react-i18next";

// Services
import { authAPI } from "@/apps/user/features/auth/service/authService";

// Hooks
import useProfile from "@/apps/user/features/profile/store/profileStore";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";

// Utils
import { addTokens } from "@/shared/lib/authTokens";
import { toast } from "@/shared/lib/toast";

const GOOGLE_GSI_SRC = "https://accounts.google.com/gsi/client";

function ensureGoogleScriptLoaded(): Promise<void> {
	if (window.google?.accounts?.oauth2) {
		return Promise.resolve();
	}

	return new Promise((resolve, reject) => {
		const existing = document.querySelector<HTMLScriptElement>(
			`script[src="${GOOGLE_GSI_SRC}"]`,
		);

		const onReady = () => {
			if (window.google?.accounts?.oauth2) {
				resolve();
			} else {
				reject(new Error("Google Identity Services failed to initialize."));
			}
		};

		if (existing) {
			existing.addEventListener("load", onReady, { once: true });
			existing.addEventListener(
				"error",
				() => reject(new Error("Failed to load Google script.")),
				{ once: true },
			);
			// In case script already loaded before listener attached
			setTimeout(() => {
				if (window.google?.accounts?.oauth2) resolve();
			}, 300);
			return;
		}

		const script = document.createElement("script");
		script.src = GOOGLE_GSI_SRC;
		script.async = true;
		script.defer = true;
		script.onload = onReady;
		script.onerror = () => reject(new Error("Failed to load Google script."));
		document.head.appendChild(script);
	});
}

export function useLoginPage() {
	const { t } = useTranslation("common");
	const { setProfile } = useProfile();
	const navigate = useNavigate();
	const [isPopupOpen, setIsPopupOpen] = useState(false);

	const { mutate, isPending } = useCustomMutation(authAPI.googleAuth, {
		onSuccess: (response) => {
			const { access_token, refresh_token, user } = response.data;
			addTokens({ access: access_token, refresh: refresh_token });
			setProfile(user);
			navigate("/chats", { replace: true });
		},
	});

	const handleGoogleLogin = useCallback(async () => {
		const clientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID ?? "").trim();
		if (!clientId) {
			toast.error(t("auth.login.googleNotConfigured"));
			return;
		}

		if (isPending || isPopupOpen) return;

		setIsPopupOpen(true);
		try {
			await ensureGoogleScriptLoaded();
			const oauth2 = window.google?.accounts?.oauth2;
			if (!oauth2) {
				setIsPopupOpen(false);
				toast.error(t("auth.login.googleLoadFailed"));
				return;
			}

			const tokenClient = oauth2.initTokenClient({
				client_id: clientId,
				scope: "openid email profile",
				callback: (tokenResponse) => {
					setIsPopupOpen(false);
					if (tokenResponse.error || !tokenResponse.access_token) {
						if (tokenResponse.error !== "access_denied") {
							toast.error(t("auth.login.googleFailed"));
						}
						return;
					}
					mutate({ access_token: tokenResponse.access_token });
				},
				error_callback: (err) => {
					setIsPopupOpen(false);
					if (err?.type !== "popup_closed") {
						toast.error(t("auth.login.googleFailed"));
					}
				},
			});

			tokenClient.requestAccessToken({ prompt: "select_account" });
		} catch {
			setIsPopupOpen(false);
			toast.error(t("auth.login.googleLoadFailed"));
		}
	}, [isPending, isPopupOpen, mutate, t]);

	return {
		isPending: isPending || isPopupOpen,
		handleGoogleLogin,
	};
}
