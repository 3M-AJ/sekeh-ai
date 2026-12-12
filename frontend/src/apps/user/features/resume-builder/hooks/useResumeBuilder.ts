import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { AxiosError } from "axios";
import { resolveApiError } from "@/shared/api/resolveApiError";
import i18n from "@/shared/i18n";
import {
	getStorageItem,
	removeStorageItem,
	setStorageItem,
} from "@/shared/lib/storage";
import { toast } from "@/shared/lib/toast";
import { resumeBuilderAPI } from "@/apps/user/features/resume-builder/service/resumeBuilderService";
import type {
	FinalizeSessionData,
	ResumeBuilderSessionData,
	SavedResumeSummary,
} from "@/apps/user/features/resume-builder/types";

const SESSION_STORAGE_KEY = "resume-builder-session-id";
const MAX_INPUT_CHARS = 20000;

function isCanceledError(err: unknown): boolean {
	if (err instanceof DOMException && err.name === "AbortError") return true;
	if (typeof err === "object" && err !== null) {
		const maybe = err as { code?: string; name?: string };
		return maybe.code === "ERR_CANCELED" || maybe.name === "CanceledError";
	}
	return false;
}

function extractApiErrorMessage(err: unknown, fallback: string): string {
	if (typeof err === "object" && err !== null) {
		const ax = err as AxiosError<unknown>;
		if (ax.response?.data) {
			const resolved = resolveApiError(ax.response.data);
			if (resolved.message) return resolved.message;
		}
	}
	if (err instanceof Error && err.message.trim()) {
		return err.message;
	}
	return fallback;
}

export function toPersianDigits(value: number | string): string {
	return String(value).replace(/\d/g, (digit) => "۰۱۲۳۴۵۶۷۸۹"[Number(digit)] ?? digit);
}

export function useResumeBuilder() {
	const queryClient = useQueryClient();

	const [session, setSession] = useState<ResumeBuilderSessionData | null>(null);
	const [savedResumes, setSavedResumes] = useState<SavedResumeSummary[]>([]);
	const [selectedImportId, setSelectedImportId] = useState<string>("");
	const [rawText, setRawText] = useState<string>("");
	const [answerText, setAnswerText] = useState<string>("");
	const [customTitle, setCustomTitle] = useState<string>("");
	const [finalizedResume, setFinalizedResume] = useState<
		FinalizeSessionData["resume"] | null
	>(null);
	const [error, setError] = useState<string | null>(null);

	const [isRestoring, setIsRestoring] = useState<boolean>(() =>
		Boolean(getStorageItem(SESSION_STORAGE_KEY)),
	);
	const [isLoadingResumes, setIsLoadingResumes] = useState<boolean>(false);
	const [isImporting, setIsImporting] = useState<boolean>(false);
	const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
	const [isFinalizing, setIsFinalizing] = useState<boolean>(false);
	const [isDownloadingJson, setIsDownloadingJson] = useState<boolean>(false);
	const [isDownloadingPdf, setIsDownloadingPdf] = useState<boolean>(false);
	const [isDeleting, setIsDeleting] = useState<boolean>(false);

	const controllersRef = useRef<Set<AbortController>>(new Set());
	const inFlightMutationRef = useRef<boolean>(false);

	const createController = useCallback(() => {
		const controller = new AbortController();
		controllersRef.current.add(controller);
		return controller;
	}, []);

	const releaseController = useCallback((controller: AbortController) => {
		controllersRef.current.delete(controller);
	}, []);

	useEffect(() => {
		const activeSet = controllersRef.current;
		return () => {
			activeSet.forEach((ctrl) => ctrl.abort());
			activeSet.clear();
		};
	}, []);

	// Load user's saved resumes for optional import
	useEffect(() => {
		const ctrl = createController();
		setIsLoadingResumes(true);
		resumeBuilderAPI
			.listSavedResumes(ctrl.signal)
			.then((res) => {
				setSavedResumes(res?.data ?? []);
			})
			.catch((err) => {
				if (!isCanceledError(err)) {
					setSavedResumes([]);
				}
			})
			.finally(() => {
				releaseController(ctrl);
				setIsLoadingResumes(false);
			});
	}, [createController, releaseController]);

	// Restore active session after refresh
	useEffect(() => {
		const storedId = getStorageItem(SESSION_STORAGE_KEY);
		if (!storedId) {
			setIsRestoring(false);
			return;
		}

		const ctrl = createController();
		setIsRestoring(true);
		setError(null);

		resumeBuilderAPI
			.getSession(storedId, ctrl.signal)
			.then((res) => {
				setSession(res.data);
			})
			.catch((err) => {
				if (isCanceledError(err)) return;
				const status = (err as AxiosError)?.response?.status;
				if (status === 404) {
					removeStorageItem(SESSION_STORAGE_KEY);
					setSession(null);
				} else {
					setError(
						extractApiErrorMessage(
							err,
							i18n.t("resumeBuilder.restoreError"),
						),
					);
				}
			})
			.finally(() => {
				releaseController(ctrl);
				setIsRestoring(false);
			});
	}, [createController, releaseController]);

	const handleImportSavedResume = useCallback(
		async (resumeIdValue: string) => {
			setSelectedImportId(resumeIdValue);
			if (!resumeIdValue) return;

			const ctrl = createController();
			setIsImporting(true);
			setError(null);
			try {
				const res = await resumeBuilderAPI.importSavedResumeContent(
					resumeIdValue,
					ctrl.signal,
				);
				const content = res?.data?.content ?? "";
				setRawText(content.slice(0, MAX_INPUT_CHARS));
				toast.success(i18n.t("toasts:resumeBuilder.success.imported"));
			} catch (err) {
				if (!isCanceledError(err)) {
					const msg = extractApiErrorMessage(
						err,
						i18n.t("resumeBuilder.importFailed"),
					);
					setError(msg);
					toast.error(msg);
				}
			} finally {
				releaseController(ctrl);
				setIsImporting(false);
			}
		},
		[createController, releaseController],
	);

	const startSession = useCallback(async () => {
		const trimmed = rawText.trim();
		const resumeIdNum = selectedImportId ? Number(selectedImportId) : undefined;
		if ((!trimmed && !resumeIdNum) || inFlightMutationRef.current) return;

		inFlightMutationRef.current = true;
		setIsSubmitting(true);
		setError(null);
		setFinalizedResume(null);
		const ctrl = createController();

		try {
			const res = await resumeBuilderAPI.createSession(
				{
					...(trimmed ? { raw_text: trimmed } : {}),
					...(resumeIdNum && !trimmed ? { resume_id: resumeIdNum } : {}),
				},
				ctrl.signal,
			);
			const nextSession = res.data;
			setSession(nextSession);
			setStorageItem(SESSION_STORAGE_KEY, nextSession.session_id);
			setAnswerText("");
		} catch (err) {
			if (!isCanceledError(err)) {
				setError(
					extractApiErrorMessage(
						err,
						i18n.t("resumeBuilder.createFailed"),
					),
				);
			}
		} finally {
			releaseController(ctrl);
			inFlightMutationRef.current = false;
			setIsSubmitting(false);
		}
	}, [createController, rawText, releaseController, selectedImportId]);

	const submitAnswer = useCallback(async () => {
		if (!session || inFlightMutationRef.current) return;
		const trimmed = answerText.trim();
		if (!trimmed) return;

		inFlightMutationRef.current = true;
		setIsSubmitting(true);
		setError(null);
		const ctrl = createController();

		try {
			const res = await resumeBuilderAPI.submitAnswer(
				session.session_id,
				{ answer: trimmed },
				ctrl.signal,
			);
			setSession(res.data);
			setAnswerText("");
		} catch (err) {
			if (!isCanceledError(err)) {
				const status = (err as AxiosError)?.response?.status;
				if (status === 404) {
					removeStorageItem(SESSION_STORAGE_KEY);
					setSession(null);
					toast.error(i18n.t("resumeBuilder.sessionExpired"));
				} else {
					setError(
						extractApiErrorMessage(
							err,
							i18n.t("resumeBuilder.answerFailed"),
						),
					);
				}
			}
		} finally {
			releaseController(ctrl);
			inFlightMutationRef.current = false;
			setIsSubmitting(false);
		}
	}, [answerText, createController, releaseController, session]);

	const finalizeCurrentSession = useCallback(async () => {
		if (!session || inFlightMutationRef.current) return;

		inFlightMutationRef.current = true;
		setIsFinalizing(true);
		setError(null);
		const ctrl = createController();

		try {
			const trimmedTitle = customTitle.trim();
			const res = await resumeBuilderAPI.finalizeSession(
				session.session_id,
				trimmedTitle ? { title: trimmedTitle } : {},
				ctrl.signal,
			);
			setSession(res.data.session);
			setFinalizedResume(res.data.resume);
			await queryClient.invalidateQueries({ queryKey: ["resumes"] });
			toast.success(i18n.t("toasts:resumeBuilder.success.finalized"));
		} catch (err) {
			if (!isCanceledError(err)) {
				const status = (err as AxiosError)?.response?.status;
				if (status === 404) {
					removeStorageItem(SESSION_STORAGE_KEY);
					setSession(null);
				} else {
					setError(
						extractApiErrorMessage(
							err,
							i18n.t("resumeBuilder.finalizeFailed"),
						),
					);
				}
			}
		} finally {
			releaseController(ctrl);
			inFlightMutationRef.current = false;
			setIsFinalizing(false);
		}
	}, [createController, customTitle, queryClient, releaseController, session]);

	const downloadJson = useCallback(async () => {
		if (!session || isDownloadingJson) return;
		setIsDownloadingJson(true);
		setError(null);
		const ctrl = createController();
		try {
			await resumeBuilderAPI.downloadSessionJson(
				session.session_id,
				ctrl.signal,
			);
		} catch (err) {
			if (!isCanceledError(err)) {
				const msg = i18n.t("resumeBuilder.exportJsonFailed");
				setError(msg);
				toast.error(msg);
			}
		} finally {
			releaseController(ctrl);
			setIsDownloadingJson(false);
		}
	}, [createController, isDownloadingJson, releaseController, session]);

	const downloadPdf = useCallback(async () => {
		if (!session || isDownloadingPdf) return;
		setIsDownloadingPdf(true);
		setError(null);
		const ctrl = createController();
		try {
			await resumeBuilderAPI.downloadSessionPdf(
				session.session_id,
				ctrl.signal,
			);
		} catch (err) {
			if (!isCanceledError(err)) {
				const msg = i18n.t("resumeBuilder.exportPdfFailed");
				setError(msg);
				toast.error(msg);
			}
		} finally {
			releaseController(ctrl);
			setIsDownloadingPdf(false);
		}
	}, [createController, isDownloadingPdf, releaseController, session]);

	const resetOrDeleteSession = useCallback(async () => {
		if (inFlightMutationRef.current) return;
		const currentId = session?.session_id;
		inFlightMutationRef.current = true;
		setIsDeleting(true);
		const ctrl = createController();

		try {
			if (currentId) {
				await resumeBuilderAPI.deleteSession(currentId, ctrl.signal);
			}
		} catch {
			// Even if already expired/deleted on server, clear local state cleanly
		} finally {
			releaseController(ctrl);
			removeStorageItem(SESSION_STORAGE_KEY);
			setSession(null);
			setFinalizedResume(null);
			setAnswerText("");
			setCustomTitle("");
			setError(null);
			inFlightMutationRef.current = false;
			setIsDeleting(false);
		}
	}, [createController, releaseController, session]);

	const isBusy =
		isRestoring ||
		isImporting ||
		isSubmitting ||
		isFinalizing ||
		isDeleting;

	return {
		session,
		savedResumes,
		selectedImportId,
		rawText,
		setRawText,
		answerText,
		setAnswerText,
		customTitle,
		setCustomTitle,
		finalizedResume,
		error,
		maxInputChars: MAX_INPUT_CHARS,
		isRestoring,
		isLoadingResumes,
		isImporting,
		isSubmitting,
		isFinalizing,
		isDownloadingJson,
		isDownloadingPdf,
		isDeleting,
		isBusy,
		handleImportSavedResume,
		startSession,
		submitAnswer,
		finalizeCurrentSession,
		downloadJson,
		downloadPdf,
		resetOrDeleteSession,
	};
}
