import { useState } from "react";
import { useTranslation } from "react-i18next";

import useProfile from "@/apps/user/features/profile/store/profileStore";
import { supportAPI } from "@/apps/user/features/contact/service/supportService";
import type {
	TicketCategory,
	TicketPriority,
} from "@/apps/user/features/contact/types";
import { useCustomMutation } from "@/shared/hooks/useCustomMutation";
import { useCustomQuery } from "@/shared/hooks/useCustomQuery";
import { toast } from "@/shared/lib/toast";

export function useContactSupportPage() {
	const { t } = useTranslation("common");
	const { profile } = useProfile();

	const [statusFilter, setStatusFilter] = useState("");
	const [page, setPage] = useState(1);

	const [subject, setSubject] = useState("");
	const [category, setCategory] = useState<TicketCategory>("general");
	const [priority, setPriority] = useState<TicketPriority>("normal");
	const [contactPhone, setContactPhone] = useState<string | null>(null);
	const [contactEmail, setContactEmail] = useState<string | null>(null);
	const [message, setMessage] = useState("");
	const [errors, setErrors] = useState<Record<string, string>>({});

	const resolvedPhone = contactPhone ?? profile?.phone_number ?? "";
	const resolvedEmail = contactEmail ?? profile?.email ?? "";

	const { data, isPending, refetch } = useCustomQuery(
		() =>
			supportAPI.listTickets({
				status: statusFilter || undefined,
				page,
				per_page: 10,
			}),
		{
			queryKey: ["userSupportTickets", statusFilter, page],
			suppressErrorToast: true,
		},
	);

	const createMutation = useCustomMutation(supportAPI.createTicket, {
		invalidateKeys: ["userSupportTickets"],
		onSuccess: () => {
			toast.success(t("toasts:support.success.created"));
			setSubject("");
			setCategory("general");
			setPriority("normal");
			setMessage("");
			setErrors({});
		},
	});

	function handleSubmit(e: React.FormEvent) {
		e.preventDefault();
		const trimmedSubject = subject.trim();
		const trimmedMessage = message.trim();
		const nextErrors: Record<string, string> = {};

		if (!trimmedSubject) {
			nextErrors.subject = t("contact.support.errors.subjectRequired");
		} else if (trimmedSubject.length > 200) {
			nextErrors.subject = t("contact.support.errors.subjectMax");
		}

		if (!trimmedMessage) {
			nextErrors.message = t("contact.support.errors.messageRequired");
		} else if (trimmedMessage.length > 4000) {
			nextErrors.message = t("contact.support.errors.messageMax");
		}

		if (Object.keys(nextErrors).length > 0) {
			setErrors(nextErrors);
			return;
		}

		setErrors({});
		createMutation.mutate({
			subject: trimmedSubject,
			category,
			priority,
			contact_phone: resolvedPhone.trim() || undefined,
			contact_email: resolvedEmail.trim() || undefined,
			message: trimmedMessage,
		});
	}

	return {
		tickets: data?.data?.tickets ?? [],
		total: data?.data?.total ?? 0,
		page: data?.data?.page ?? 1,
		pages: data?.data?.pages ?? 0,
		isPending,
		refetch,
		statusFilter,
		setStatusFilter: (val: string) => {
			setPage(1);
			setStatusFilter(val);
		},
		setPage,
		form: {
			subject,
			setSubject,
			category,
			setCategory,
			priority,
			setPriority,
			contactPhone: resolvedPhone,
			setContactPhone,
			contactEmail: resolvedEmail,
			setContactEmail,
			message,
			setMessage,
			errors,
		},
		isSubmitting: createMutation.isPending,
		handleSubmit,
	};
}
