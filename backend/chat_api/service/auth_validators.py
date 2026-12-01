import re

USERNAME_MIN = 3
USERNAME_MAX = 32
PASSWORD_MIN = 8
PASSWORD_MAX = 128

# username: lowercase letters, numbers, dot, underscore, dash
_username_re = re.compile(r"^[a-z0-9._-]+$")

# basic email pattern
_email_re = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

# iran phone numbers: 0912..., +98912..., 98912...
_phone_re = re.compile(r"^(\+98|98|0)?9\d{9}$")


def validate_username(username: str):
    if not username:
        return ("validation.entryRequired", {"entry": "username"})

    username = username.strip().lower()

    if not (USERNAME_MIN <= len(username) <= USERNAME_MAX):
        return (
            "validation.entryLength",
            {"entry": "username", "min": USERNAME_MIN, "max": USERNAME_MAX},
        )

    if not _username_re.match(username):
        return ("validation.invalidEntry", {"entry": "username"})

    return None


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


def validate_email(email: str):
    """
    Email is optional, but if provided must be valid.
    """

    if not email:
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
