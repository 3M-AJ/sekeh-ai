import { useId, type ButtonHTMLAttributes, type ReactNode } from "react";
import { cn } from "@/shared/lib/cn";

export type SwitchVariant = "accent" | "match";

export interface SwitchProps extends Omit<
	ButtonHTMLAttributes<HTMLButtonElement>,
	"onChange" | "children" | "role" | "type"
> {
	checked: boolean;
	onCheckedChange: (checked: boolean) => void;
	label?: ReactNode;
	variant?: SwitchVariant;
}

const trackOnClasses: Record<SwitchVariant, string> = {
	accent: "border-accent bg-accent",
	match: "border-match bg-match",
};

export default function Switch({
	checked,
	onCheckedChange,
	label,
	variant = "accent",
	id,
	disabled,
	className,
	onClick,
	onKeyDown,
	...props
}: SwitchProps) {
	const generatedId = useId();
	const switchId = id ?? generatedId;
	const labelId = `${switchId}-label`;

	const toggle = () => {
		if (!disabled) onCheckedChange(!checked);
	};

	return (
		<div className={cn("inline-flex items-center gap-2", className)}>
			<button
				{...props}
				id={switchId}
				type="button"
				role="switch"
				aria-checked={checked}
				aria-labelledby={label && !props["aria-label"] ? labelId : undefined}
				disabled={disabled}
				onClick={(event) => {
					onClick?.(event);
					if (!event.defaultPrevented) toggle();
				}}
				onKeyDown={(event) => {
					onKeyDown?.(event);
					if (event.defaultPrevented) return;
					if (event.key === " " || event.key === "Enter") {
						event.preventDefault();
						toggle();
					}
				}}
				className={cn(
					"relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50",
					checked ? trackOnClasses[variant] : "border-border bg-surface",
				)}>
				<span
					aria-hidden="true"
					className={cn(
						"pointer-events-none absolute top-1/2 -translate-y-1/2 size-4.5 rounded-full border border-border bg-on-accent transition-[inset-inline-start] duration-150",
						checked ? "start-5.5" : "start-[3px]",
					)}
				/>
			</button>

			{label ? (
				<label
					id={labelId}
					htmlFor={switchId}
					className={cn(
						"cursor-pointer text-sm font-semibold text-primary-text",
						disabled && "cursor-not-allowed opacity-50",
					)}>
					{label}
				</label>
			) : null}
		</div>
	);
}
