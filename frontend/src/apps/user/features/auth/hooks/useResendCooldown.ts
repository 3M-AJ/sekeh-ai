import { useEffect, useState } from "react";

const DEFAULT_COOLDOWN_SECONDS = 60;

export function useResendCooldown(
	cooldownSeconds: number = DEFAULT_COOLDOWN_SECONDS,
) {
	const [secondsLeft, setSecondsLeft] = useState(0);

	useEffect(() => {
		if (secondsLeft <= 0) return;
		const id = window.setTimeout(
			() => setSecondsLeft((current) => Math.max(0, current - 1)),
			1000,
		);
		return () => window.clearTimeout(id);
	}, [secondsLeft]);

	const start = () => setSecondsLeft(cooldownSeconds);
	const reset = () => setSecondsLeft(0);

	return {
		secondsLeft,
		isCoolingDown: secondsLeft > 0,
		start,
		reset,
	};
}
