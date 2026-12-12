import { describe, expect, it } from "vitest";
import { initI18n } from "@/shared/i18n";
import {
	getIranianPhoneError,
	getOtpCodeError,
	getPasswordError,
	getPasswordRuleState,
	getUsernameError,
	normalizeIranianMobile,
	sanitizeOtpCode,
	toEnglishDigits,
} from "@/shared/lib/formValidation";

initI18n();

describe("username validation", () => {
	it("accepts Persian and Latin usernames with supported separators", () => {
		expect(getUsernameError("mohsen.dev")).toBe("");
		expect(getUsernameError("محسن_۱۲۳")).toBe("");
	});

	it("rejects invalid usernames and accepts email only when allowed", () => {
		expect(getUsernameError("1mohsen")).not.toBe("");
		expect(getUsernameError("mo")).not.toBe("");
		expect(getUsernameError("mohsen@site.com")).not.toBe("");
		expect(
			getUsernameError("mohsen@site.com", { allowEmail: true }),
		).toBe("");
	});
});

describe("password validation", () => {
	it("requires valid length, a letter, a number, and no whitespace", () => {
		expect(getPasswordError("secure123")).toBe("");
		expect(getPasswordError("short1")).not.toBe("");
		expect(getPasswordError("onlyletters")).not.toBe("");
		expect(getPasswordError("12345678")).not.toBe("");
		expect(getPasswordError("secure 123")).not.toBe("");
	});

	it("returns rule state for live requirement indicators", () => {
		expect(getPasswordRuleState("secure123")).toEqual({
			hasValidLength: true,
			hasLetter: true,
			hasNumber: true,
			hasNoWhitespace: true,
		});
	});
});

describe("iranian mobile phone and otp validation", () => {
	it("normalizes Iranian mobile numbers across ASCII, Persian, and +98 formats", () => {
		expect(toEnglishDigits("۰۹۱۲۳۴۵۶۷۸۹")).toBe("09123456789");
		expect(normalizeIranianMobile("09123456789")).toBe("09123456789");
		expect(normalizeIranianMobile("+98 912 345 6789")).toBe("09123456789");
		expect(normalizeIranianMobile("00989123456789")).toBe("09123456789");
		expect(normalizeIranianMobile("989123456789")).toBe("09123456789");
		expect(normalizeIranianMobile("9123456789")).toBe("09123456789");
		expect(normalizeIranianMobile("۰۹۱۲-۳۴۵-۶۷۸۹")).toBe("09123456789");
		expect(normalizeIranianMobile("02188776655")).toBeNull();
	});

	it("validates Iranian mobile inputs and OTP codes", () => {
		expect(getIranianPhoneError("")).not.toBe("");
		expect(getIranianPhoneError("02188776655")).not.toBe("");
		expect(getIranianPhoneError("+989123456789")).toBe("");

		expect(sanitizeOtpCode("۱۲۳-45a67")).toBe("123456");
		expect(getOtpCodeError("")).not.toBe("");
		expect(getOtpCodeError("1234")).not.toBe("");
		expect(getOtpCodeError("۱۲۳۴۵۶")).toBe("");
	});
});
