"""
Central error catalog: errorKey → (errorCode, default_http_status, english_fallback).

Numeric ranges:
  1xxx auth / JWT / RBAC
  2xxx validation
  3xxx chat / drafts / messages
  4xxx resume
  5xxx job search
  6xxx mock interview
  7xxx billing / coins
  8xxx users / admin / bookmarks / landing
  9xxx generic / unknown
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorEntry:
    code: int
    http_status: int
    message: str


ERROR_CATALOG: dict[str, ErrorEntry] = {
    # ── Auth 1xxx ──────────────────────────────────────────────
    "auth.missingToken": ErrorEntry(1001, 401, "Missing authentication token"),
    "auth.invalidToken": ErrorEntry(1002, 401, "Invalid authentication token"),
    "auth.tokenExpired": ErrorEntry(1003, 401, "Token expired"),
    "auth.tokenRevoked": ErrorEntry(1004, 401, "Token revoked"),
    "auth.usernameExists": ErrorEntry(1005, 409, "Username already exists"),
    "auth.credentialsRequired": ErrorEntry(1006, 400, "Username and password are required"),
    "auth.wrongUserInfo": ErrorEntry(1007, 401, "Invalid username or password"),
    "auth.invalidTokenPayload": ErrorEntry(1008, 401, "Invalid token payload"),
    "auth.invalidUser": ErrorEntry(1009, 401, "Invalid user or token expired"),
    "auth.adminRequired": ErrorEntry(1010, 403, "Access denied: admin role required"),
    "auth.wrongCurrentPassword": ErrorEntry(1011, 401, "Current password is incorrect"),
    "auth.googleTokenRequired": ErrorEntry(1012, 400, "Google authentication token is required"),
    "auth.googleNotConfigured": ErrorEntry(1013, 503, "Google Sign-In is not configured on the server"),
    "auth.googleTokenInvalid": ErrorEntry(1014, 401, "Invalid or expired Google authentication token"),
    "auth.googleEmailUnverified": ErrorEntry(1015, 403, "Your Google account email must be verified"),
    "auth.googleAuthFailed": ErrorEntry(1016, 500, "Google authentication failed. Please try again"),
    "auth.phoneRequired": ErrorEntry(1017, 400, "Phone number is required"),
    "auth.invalidIranianPhone": ErrorEntry(1018, 400, "Please enter a valid Iranian mobile number (e.g. 09123456789)"),
    "auth.otpCodeRequired": ErrorEntry(1019, 400, "Verification code is required"),
    "auth.otpInvalid": ErrorEntry(1020, 401, "Invalid verification code"),
    "auth.otpExpired": ErrorEntry(1021, 401, "Verification code has expired. Please request a new code"),
    "auth.otpExpiredOrInvalid": ErrorEntry(1022, 401, "No active verification code found. Please request a new code"),
    "auth.otpTooManyAttempts": ErrorEntry(1023, 429, "Too many failed attempts. Please request a new code"),
    "auth.otpCooldown": ErrorEntry(1024, 429, "Please wait {seconds} seconds before requesting another code"),
    "auth.otpSendFailed": ErrorEntry(1025, 503, "Failed to send verification code. Please try again"),
    "auth.otpProviderNotConfigured": ErrorEntry(1026, 503, "SMS OTP provider is not configured on the server"),
    "auth.otpAuthFailed": ErrorEntry(1027, 500, "Phone authentication failed. Please try again"),

    # ── Validation 2xxx (generic + domain) ─────────────────────
    "validation.entryRequired": ErrorEntry(2001, 400, "{entry} is required"),
    "validation.entryEmpty": ErrorEntry(2002, 400, "{entry} cannot be empty"),
    "validation.entryTooLong": ErrorEntry(2003, 400, "{entry} exceeds {max} characters"),
    "validation.entryTooShort": ErrorEntry(2004, 400, "{entry} must be at least {min} characters"),
    "validation.entryLength": ErrorEntry(2005, 400, "{entry} length must be {min}-{max}"),
    "validation.invalidEntry": ErrorEntry(2006, 400, "You have entered an invalid {entry}"),
    "validation.passwordNeedsLetter": ErrorEntry(2007, 400, "Password must contain at least one letter"),
    "validation.passwordNeedsDigit": ErrorEntry(2008, 400, "Password must contain at least one digit"),
    "validation.invalidJson": ErrorEntry(2101, 400, "Malformed JSON request body"),
    "validation.invalidMode": ErrorEntry(2102, 400, "Invalid chat mode"),
    "validation.incompatibleFields": ErrorEntry(2103, 400, "Fields not allowed for this mode"),
    "validation.provenanceRequiresJob": ErrorEntry(2104, 400, "source_search_chat_id requires job_id"),
    "validation.idempotencyKeyRequired": ErrorEntry(2105, 400, "Idempotency-Key header is required"),
    "validation.idempotencyKeyTooLong": ErrorEntry(2106, 400, "Idempotency-Key is too long"),
    "validation.invalidResumeId": ErrorEntry(2107, 400, "resume_id must be a positive integer"),
    "validation.invalidJobId": ErrorEntry(2108, 400, "job_id must be a positive integer"),
    "validation.invalidProvenanceId": ErrorEntry(2109, 400, "source_search_chat_id must be a positive integer"),
    "validation.sourceChatNotFound": ErrorEntry(2110, 404, "Source search chat not found"),
    "validation.sourceChatWrongMode": ErrorEntry(2111, 400, "source_search_chat_id must reference a job_search chat"),
    "validation.jobNotInSourceChat": ErrorEntry(2112, 400, "job_id was not found in the source search chat results"),
    "validation.draftVersionRequired": ErrorEntry(2113, 400, "draft_version integer is required"),
    "validation.invalidContent": ErrorEntry(2116, 400, "Content must be a string"),
    "validation.invalidResumeTextType": ErrorEntry(2118, 400, "resume_text must be a string"),
    "validation.invalidPagination": ErrorEntry(2121, 400, "page and per_page must be integers"),
    "validation.jobUrlQueryRequired": ErrorEntry(2123, 400, "job_url query param is required"),
    "validation.passwordsRequired": ErrorEntry(2124, 400, "Current and new password are required"),
    "validation.requirementsType": ErrorEntry(2125, 400, "requirements must be list or object"),
    "validation.noValidFields": ErrorEntry(2127, 400, "No valid fields provided"),

    # ── Chat 3xxx ──────────────────────────────────────────────
    "chat.idempotencyConflict": ErrorEntry(3001, 409, "Idempotency-Key was already used with a different request payload"),
    "chat.createInProgress": ErrorEntry(3002, 409, "Chat creation with this Idempotency-Key is already in progress"),
    "chat.resumeNotFound": ErrorEntry(3003, 404, "Resume not found"),
    "chat.unusableResume": ErrorEntry(3004, 400, "Selected resume content is empty or unusable"),
    "chat.jobNotFound": ErrorEntry(3005, 404, "Job not found"),
    "chat.createFailed": ErrorEntry(3006, 500, "Failed to create chat"),
    "chat.notFound": ErrorEntry(3007, 404, "Chat not found"),
    "chat.modeNotDraftable": ErrorEntry(3008, 400, "Draft updates are only supported in job_search and interview modes"),
    "chat.alreadyStarted": ErrorEntry(3009, 409, "Cannot modify draft after the chat has started"),
    "chat.operationInProgress": ErrorEntry(3010, 409, "Another operation is currently in progress on this chat"),
    "chat.draftVersionConflict": ErrorEntry(3011, 409, "Draft has changed in another tab; please reload the draft"),
    "chat.previousOperationFailed": ErrorEntry(3012, 409, "The previous operation with this Idempotency-Key failed. Submit an explicit retry with a new Idempotency-Key."),
    "chat.botEmptyResponse": ErrorEntry(3101, 500, "Empty response from bot"),
    "chat.botProtocolInvalid": ErrorEntry(3102, 500, "Protocol error: invalid first yield"),
    "chat.botProtocolIntent": ErrorEntry(3103, 500, "Protocol error: first yield must be intent"),
    "chat.botEmptyContent": ErrorEntry(3104, 500, "Empty bot content"),
    "chat.botUnhandled": ErrorEntry(3105, 500, "Unexpected bot stream error"),

    # ── Resume 4xxx ────────────────────────────────────────────
    "resume.notFound": ErrorEntry(4001, 404, "Resume not found"),
    "resume.sessionNotFound": ErrorEntry(4002, 404, "Resume builder session not found or expired"),
    "resume.invalidAction": ErrorEntry(4101, 400, "Invalid action for resume_builder"),
    "resume.contentRequired": ErrorEntry(4102, 400, "Content is required"),
    "resume.invalidResumeData": ErrorEntry(4103, 400, "resume_data must be an object"),
    "resume.sessionConflict": ErrorEntry(4104, 409, "A concurrent answer was submitted for this session. Please refresh."),
    "resume.validationFailed": ErrorEntry(4105, 400, "Invalid resume builder input"),
    "resume.infoIncomplete": ErrorEntry(4201, 400, "Resume information is incomplete"),
    "resume.invalidLlmOutput": ErrorEntry(4202, 500, "Invalid resume builder output"),
    "resume.builderError": ErrorEntry(4203, 500, "Resume builder processing error"),
    "resume.llmTimeout": ErrorEntry(4204, 504, "AI service timed out while processing your resume. Please try again."),
    "resume.exportRenderFailed": ErrorEntry(4205, 500, "Failed to render resume export file"),

    # ── Job search 5xxx ────────────────────────────────────────
    "jobsearch.alreadyCompleted": ErrorEntry(5001, 409, "This job search chat has already completed. Create a new chat to run another search."),
    "jobsearch.invalidAction": ErrorEntry(5002, 400, "job_search only accepts action='start'"),
    "jobsearch.draftVersionRequired": ErrorEntry(5003, 400, "draft_version is required"),
    "jobsearch.draftVersionConflict": ErrorEntry(5004, 409, "Draft version is stale; reload the draft before sending."),
    "jobsearch.resumeInputConflict": ErrorEntry(5005, 400, "Cannot use both a selected saved resume and pasted resume_text simultaneously."),
    "jobsearch.attachmentNotFound": ErrorEntry(5006, 404, "The selected resume was deleted or is no longer available."),
    "jobsearch.unusableResume": ErrorEntry(5007, 400, "Selected resume content is empty or unusable"),
    "jobsearch.inputRequired": ErrorEntry(5008, 400, "Please provide usable resume text or searchable job criteria."),
    "jobsearch.jobNotFound": ErrorEntry(5101, 404, "Job not found"),
    "jobsearch.catalogQueryFailed": ErrorEntry(5201, 503, "Failed to query job catalog"),
    "jobsearch.embeddingUnavailable": ErrorEntry(5202, 503, "Embedding service unavailable"),
    "jobsearch.embeddingInvalid": ErrorEntry(5203, 503, "Embedding vector invalid or dimension mismatch"),
    "jobsearch.emptySummary": ErrorEntry(5204, 500, "Empty search summary"),
    "jobsearch.infrastructureError": ErrorEntry(5205, 503, "Search infrastructure temporarily unavailable"),
    "jobsearch.failed": ErrorEntry(5206, 500, "Unexpected search failure"),

    # ── Interview 6xxx ─────────────────────────────────────────
    "interview.alreadyCompleted": ErrorEntry(6001, 409, "This mock interview is already completed. Create a new chat to practice again."),
    "interview.invalidStartAction": ErrorEntry(6002, 400, "Interview draft requires action='start'"),
    "interview.draftVersionRequired": ErrorEntry(6003, 400, "draft_version is required"),
    "interview.draftVersionConflict": ErrorEntry(6004, 409, "Draft version is stale; reload the draft before starting."),
    "interview.jobInputConflict": ErrorEntry(6005, 400, "Cannot specify both a selected catalog job and a manual_job."),
    "interview.jobRequired": ErrorEntry(6006, 400, "A job posting is required to start the mock interview."),
    "interview.jobNotFound": ErrorEntry(6007, 404, "Selected job posting was not found"),
    "interview.invalidManualJob": ErrorEntry(6008, 400, "manual_job must be an object with title and description"),
    "interview.manualJobDescInvalid": ErrorEntry(6011, 400, "manual_job.description must contain actual job responsibilities"),
    "interview.resumeInputConflict": ErrorEntry(6013, 400, "Cannot use both a selected saved resume and pasted resume_text simultaneously."),
    "interview.resumeNotFound": ErrorEntry(6014, 404, "Selected resume not found"),
    "interview.invalidResumeText": ErrorEntry(6015, 400, "Provided resume_text is too short or invalid"),
    "interview.invalidAction": ErrorEntry(6016, 400, "Invalid interview action; allowed: answer, skip, clarify, finish"),
    "interview.answerContentRequired": ErrorEntry(6017, 400, "Content is required when action='answer'"),
    "interview.staleQuestion": ErrorEntry(6018, 409, "This question is no longer current. Reload the chat to see the active question."),
    "interview.modelUnavailable": ErrorEntry(6101, 503, "Interview service is temporarily unavailable"),
    "interview.invalidModelOutput": ErrorEntry(6102, 500, "Could not generate a valid structured interview response"),
    "interview.stateMissing": ErrorEntry(6103, 500, "Interview state is missing"),
    "interview.modelError": ErrorEntry(6104, 500, "Interview model error"),
    "interview.startError": ErrorEntry(6105, 500, "Unexpected interview start error"),
    "interview.turnError": ErrorEntry(6106, 500, "Unexpected interview turn error"),

    # ── Billing 7xxx ───────────────────────────────────────────
    "billing.notConfigured": ErrorEntry(7001, 503, "Billing is not configured"),
    "billing.priceChanged": ErrorEntry(7002, 409, "Job search price has changed; please confirm the updated price"),
    "billing.insufficientCoins": ErrorEntry(7003, 402, "Insufficient coins to run job search"),
    "billing.reservationExpired": ErrorEntry(7004, 409, "Operation expired before completion; reservation released"),
    "billing.reservationNotCapturable": ErrorEntry(7005, 409, "Coin reservation is no longer capturable"),

    # ── Users / admin / bookmarks / landing 8xxx ───────────────
    "users.notFound": ErrorEntry(8001, 404, "User not found"),
    "users.usernameTaken": ErrorEntry(8002, 409, "Username already taken"),
    "users.emailExists": ErrorEntry(8003, 409, "Email already exists"),
    "users.phoneExists": ErrorEntry(8004, 409, "Phone number already exists"),
    "users.duplicateData": ErrorEntry(8005, 409, "Duplicate data detected"),
    "users.updateFailed": ErrorEntry(8006, 500, "Update failed"),
    "users.passwordUpdateFailed": ErrorEntry(8007, 500, "Failed to update password"),
    "users.deleteFailed": ErrorEntry(8008, 500, "Error deleting account"),
    "bookmarks.alreadyExists": ErrorEntry(8101, 409, "Already bookmarked"),
    "bookmarks.notFound": ErrorEntry(8102, 404, "Bookmark not found"),
    "admin.statsFailed": ErrorEntry(8201, 500, "Failed to fetch stats"),
    "admin.usersFetchFailed": ErrorEntry(8202, 500, "Failed to fetch users"),
    "admin.cannotDeleteSelf": ErrorEntry(8203, 400, "Cannot delete your own account"),
    "admin.userNotFound": ErrorEntry(8204, 404, "User not found"),
    "admin.userDeleteFailed": ErrorEntry(8205, 500, "Failed to delete user"),
    "admin.jobsFetchFailed": ErrorEntry(8206, 500, "Failed to fetch jobs"),
    "admin.jobNotFound": ErrorEntry(8207, 404, "Job not found"),
    "admin.jobUpdateFailed": ErrorEntry(8208, 500, "Failed to update job"),
    "admin.jobDeleteFailed": ErrorEntry(8209, 500, "Failed to delete job"),
    "admin.cannotChangeOwnRole": ErrorEntry(8210, 400, "Cannot change your own role"),
    "admin.invalidRole": ErrorEntry(8211, 400, "Invalid role; allowed: user, admin"),
    "admin.userUpdateFailed": ErrorEntry(8212, 500, "Failed to update user"),
    "admin.invalidCoinAmount": ErrorEntry(8213, 400, "Coin adjustment amount must be a non-zero integer"),
    "admin.walletAdjustFailed": ErrorEntry(8214, 500, "Failed to adjust wallet balance"),
    "admin.insufficientWalletBalance": ErrorEntry(8215, 400, "User wallet balance is insufficient for this debit"),
    "admin.jobCreateFailed": ErrorEntry(8216, 500, "Failed to create job"),
    "admin.jobUrlExists": ErrorEntry(8217, 409, "A job with this URL already exists"),
    "admin.chatsFetchFailed": ErrorEntry(8218, 500, "Failed to fetch chats"),
    "admin.chatNotFound": ErrorEntry(8219, 404, "Chat not found"),
    "admin.chatDeleteFailed": ErrorEntry(8220, 500, "Failed to delete chat"),
    "admin.resumesFetchFailed": ErrorEntry(8221, 500, "Failed to fetch resumes"),
    "admin.resumeNotFound": ErrorEntry(8222, 404, "Resume not found"),
    "admin.resumeDeleteFailed": ErrorEntry(8223, 500, "Failed to delete resume"),
    "admin.logsFetchFailed": ErrorEntry(8224, 500, "Failed to fetch system logs"),
    "admin.logNotFound": ErrorEntry(8225, 404, "Log entry not found"),
    "admin.billingFetchFailed": ErrorEntry(8226, 500, "Failed to fetch billing data"),
    "admin.reconcileFailed": ErrorEntry(8227, 500, "Failed to reconcile expired reservations"),
    "support.subjectRequired": ErrorEntry(8401, 400, "Ticket subject is required"),
    "support.subjectTooLong": ErrorEntry(8402, 400, "Ticket subject exceeds 200 characters"),
    "support.messageRequired": ErrorEntry(8403, 400, "Ticket message is required"),
    "support.messageTooLong": ErrorEntry(8404, 400, "Ticket message exceeds 4000 characters"),
    "support.invalidCategory": ErrorEntry(8405, 400, "Invalid support ticket category"),
    "support.invalidPriority": ErrorEntry(8406, 400, "Invalid support ticket priority"),
    "support.invalidStatus": ErrorEntry(8407, 400, "Invalid support ticket status"),
    "support.ticketNotFound": ErrorEntry(8408, 404, "Support ticket not found"),
    "support.ticketClosed": ErrorEntry(8409, 409, "This support ticket is closed and cannot receive new replies"),
    "support.createFailed": ErrorEntry(8410, 500, "Failed to create support ticket"),
    "support.fetchFailed": ErrorEntry(8411, 500, "Failed to fetch support tickets"),
    "support.replyFailed": ErrorEntry(8412, 500, "Failed to send support ticket reply"),
    "support.updateFailed": ErrorEntry(8413, 500, "Failed to update support ticket"),
    "support.deleteFailed": ErrorEntry(8414, 500, "Failed to delete support ticket"),
    "generic.landingFailed": ErrorEntry(8301, 500, "Failed to fetch landing data"),

    # ── Generic 9xxx ───────────────────────────────────────────
    "generic.unknown": ErrorEntry(9001, 500, "An unexpected error occurred"),
    "generic.network": ErrorEntry(9002, 503, "Network error. Check your connection and try again"),
}


def get_error(error_key: str) -> ErrorEntry:
    entry = ERROR_CATALOG.get(error_key)
    if entry is None:
        return ERROR_CATALOG["generic.unknown"]
    return entry


def build_error_payload(
    error_key: str,
    *,
    http_status: int | None = None,
    data=None,
    error: str | None = None,
    params: dict | None = None,
) -> tuple[dict, int]:
    """Build the standard error dict and resolved HTTP status.

    `params` is for i18n interpolation only (sibling of `data`).
    """
    known = error_key in ERROR_CATALOG
    entry = get_error(error_key if known else "generic.unknown")
    status = http_status if http_status is not None else entry.http_status
    fallback = entry.message
    if params and error is None:
        try:
            fallback = entry.message.format(**params)
        except (KeyError, ValueError):
            fallback = entry.message
    payload = {
        "status": status,
        "error": error if error is not None else fallback,
        "errorKey": error_key if error_key else "generic.unknown",
        "errorCode": entry.code,
        "data": data,
        "params": params,
    }
    return payload, status
