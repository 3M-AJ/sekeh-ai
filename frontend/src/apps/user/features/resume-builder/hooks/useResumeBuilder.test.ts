import { describe, expect, it } from "vitest";
import { toPersianDigits } from "./useResumeBuilder";

describe("Resume Builder utilities", () => {
	it("converts ASCII digits to Persian digits while preserving surrounding text", () => {
		expect(toPersianDigits(0)).toBe("۰");
		expect(toPersianDigits(85)).toBe("۸۵");
		expect(toPersianDigits("20,000")).toBe("۲۰,۰۰۰");
		expect(toPersianDigits("۱۴۰۲ - 2024")).toBe("۱۴۰۲ - ۲۰۲۴");
	});
});
