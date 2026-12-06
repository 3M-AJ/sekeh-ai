import re

PASSWORD_MIN = 8
PASSWORD_MAX = 128

# basic email pattern
_email_re = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

# iran phone numbers: 0912..., +98912..., 98912...
_phone_re = re.compile(r"^(\+98|98|0)?9\d{9}$")


def validate_password(password: str):
    if not password:
        return ("validation.entryRequired", {"entry": "password"})

    if not (PASSWORD_MIN <= len(password) <= PASSWORD_MAX):
        return (
            "validation.entryLength",
            {"entry": "password", "min": PASSWORD_MIN, "max": PASSWORD_MAX},
        )

    if not any(c.isalpha() for c in password):
        return "validation.passwordNeedsLetter"

    if not any(c.isdigit() for c in password):
        return "validation.passwordNeedsDigit"

    return None


def validate_email(email: str, *, required: bool = False):
    """
    Validate email format. When required=True, empty values are rejected.
    Profile paths may still pass required=False for optional optional fields.
    """
    if not email:
        if required:
            return ("validation.entryRequired", {"entry": "email"})
        return None

    email = email.strip().lower()

    if len(email) > 255:
        return ("validation.entryTooLong", {"entry": "email", "max": 255})

    if not _email_re.match(email):
        return ("validation.invalidEntry", {"entry": "email"})

    return None


def validate_phone_number(phone: str):
    """
    Phone number is optional.
    Supports Iranian mobile formats:
    0912xxxxxxx
    +98912xxxxxxx
    98912xxxxxxx
    """
    if not phone:
        return None

    phone = phone.strip()

    if len(phone) > 20:
        return ("validation.entryTooLong", {"entry": "phone", "max": 20})

    if not _phone_re.match(phone):
        return ("validation.invalidEntry", {"entry": "phone"})

    return None
