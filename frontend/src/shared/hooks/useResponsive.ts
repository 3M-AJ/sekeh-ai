import { useEffect, useState } from "react";

/** Matches Tailwind `md` and the app shell mobile navigation breakpoint. */
export const MOBILE_MAX_WIDTH = 767;
export const TABLET_MAX_WIDTH = 1023;
export const DESKTOP_MIN_WIDTH = 1024;

export interface ResponsiveState {
	width: number;
	height: number;
	isMobile: boolean;
	isTablet: boolean;
	isDesktop: boolean;
	isSmUp: boolean;
	isMdUp: boolean;
	isLgUp: boolean;
	isXlUp: boolean;
}

function readViewport(): Pick<ResponsiveState, "width" | "height"> {
	if (typeof window === "undefined") {
		return { width: DESKTOP_MIN_WIDTH, height: 0 };
	}
	return {
		width: window.innerWidth,
		height: window.innerHeight,
	};
}

function toResponsiveState(width: number, height: number): ResponsiveState {
	return {
		width,
		height,
		isMobile: width <= MOBILE_MAX_WIDTH,
		isTablet: width > MOBILE_MAX_WIDTH && width <= TABLET_MAX_WIDTH,
		isDesktop: width >= DESKTOP_MIN_WIDTH,
		isSmUp: width >= 640,
		isMdUp: width >= 768,
		isLgUp: width >= 1024,
		isXlUp: width >= 1280,
	};
}

export function useResponsive(): ResponsiveState {
	const [viewport, setViewport] = useState(readViewport);

	useEffect(() => {
		const update = () => setViewport(readViewport());
		update();
		window.addEventListener("resize", update);
		return () => window.removeEventListener("resize", update);
	}, []);

	return toResponsiveState(viewport.width, viewport.height);
}
