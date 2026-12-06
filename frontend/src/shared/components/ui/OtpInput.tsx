import {
	useEffect,
	useId,
	useRef,
	type ClipboardEvent,
	type KeyboardEvent,
} from "react";
import { cn } from "@/shared/lib/cn";
import { fieldClassName } from "@/shared/components/ui/Input";

const OTP_LENGTH = 6;
const DIGIT_RE = /^\d$/;

export interface OtpInputProps {
	value: string[];
	onChange: (next: string[]) => void;
	onFinish: (code: string) => void;
	label?: string;
	error?: string;
	disabled?: boolean;
	autoFocus?: boolean;
}

function normalizeValue(value: string[]): string[] {
	const next = Array.from({ length: OTP_LENGTH }, (_, i) => {
		const cell = value[i] ?? "";
		return DIGIT_RE.test(cell) ? cell : "";
	});
	return next;
}

export default function OtpInput({
	value,
	onChange,
	onFinish,
	label,
	error,
	disabled = false,
	autoFocus = false,
}: OtpInputProps) {
	const generatedId = useId();
	const descriptionId = `${generatedId}-description`;
	const inputsRef = useRef<Array<HTMLInputElement | null>>([]);
	const lastFinishedRef = useRef<string | null>(null);
	const cells = normalizeValue(value);

	useEffect(() => {
		if (autoFocus && !disabled) {
			inputsRef.current[0]?.focus();
		}
	}, [autoFocus, disabled]);

	const emitChange = (next: string[]) => {
		const normalized = normalizeValue(next);
		onChange(normalized);
		const code = normalized.join("");
		const complete = normalized.every((digit) => digit !== "");
		if (complete) {
			if (lastFinishedRef.current !== code) {
				lastFinishedRef.current = code;
				onFinish(code);
			}
		} else {
			lastFinishedRef.current = null;
		}
	};

	const focusIndex = (index: number) => {
		const clamped = Math.max(0, Math.min(OTP_LENGTH - 1, index));
		inputsRef.current[clamped]?.focus();
		inputsRef.current[clamped]?.select();
	};

	const handleDigitAt = (index: number, raw: string) => {
		const digit = raw.replace(/\D/g, "").slice(-1);
		const next = [...cells];
		next[index] = digit;
		emitChange(next);
		if (digit && index < OTP_LENGTH - 1) {
			focusIndex(index + 1);
		}
	};

	const handleKeyDown = (
		index: number,
		event: KeyboardEvent<HTMLInputElement>,
	) => {
		if (event.key === "Backspace") {
			event.preventDefault();
			const next = [...cells];
			if (next[index]) {
				next[index] = "";
				emitChange(next);
			} else if (index > 0) {
				next[index - 1] = "";
				emitChange(next);
				focusIndex(index - 1);
			}
			return;
		}
		if (event.key === "ArrowLeft") {
			event.preventDefault();
			focusIndex(index - 1);
			return;
		}
		if (event.key === "ArrowRight") {
			event.preventDefault();
			focusIndex(index + 1);
			return;
		}
	};

	const handlePaste = (event: ClipboardEvent<HTMLInputElement>) => {
		event.preventDefault();
		const pasted = event.clipboardData
			.getData("text")
			.replace(/\D/g, "")
			.slice(0, OTP_LENGTH);
		if (!pasted) return;
		const next = Array.from({ length: OTP_LENGTH }, (_, i) => pasted[i] ?? "");
		emitChange(next);
		focusIndex(Math.min(pasted.length, OTP_LENGTH) - 1);
	};

	return (
		<div className="flex w-full flex-col gap-2">
			{label ? (
				<label className="font-semibold text-primary-text" id={generatedId}>
					{label}
				</label>
			) : null}

			<div
				role="group"
				aria-labelledby={label ? generatedId : undefined}
				aria-describedby={error ? descriptionId : undefined}
				className="flex w-full justify-center flex-row gap-2 rtl:flex-row-reverse">
				{cells.map((digit, index) => (
					<input
						key={index}
						ref={(el) => {
							inputsRef.current[index] = el;
						}}
						id={`${generatedId}-${index}`}
						type="text"
						inputMode="numeric"
						pattern="[0-9]*"
						autoComplete={index === 0 ? "one-time-code" : "off"}
						maxLength={1}
						disabled={disabled}
						aria-invalid={Boolean(error)}
						aria-label={`${index + 1}`}
						value={digit}
						onChange={(event) => handleDigitAt(index, event.target.value)}
						onKeyDown={(event) => handleKeyDown(index, event)}
						onPaste={handlePaste}
						onFocus={(event) => event.target.select()}
						className={cn(
							fieldClassName,
							"h-12 w-11 px-0 text-center text-xl font-semibold tracking-widest sm:w-12",
							error ? "border-primary-red" : "border-border",
						)}
					/>
				))}
			</div>

			{error ? (
				<p id={descriptionId} className="text-sm text-primary-red">
					{error}
				</p>
			) : null}
		</div>
	);
}

export const emptyOtpValue = (): string[] =>
	Array.from({ length: OTP_LENGTH }, () => "");

export { OTP_LENGTH };
