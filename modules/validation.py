# Input checks. Each function returns the cleaned value,
# or raises ValidationError with a message a user can understand.
import re
from datetime import datetime


class ValidationError(ValueError):
    """Raised when user input is not acceptable."""


EMAIL_PATTERN = re.compile(r"^[\w\.\-+]+@[\w\-]+(\.[\w\-]+)+$")


def require_text(value, label, max_length=100):
    text = str(value).strip()
    if not text:
        raise ValidationError(label + " cannot be empty.")
    if len(text) > max_length:
        raise ValidationError(label + " is too long (max " + str(max_length) + ").")
    return text


def check_email(value, required=False):
    text = str(value).strip()
    if not text:
        if required:
            raise ValidationError("Email cannot be empty.")
        return ""
    if not EMAIL_PATTERN.match(text):
        raise ValidationError("Email format is not valid.")
    return text.lower()


def check_phone(value):
    text = str(value).strip()
    if not text:
        return ""
    digits = re.sub(r"[ \-\(\)\+]", "", text)
    if not digits.isdigit() or not 7 <= len(digits) <= 15:
        raise ValidationError("Phone number is not valid.")
    return text


def check_date(value, label="Date"):
    text = str(value).strip()
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise ValidationError(label + " must look like 2025-01-31.") from None
    return text


def check_number(value, label, minimum=0, maximum=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(label + " must be a number.") from None
    if number < minimum:
        raise ValidationError(label + " cannot be less than " + str(minimum) + ".")
    if maximum is not None and number > maximum:
        raise ValidationError(label + " cannot be more than " + str(maximum) + ".")
    return number


def check_choice(value, label, choices):
    if value not in choices:
        raise ValidationError(label + " must be one of: " + ", ".join(choices) + ".")
    return value
