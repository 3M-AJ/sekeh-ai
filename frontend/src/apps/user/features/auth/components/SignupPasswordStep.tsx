import { useTranslation } from "react-i18next";

import PasswordInput from "@/shared/components/ui/PasswordInput";
import PasswordRequirements from "@/shared/components/ui/PasswordRequirements";
import type { SignupPasswordForm } from "@/apps/user/features/auth/hooks/useSignupPasswordStep";

interface SignupPasswordStepProps {
	form: SignupPasswordForm;
	touched: Partial<Record<keyof SignupPasswordForm, boolean>>;
	errors: Record<keyof SignupPasswordForm, string>;
	onChange: <K extends keyof SignupPasswordForm>(
		key: K,
		value: SignupPasswordForm[K],
	) => void;
	onBlur: (key: keyof SignupPasswordForm) => void;
}

export default function SignupPasswordStep({
	form,
	touched,
	errors,
	onChange,
	onBlur,
}: SignupPasswordStepProps) {
	const { t } = useTranslation("common");

	return (
		<>
			<div className="space-y-2">
				<PasswordInput
					label={t("auth.signup.passwordLabel")}
					value={form.password}
					onChange={(event) => onChange("password", event.target.value)}
					onBlur={() => onBlur("password")}
					autoComplete="new-password"
					maxLength={64}
					error={touched.password ? errors.password : undefined}
				/>
				<PasswordRequirements value={form.password} />
			</div>

			<PasswordInput
				label={t("auth.signup.confirmPasswordLabel")}
				value={form.confirm}
				onChange={(event) => onChange("confirm", event.target.value)}
				onBlur={() => onBlur("confirm")}
				autoComplete="new-password"
				maxLength={64}
				error={touched.confirm ? errors.confirm : undefined}
			/>
		</>
	);
}
