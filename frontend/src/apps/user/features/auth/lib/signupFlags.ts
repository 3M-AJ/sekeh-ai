/** When true, signup skips the OTP step (email → password only). */
export const SKIP_SIGNUP_OTP =
	String(import.meta.env.VITE_SKIP_SIGNUP_OTP || "")
		.trim()
		.toLowerCase() === "true";
