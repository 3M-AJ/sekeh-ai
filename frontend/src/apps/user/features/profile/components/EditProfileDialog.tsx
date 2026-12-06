import { useEffect, useState } from "react";
import { PenBoxIcon } from "lucide-react";
import { useTranslation } from "react-i18next";

// Services
import { profileAPI } from "@/apps/user/features/profile/service/profileService";

// Components
import Dialog from "@/shared/components/ui/Dialog";
import Button from "@/shared/components/ui/Button";
import Input from "@/shared/components/ui/Input";
import DialogFooterActions from "@/shared/components/ui/DialogFooterActions";

// Hooks
import { useDialogContext } from "@/app/contexts/useDialogContext";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import useProfile from "@/apps/user/features/profile/store/profileStore";

// Utils
import { toast } from "@/shared/lib/toast";
import {
	getPhoneError,
	parsePhoneNumber,
	sanitizeText,
} from "@/shared/lib/formValidation";

interface ProfileErrors {
	phone_number?: string;
}

export default function EditProfileDialog({
	refetch,
}: {
	refetch: () => void;
}) {
	const { t } = useTranslation("common");
	const { profile } = useProfile();
	const { closeDialog } = useDialogContext();

	const [phoneInput, setPhoneInput] = useState(
		profile?.phone_number ? String(profile.phone_number) : "",
	);
	const [errors, setErrors] = useState<ProfileErrors>({});
	const { mutate, isPending } = useCustomMutation(profileAPI.updateProfile, {
		onSuccess: () => {
			toast.success(t("toasts:profile.success.updated"));
			refetch();
			closeDialog();
		},
	});

	useEffect(() => {
		if (profile) {
			setPhoneInput(
				profile.phone_number ? String(profile.phone_number) : "",
			);
		}
	}, [profile]);

	const handlePhoneChange = (value: string) => {
		setPhoneInput(value);
		setErrors((prev) => ({ ...prev, phone_number: undefined }));
	};

	const handleUpdate = () => {
		const nextErrors: ProfileErrors = {};
		const phoneValue = sanitizeText(phoneInput);
		const parsedPhone = phoneValue ? parsePhoneNumber(phoneValue) : null;

		if (phoneValue) {
			const phoneError = getPhoneError(phoneValue);
			if (phoneError) nextErrors.phone_number = phoneError;
		}

		setErrors(nextErrors);
		if (Object.keys(nextErrors).length > 0) return;

		mutate({ phone_number: parsedPhone });
	};

	return (
		<Dialog
			variant="fullscreen"
			trigger={
				<Button variant="default">
					<PenBoxIcon strokeWidth={1.5} className="size-5" />
					<span>{t("profile.editTrigger")}</span>
				</Button>
			}
			title={t("profile.editTitle")}
			footer={
				<DialogFooterActions
					onConfirm={handleUpdate}
					isPending={isPending}
					confirmLabel={t("actions.submit")}
					confirmVariant="default"
				/>
			}>
			<form
				onSubmit={(e) => {
					e.preventDefault();
					handleUpdate();
				}}
				className="flex w-full flex-col gap-5">
				<Input
					label={t("profile.phoneFieldLabel")}
					placeholder={t("profile.phonePlaceholder")}
					value={phoneInput}
					onChange={(e) => handlePhoneChange(e.target.value)}
					error={errors.phone_number}
				/>
			</form>
		</Dialog>
	);
}
