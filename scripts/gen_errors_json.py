"""Generate en/fa errors.json from the backend catalog (+ entry labels)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
catalog_path = ROOT / "backend" / "chat_api" / "errors" / "catalog.py"
spec = importlib.util.spec_from_file_location("error_catalog", catalog_path)
mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)
ERROR_CATALOG = mod.ERROR_CATALOG

# Convert Python {param} fallbacks to i18next {{param}} for locale files.
def to_i18n(message: str) -> str:
    out = []
    i = 0
    while i < len(message):
        if message[i] == "{":
            j = message.find("}", i)
            if j != -1 and "{" not in message[i + 1 : j]:
                out.append("{{" + message[i + 1 : j] + "}}")
                i = j + 1
                continue
        out.append(message[i])
        i += 1
    return "".join(out)


FA_OVERRIDES = {
    "auth.missingToken": "توکن احراز هویت موجود نیست",
    "auth.invalidToken": "توکن احراز هویت نامعتبر است",
    "auth.tokenExpired": "توکن منقضی شده است",
    "auth.tokenRevoked": "توکن باطل شده است",
    "auth.emailExists": "این ایمیل قبلاً ثبت شده است",
    "auth.credentialsRequired": "ایمیل و رمز عبور الزامی است",
    "auth.wrongUserInfo": "ایمیل یا رمز عبور اشتباه است",
    "auth.invalidTokenPayload": "اطلاعات توکن نامعتبر است",
    "auth.invalidUser": "کاربر نامعتبر است یا توکن منقضی شده",
    "auth.adminRequired": "دسترسی مجاز نیست: نقش ادمین لازم است",
    "auth.wrongCurrentPassword": "رمز عبور فعلی اشتباه است",
    "auth.otpInvalid": "کد تأیید نامعتبر است",
    "auth.otpExpired": "کد تأیید منقضی شده است",
    "auth.otpTooManyAttempts": "تعداد تلاش‌های تأیید بیش از حد مجاز است",
    "auth.otpResendCooldown": "لطفاً قبل از درخواست کد جدید کمی صبر کنید",
    "auth.signupTokenInvalid": "جلسه ثبت‌نام نامعتبر یا منقضی شده است",
    "auth.passwordMismatch": "تأیید رمز عبور با رمز عبور یکسان نیست",
    "auth.emailSendFailed": "ارسال ایمیل تأیید ناموفق بود",
    "validation.entryRequired": "{{entry}} الزامی است",
    "validation.entryEmpty": "{{entry}} نمی‌تواند خالی باشد",
    "validation.entryTooLong": "{{entry}} از {{max}} کاراکتر بیشتر است",
    "validation.entryTooShort": "{{entry}} باید حداقل {{min}} کاراکتر باشد",
    "validation.entryLength": "طول {{entry}} باید بین {{min}} تا {{max}} باشد",
    "validation.invalidEntry": "{{entry}} وارد شده نامعتبر است",
    "validation.passwordNeedsLetter": "رمز عبور باید حداقل یک حرف داشته باشد",
    "validation.passwordNeedsDigit": "رمز عبور باید حداقل یک رقم داشته باشد",
    "validation.invalidJson": "بدنه درخواست JSON نامعتبر است",
    "validation.invalidMode": "حالت چت نامعتبر است",
    "validation.incompatibleFields": "این فیلدها برای این حالت مجاز نیستند",
    "validation.provenanceRequiresJob": "source_search_chat_id به job_id نیاز دارد",
    "validation.idempotencyKeyRequired": "هدر Idempotency-Key الزامی است",
    "validation.idempotencyKeyTooLong": "Idempotency-Key بیش از حد طولانی است",
    "validation.invalidResumeId": "شناسه رزومه باید عدد صحیح مثبت باشد",
    "validation.invalidJobId": "شناسه آگهی باید عدد صحیح مثبت باشد",
    "validation.invalidProvenanceId": "شناسه چت منبع باید عدد صحیح مثبت باشد",
    "validation.sourceChatNotFound": "چت جستجوی منبع یافت نشد",
    "validation.sourceChatWrongMode": "چت منبع باید از نوع جستجوی شغل باشد",
    "validation.jobNotInSourceChat": "این آگهی در نتایج چت منبع یافت نشد",
    "validation.draftVersionRequired": "نسخه پیش‌نویس الزامی است",
    "validation.invalidContent": "محتوا باید رشته باشد",
    "validation.invalidResumeTextType": "متن رزومه باید رشته باشد",
    "validation.invalidPagination": "page و per_page باید عدد صحیح باشند",
    "validation.jobUrlQueryRequired": "پارامتر job_url الزامی است",
    "validation.passwordsRequired": "رمز عبور فعلی و جدید الزامی است",
    "validation.requirementsType": "نیازمندی‌ها باید لیست یا آبجکت باشند",
    "validation.noValidFields": "هیچ فیلد معتبری ارسال نشده است",
    "chat.idempotencyConflict": "این Idempotency-Key قبلاً با درخواست دیگری استفاده شده است",
    "chat.createInProgress": "ایجاد چت با این کلید در حال انجام است",
    "chat.resumeNotFound": "رزومه یافت نشد",
    "chat.unusableResume": "محتوای رزومه انتخاب‌شده خالی یا غیرقابل استفاده است",
    "chat.jobNotFound": "آگهی یافت نشد",
    "chat.createFailed": "ایجاد چت ناموفق بود",
    "chat.notFound": "چت یافت نشد",
    "chat.modeNotDraftable": "ویرایش پیش‌نویس فقط در حالت جستجوی شغل و مصاحبه پشتیبانی می‌شود",
    "chat.alreadyStarted": "پس از شروع چت نمی‌توان پیش‌نویس را تغییر داد",
    "chat.operationInProgress": "عملیات دیگری روی این چت در حال انجام است",
    "chat.draftVersionConflict": "پیش‌نویس در تب دیگری تغییر کرده است؛ لطفاً دوباره بارگذاری کنید",
    "chat.previousOperationFailed": "عملیات قبلی با این کلید ناموفق بود. با Idempotency-Key جدید دوباره تلاش کنید",
    "chat.botEmptyResponse": "پاسخ خالی از ربات دریافت شد",
    "chat.botProtocolInvalid": "خطای پروتکل: اولین پاسخ نامعتبر است",
    "chat.botProtocolIntent": "خطای پروتکل: اولین پاسخ باید intent باشد",
    "chat.botEmptyContent": "محتوای ربات خالی است",
    "chat.botUnhandled": "خطای غیرمنتظره در جریان پاسخ ربات",
    "resume.notFound": "رزومه یافت نشد",
    "resume.invalidAction": "عملیات نامعتبر برای سازنده رزومه",
    "resume.contentRequired": "محتوا الزامی است",
    "resume.invalidResumeData": "داده‌های رزومه باید یک آبجکت باشد",
    "resume.infoIncomplete": "اطلاعات رزومه ناقص است",
    "resume.invalidLlmOutput": "خروجی سازنده رزومه نامعتبر است",
    "resume.builderError": "خطا در پردازش سازنده رزومه",
    "jobsearch.alreadyCompleted": "این جستجوی شغل قبلاً تکمیل شده است. برای جستجوی جدید چت تازه‌ای بسازید",
    "jobsearch.invalidAction": "جستجوی شغل فقط action='start' را می‌پذیرد",
    "jobsearch.draftVersionRequired": "نسخه پیش‌نویس الزامی است",
    "jobsearch.draftVersionConflict": "نسخه پیش‌نویس قدیمی است؛ قبل از ارسال دوباره بارگذاری کنید",
    "jobsearch.resumeInputConflict": "نمی‌توان همزمان رزومه ذخیره‌شده و متن رزومه را استفاده کرد",
    "jobsearch.attachmentNotFound": "رزومه انتخاب‌شده حذف شده یا دیگر در دسترس نیست",
    "jobsearch.unusableResume": "محتوای رزومه انتخاب‌شده خالی یا غیرقابل استفاده است",
    "jobsearch.inputRequired": "لطفاً متن رزومه یا معیارهای جستجوی شغل را وارد کنید",
    "jobsearch.jobNotFound": "آگهی یافت نشد",
    "jobsearch.catalogQueryFailed": "خطا در جستجوی کاتالوگ آگهی‌ها",
    "jobsearch.embeddingUnavailable": "سرویس embedding در دسترس نیست",
    "jobsearch.embeddingInvalid": "بردار embedding نامعتبر است",
    "jobsearch.emptySummary": "خلاصه جستجو خالی است",
    "jobsearch.infrastructureError": "زیرساخت جستجو موقتاً در دسترس نیست",
    "jobsearch.failed": "خطای غیرمنتظره در جستجو",
    "interview.alreadyCompleted": "این مصاحبه تمرینی قبلاً تکمیل شده است. برای تمرین دوباره چت تازه‌ای بسازید",
    "interview.invalidStartAction": "شروع مصاحبه نیازمند action='start' است",
    "interview.draftVersionRequired": "نسخه پیش‌نویس الزامی است",
    "interview.draftVersionConflict": "نسخه پیش‌نویس قدیمی است؛ قبل از شروع دوباره بارگذاری کنید",
    "interview.jobInputConflict": "نمی‌توان همزمان آگهی کاتالوگ و آگهی دستی را مشخص کرد",
    "interview.jobRequired": "برای شروع مصاحبه تمرینی، آگهی شغلی الزامی است",
    "interview.jobNotFound": "آگهی انتخاب‌شده یافت نشد",
    "interview.invalidManualJob": "آگهی دستی باید شامل عنوان و توضیحات باشد",
    "interview.manualJobDescInvalid": "توضیحات آگهی باید شامل مسئولیت‌های واقعی شغل باشد",
    "interview.resumeInputConflict": "نمی‌توان همزمان رزومه ذخیره‌شده و متن رزومه را استفاده کرد",
    "interview.resumeNotFound": "رزومه انتخاب‌شده یافت نشد",
    "interview.invalidResumeText": "متن رزومه کوتاه یا نامعتبر است",
    "interview.invalidAction": "عملیات مصاحبه نامعتبر است",
    "interview.answerContentRequired": "برای پاسخ دادن، محتوا الزامی است",
    "interview.staleQuestion": "این سوال دیگر فعال نیست. چت را دوباره بارگذاری کنید",
    "interview.modelUnavailable": "سرویس مصاحبه موقتاً در دسترس نیست",
    "interview.invalidModelOutput": "پاسخ ساختاریافته معتبر از مدل دریافت نشد",
    "interview.stateMissing": "وضعیت مصاحبه موجود نیست",
    "interview.modelError": "خطای مدل مصاحبه",
    "interview.startError": "خطای غیرمنتظره در شروع مصاحبه",
    "interview.turnError": "خطای غیرمنتظره در نوبت مصاحبه",
    "billing.notConfigured": "سیستم صورتحساب پیکربندی نشده است",
    "billing.priceChanged": "قیمت جستجوی شغل تغییر کرده است؛ لطفاً قیمت جدید را تأیید کنید",
    "billing.insufficientCoins": "سکه کافی برای اجرای جستجوی شغل ندارید",
    "billing.reservationExpired": "عملیات قبل از تکمیل منقضی شد؛ رزرو آزاد شد",
    "billing.reservationNotCapturable": "رزرو سکه دیگر قابل برداشت نیست",
    "users.notFound": "کاربر یافت نشد",
    "users.emailImmutable": "ایمیل قابل تغییر نیست",
    "users.emailExists": "این ایمیل قبلاً ثبت شده است",
    "users.phoneExists": "این شماره تلفن قبلاً ثبت شده است",
    "users.duplicateData": "داده تکراری شناسایی شد",
    "users.updateFailed": "به‌روزرسانی ناموفق بود",
    "users.passwordUpdateFailed": "به‌روزرسانی رمز عبور ناموفق بود",
    "users.deleteFailed": "خطا در حذف حساب کاربری",
    "bookmarks.alreadyExists": "قبلاً نشان شده است",
    "bookmarks.notFound": "نشان یافت نشد",
    "admin.statsFailed": "دریافت آمار ناموفق بود",
    "admin.usersFetchFailed": "دریافت کاربران ناموفق بود",
    "admin.cannotDeleteSelf": "نمی‌توانید حساب خود را حذف کنید",
    "admin.userNotFound": "کاربر یافت نشد",
    "admin.userDeleteFailed": "حذف کاربر ناموفق بود",
    "admin.jobsFetchFailed": "دریافت آگهی‌ها ناموفق بود",
    "admin.jobNotFound": "آگهی یافت نشد",
    "admin.jobUpdateFailed": "به‌روزرسانی آگهی ناموفق بود",
    "admin.jobDeleteFailed": "حذف آگهی ناموفق بود",
    "generic.landingFailed": "دریافت اطلاعات صفحه اصلی ناموفق بود",
    "generic.unknown": "خطای غیرمنتظره‌ای رخ داد",
    "generic.network": "خطای شبکه. اتصال خود را بررسی کنید و دوباره تلاش کنید",
}

ENTRY_LABELS_EN = {
    "username": "username",
    "password": "password",
    "email": "email",
    "phone": "phone number",
    "title": "title",
    "content": "content",
    "jobUrl": "job URL",
    "jobTitle": "job title",
    "companyName": "company name",
    "resumeText": "resume text",
    "manualJobTitle": "job title",
    "manualJobDescription": "job description",
}

ENTRY_LABELS_FA = {
    "username": "نام کاربری",
    "password": "رمز عبور",
    "email": "ایمیل",
    "phone": "شماره تلفن",
    "title": "عنوان",
    "content": "محتوا",
    "jobUrl": "آدرس آگهی",
    "jobTitle": "عنوان شغلی",
    "companyName": "نام شرکت",
    "resumeText": "متن رزومه",
    "manualJobTitle": "عنوان آگهی",
    "manualJobDescription": "توضیحات آگهی",
}


def nest(flat: dict[str, str]) -> dict:
    root: dict = {}
    for key, value in flat.items():
        parts = key.split(".")
        node = root
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    return root


en_flat = {key: to_i18n(entry.message) for key, entry in ERROR_CATALOG.items()}
fa_flat = {
    key: FA_OVERRIDES.get(key, to_i18n(entry.message))
    for key, entry in ERROR_CATALOG.items()
}
missing = [k for k in en_flat if k not in FA_OVERRIDES]
if missing:
    print("WARN missing FA overrides:", missing)

en_nested = nest(en_flat)
fa_nested = nest(fa_flat)
en_nested["entries"] = ENTRY_LABELS_EN
fa_nested["entries"] = ENTRY_LABELS_FA

en_path = ROOT / "frontend" / "src" / "shared" / "i18n" / "locales" / "en" / "errors.json"
fa_path = ROOT / "frontend" / "src" / "shared" / "i18n" / "locales" / "fa" / "errors.json"
en_path.write_text(json.dumps(en_nested, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")
fa_path.write_text(json.dumps(fa_nested, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")
print(f"wrote {len(en_flat)} keys (+ entries labels)")
