import smtplib

from django.core.mail.backends.smtp import EmailBackend


class ExplicitEHLOSMTP_SSL(smtplib.SMTP_SSL):
    """
    Gmail SSL connection with an explicit, valid EHLO hostname.
    """

    def login(self, user, password, *, initial_response_ok=True):
        code, response = self.ehlo("localhost")

        if code != 250:
            raise smtplib.SMTPHeloError(code, response)

        return super().login(
            user,
            password,
            initial_response_ok=initial_response_ok,
        )


class GmailEmailBackend(EmailBackend):
    """
    Custom Django email backend using Gmail SMTP SSL.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Avoid invalid Unicode computer hostnames in SMTP greetings.
        self.local_hostname = "localhost"

    @property
    def connection_class(self):
        if self.use_ssl:
            return ExplicitEHLOSMTP_SSL

        return smtplib.SMTP