import type { LocaleResources } from "./types";

import enCommon from "./locales/en/common.json";
import enToasts from "./locales/en/toasts.json";
import enErrors from "./locales/en/errors.json";
import faCommon from "./locales/fa/common.json";
import faToasts from "./locales/fa/toasts.json";
import faErrors from "./locales/fa/errors.json";

export const sharedI18nResources: LocaleResources = {
	fa: {
		common: faCommon,
		toasts: faToasts,
		errors: faErrors,
	},
	en: {
		common: enCommon,
		toasts: enToasts,
		errors: enErrors,
	},
};
