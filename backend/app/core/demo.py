"""Demo accounts, added by app.scripts.seed_demo: made-up people with made-up contact details.

They get in-app notifications like everyone else, but never an email or a text message: their
phone numbers are random and could belong to real people.
"""

DEMO_EMAIL_PREFIX = "demo."
DEMO_EMAIL_DOMAIN = "@example.com"


def is_demo_email(email: str) -> bool:
    email = email.lower()
    return email.startswith(DEMO_EMAIL_PREFIX) and email.endswith(DEMO_EMAIL_DOMAIN)
