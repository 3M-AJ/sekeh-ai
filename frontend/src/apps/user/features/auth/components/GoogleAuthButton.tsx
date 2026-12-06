import { LoaderCircle } from "lucide-react";
import { useTranslation } from "react-i18next";

interface GoogleAuthButtonProps {
	onClick: () => void;
	isLoading?: boolean;
	disabled?: boolean;
}

function GoogleLogo() {
	return (
		<svg
			aria-hidden="true"
			viewBox="0 0 24 24"
			className="size-6 shrink-0"
			xmlns="http://www.w3.org/2000/svg">
			<path
				d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
				fill="#4285F4"
			/>
			<path
				d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
				fill="#34A853"
			/>
			<path
				d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
				fill="#FBBC05"
			/>
			<path
				d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
				fill="#EA4335"
			/>
		</svg>
	);
}

export default function GoogleAuthButton({
	onClick,
	isLoading = false,
	disabled = false,
}: GoogleAuthButtonProps) {
	const { t } = useTranslation("common");

	return (
		<button
			type="button"
			onClick={onClick}
			disabled={disabled || isLoading}
			className="flex h-14 w-full cursor-pointer items-center justify-center gap-3.5 rounded-full border border-neutral-300 bg-[#f2f2f2] px-6 text-base font-semibold text-[#1f1f1f] shadow-sm transition-all duration-150 hover:bg-[#e5e5e5] active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-60 dark:border-neutral-600 dark:bg-[#b5b5b5] dark:text-[#111111] dark:hover:bg-[#c7c7c7]">
			{isLoading ? (
				<>
					<LoaderCircle className="size-5 animate-spin" />
					<span>{t("auth.login.submitting")}</span>
				</>
			) : (
				<>
					<GoogleLogo />
					<span>{t("auth.login.continueWithGoogle")}</span>
				</>
			)}
		</button>
	);
}
