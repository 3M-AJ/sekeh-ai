import { Send } from "lucide-react";
import { useTranslation } from "react-i18next";

import Button from "@/shared/components/ui/Button";
import Input, { fieldClassName } from "@/shared/components/ui/Input";
import { cn } from "@/shared/lib/cn";
import type {
	TicketCategory,
	TicketPriority,
} from "@/apps/user/features/contact/types";

interface SupportTicketFormProps {
	subject: string;
	setSubject: (v: string) => void;
	category: TicketCategory;
	setCategory: (v: TicketCategory) => void;
	priority: TicketPriority;
	setPriority: (v: TicketPriority) => void;
	contactPhone: string;
	setContactPhone: (v: string) => void;
	contactEmail: string;
	setContactEmail: (v: string) => void;
	message: string;
	setMessage: (v: string) => void;
	errors: Record<string, string>;
	isSubmitting: boolean;
	onSubmit: (e: React.FormEvent) => void;
}

const CATEGORIES: TicketCategory[] = [
	"general",
	"technical",
	"billing",
	"account",
	"bug",
	"suggestion",
];

const PRIORITIES: TicketPriority[] = ["low", "normal", "high", "urgent"];

export default function SupportTicketForm({
	subject,
	setSubject,
	category,
	setCategory,
	priority,
	setPriority,
	contactPhone,
	setContactPhone,
	contactEmail,
	setContactEmail,
	message,
	setMessage,
	errors,
	isSubmitting,
	onSubmit,
}: SupportTicketFormProps) {
	const { t } = useTranslation("common");

	return (
		<form
			onSubmit={onSubmit}
			className="flex flex-col gap-4 rounded-lg border border-border bg-background p-5">
			<div>
				<h3 className="text-base font-semibold text-primary-text">
					{t("contact.support.newTicketTitle")}
				</h3>
				<p className="mt-1 text-sm text-text-muted">
					{t("contact.support.newTicketSubtitle")}
				</p>
			</div>

			<Input
				label={t("contact.support.subjectLabel")}
				placeholder={t("contact.support.subjectPlaceholder")}
				value={subject}
				onChange={(e) => setSubject(e.target.value)}
				error={errors.subject}
				required
			/>

			<div className="grid gap-4 sm:grid-cols-2">
				<div className="flex flex-col gap-2">
					<label className="font-semibold text-primary-text">
						{t("contact.support.categoryLabel")}
					</label>
					<select
						value={category}
						onChange={(e) => setCategory(e.target.value as TicketCategory)}
						className={cn(fieldClassName, "border-border")}>
						{CATEGORIES.map((c) => (
							<option key={c} value={c}>
								{t(`contact.support.categories.${c}`)}
							</option>
						))}
					</select>
				</div>

				<div className="flex flex-col gap-2">
					<label className="font-semibold text-primary-text">
						{t("contact.support.priorityLabel")}
					</label>
					<select
						value={priority}
						onChange={(e) => setPriority(e.target.value as TicketPriority)}
						className={cn(fieldClassName, "border-border")}>
						{PRIORITIES.map((p) => (
							<option key={p} value={p}>
								{t(`contact.support.priorities.${p}`)}
							</option>
						))}
					</select>
				</div>

				<Input
					label={t("contact.support.phoneLabel")}
					placeholder="09123456789"
					value={contactPhone}
					onChange={(e) => setContactPhone(e.target.value)}
				/>

				<Input
					label={t("contact.support.emailLabel")}
					placeholder="example@gmail.com"
					value={contactEmail}
					onChange={(e) => setContactEmail(e.target.value)}
				/>
			</div>

			<div className="flex flex-col gap-2">
				<label className="font-semibold text-primary-text">
					{t("contact.support.messageLabel")}
					<span className="ms-1 text-primary-red" aria-hidden="true">
						*
					</span>
				</label>
				<textarea
					rows={5}
					value={message}
					onChange={(e) => setMessage(e.target.value)}
					placeholder={t("contact.support.messagePlaceholder")}
					className={cn(
						fieldClassName,
						"h-auto resize-y py-2",
						errors.message ? "border-primary-red" : "border-border",
					)}
				/>
				{errors.message ? (
					<p className="text-sm text-primary-red">{errors.message}</p>
				) : null}
			</div>

			<div className="flex justify-end">
				<Button type="submit" disabled={isSubmitting}>
					<Send className="size-4" />
					<span>
						{isSubmitting
							? t("contact.support.submitting")
							: t("contact.support.submitButton")}
					</span>
				</Button>
			</div>
		</form>
	);
}
