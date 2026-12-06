import { useTranslation } from "react-i18next";

import Input from "@/shared/components/ui/Input";

interface SignupEmailStepProps {
	email: string;
	touched: boolean;
	error: string;
	onChange: (email: string) => void;
	onBlur: () => void;
}

export default function SignupEmailStep({
	email,
	touched,
	error,
	onChange,
	onBlur,
}: SignupEmailStepProps) {
	const { t } = useTranslation("common");

	return (
		<Input
			label={t("auth.signup.emailLabel")}
			type="email"
			value={email}
			onChange={(event) => onChange(event.target.value)}
			onBlur={onBlur}
			autoComplete="email"
			error={touched ? error || undefined : undefined}
			placeholder={t("auth.signup.emailPlaceholder")}
		/>
	);
}
