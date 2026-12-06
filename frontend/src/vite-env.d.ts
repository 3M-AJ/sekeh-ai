/// <reference types="vite/client" />

interface ImportMetaEnv {
	readonly VITE_API_URL: string;
	readonly VITE_BASE_FRONT_URL: string;
	readonly VITE_STORAGE_PREFIX: string;
	readonly VITE_GOOGLE_CLIENT_ID?: string;
}

interface ImportMeta {
	readonly env: ImportMetaEnv;
}

interface GoogleTokenResponse {
	access_token?: string;
	error?: string;
	error_description?: string;
}

interface GoogleTokenClient {
	requestAccessToken: (overrideConfig?: { prompt?: string }) => void;
}

interface GoogleAccountsOAuth2 {
	initTokenClient: (config: {
		client_id: string;
		scope: string;
		callback: (response: GoogleTokenResponse) => void;
		error_callback?: (error: { type?: string; message?: string }) => void;
	}) => GoogleTokenClient;
}

interface Window {
	__STORAGE_PREFIX__?: string;
	google?: {
		accounts?: {
			oauth2?: GoogleAccountsOAuth2;
		};
	};
}
