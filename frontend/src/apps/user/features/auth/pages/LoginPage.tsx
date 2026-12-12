import { useTranslation } from "react-i18next";

// Components
import GoogleAuthButton from "@/apps/user/features/auth/components/GoogleAuthButton";

// Hooks
import { useLoginPage } from "@/apps/user/features/auth/hooks/useLoginPage";

export default function LoginPage() {
	const { t } = useTranslation("common");
	const { isPending, handleGoogleLogin } = useLoginPage();

	return (
		<div className="flex h-full flex-col justify-center gap-10 px-10 py-5">
			<div className="space-y-3 text-center">
				<h1 className="text-4xl font-bold text-primary-text">
					{t("auth.login.title")}
				</h1>
				<p className="text-sm leading-relaxed text-text-muted">
					{t("auth.login.subtitle")}
				</p>
			</div>

			<div className="flex flex-col items-center gap-4">
				<GoogleAuthButton onClick={handleGoogleLogin} isLoading={isPending} />
				<p className="text-center text-xs text-text-muted">
					{t("auth.login.googleOnlyHint")}
				</p>
			</div>
		</div>
	);
}
