import {
	useId,
	useRef,
	useState,
	type KeyboardEvent,
	type ReactNode,
} from "react";
import { cn } from "@/shared/lib/cn";

export type TabsVariant = "pills" | "segmented" | "underline";

export interface TabItem {
	value: string;
	label: ReactNode;
	icon?: ReactNode;
	disabled?: boolean;
}

export interface TabsProps {
	items: TabItem[];
	value?: string;
	defaultValue?: string;
	onValueChange?: (value: string) => void;
	variant?: TabsVariant;
	"aria-label"?: string;
	className?: string;
}

const listVariantClasses: Record<TabsVariant, string> = {
	pills: "inline-flex flex-wrap items-center gap-1.5 rounded-full border border-border bg-background p-1",
	segmented:
		"inline-flex flex-wrap items-center gap-1 rounded-xl border border-border bg-surface/60 p-1",
	underline:
		"inline-flex flex-wrap items-center gap-1 border-b border-border bg-transparent p-0",
};

const tabBaseClasses: Record<TabsVariant, string> = {
	pills: "rounded-full px-3.5 py-1.5",
	segmented: "rounded-lg px-3 py-1.5",
	underline: "rounded-none border-b-2 border-transparent px-3 py-2",
};

const tabSelectedClasses: Record<TabsVariant, string> = {
	pills: "bg-accent text-on-accent",
	segmented: "bg-background text-accent",
	underline: "border-accent text-accent",
};

const tabIdleClasses: Record<TabsVariant, string> = {
	pills: "text-text-muted hover:bg-surface hover:text-primary-text",
	segmented: "text-text-muted hover:text-primary-text",
	underline: "text-text-muted hover:text-primary-text",
};

function firstEnabledValue(items: TabItem[], preferred?: string) {
	if (
		preferred &&
		items.some((item) => item.value === preferred && !item.disabled)
	) {
		return preferred;
	}
	return items.find((item) => !item.disabled)?.value ?? "";
}

function enabledIndexes(items: TabItem[]) {
	return items.flatMap((item, index) => (item.disabled ? [] : [index]));
}

function isRtl(element: HTMLElement) {
	return getComputedStyle(element).direction === "rtl";
}

export default function Tabs({
	items,
	value,
	defaultValue,
	onValueChange,
	variant = "pills",
	"aria-label": ariaLabel,
	className,
}: TabsProps) {
	const listId = useId();
	const listRef = useRef<HTMLDivElement>(null);
	const [uncontrolledValue, setUncontrolledValue] = useState(() =>
		firstEnabledValue(items, defaultValue),
	);
	const isControlled = value !== undefined;
	const currentValue = firstEnabledValue(
		items,
		isControlled ? value : uncontrolledValue,
	);

	const setValue = (next: string) => {
		if (!isControlled) {
			setUncontrolledValue(next);
		}
		onValueChange?.(next);
	};

	const focusTabAt = (index: number) => {
		const tabs = listRef.current?.querySelectorAll<HTMLButtonElement>(
			'[role="tab"]',
		);
		tabs?.[index]?.focus();
	};

	const moveSelection = (fromIndex: number, step: number) => {
		const enabled = enabledIndexes(items);
		if (enabled.length === 0) return;

		const currentPos = enabled.indexOf(fromIndex);
		const startPos = currentPos === -1 ? 0 : currentPos;
		const nextIndex =
			enabled[(startPos + step + enabled.length) % enabled.length];
		const nextValue = items[nextIndex]?.value;
		if (!nextValue) return;

		setValue(nextValue);
		focusTabAt(nextIndex);
	};

	const selectEdge = (edge: "start" | "end") => {
		const enabled = enabledIndexes(items);
		if (enabled.length === 0) return;
		const nextIndex = edge === "start" ? enabled[0] : enabled[enabled.length - 1];
		const nextValue = items[nextIndex]?.value;
		if (!nextValue) return;
		setValue(nextValue);
		focusTabAt(nextIndex);
	};

	const handleKeyDown = (
		event: KeyboardEvent<HTMLButtonElement>,
		index: number,
	) => {
		const rtl = isRtl(event.currentTarget);

		if (event.key === "ArrowRight") {
			event.preventDefault();
			moveSelection(index, rtl ? -1 : 1);
			return;
		}
		if (event.key === "ArrowLeft") {
			event.preventDefault();
			moveSelection(index, rtl ? 1 : -1);
			return;
		}
		if (event.key === "Home") {
			event.preventDefault();
			selectEdge("start");
			return;
		}
		if (event.key === "End") {
			event.preventDefault();
			selectEdge("end");
		}
	};

	return (
		<div
			ref={listRef}
			role="tablist"
			aria-label={ariaLabel}
			className={cn(listVariantClasses[variant], className)}>
			{items.map((item, index) => {
				const selected = item.value === currentValue;
				const tabId = `${listId}-${item.value}`;

				return (
					<button
						key={item.value}
						id={tabId}
						type="button"
						role="tab"
						aria-selected={selected}
						aria-disabled={item.disabled || undefined}
						disabled={item.disabled}
						tabIndex={selected ? 0 : -1}
						onClick={() => {
							if (!item.disabled) setValue(item.value);
						}}
						onKeyDown={(event) => handleKeyDown(event, index)}
						className={cn(
							"inline-flex cursor-pointer items-center gap-1.5 text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50",
							tabBaseClasses[variant],
							selected
								? tabSelectedClasses[variant]
								: tabIdleClasses[variant],
						)}>
						{item.icon}
						<span>{item.label}</span>
					</button>
				);
			})}
		</div>
	);
}
