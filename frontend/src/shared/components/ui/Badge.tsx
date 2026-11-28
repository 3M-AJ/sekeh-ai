import type { HTMLAttributes } from "react";
import { cn } from "@/shared/lib/cn";

export type BadgeVariant =
	| "default"
	| "accent"
	| "info"
	| "success"
	| "warning"
	| "danger"
	| "muted";

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
	variant?: BadgeVariant;
}

const variantClasses: Record<BadgeVariant, string> = {
	default:
		"border-border bg-surface text-primary-action",
	accent:
		"border-accent/30 bg-accent-soft text-accent",
	info:
		"border-informational/30 bg-informational-soft text-informational",
	success:
		"border-match/30 bg-match-soft text-match",
	warning:
		"border-warning/30 bg-warning-soft text-warning",
	danger:
		"border-primary-red/30 bg-primary-red/10 text-primary-red",
	muted:
		"border-border bg-surface text-text-muted",
};

export default function Badge({
	className,
	variant = "default",
	...props
}: BadgeProps) {
	return (
		<span
			className={cn(
				"inline-flex w-fit items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold",
				variantClasses[variant],
				className,
			)}
			{...props}
		/>
	);
}
