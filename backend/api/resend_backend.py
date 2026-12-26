"""Single-recipient, plain-text authentication messages over HTTPS."""
import os
import requests
from .mail_budget import reserve
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ResendBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            try:
                if len(message.to) != 1 or message.cc or message.bcc or message.attachments or message.reply_to:
                    raise ValueError('Unsupported authentication message')
                contact = getattr(message, 'catalog_suggestion', False)
                if not contact:
                    # During pilot only explicitly approved inboxes may receive links.
                    allowed = os.environ.get('FITTRACK_AUTH_RECIPIENTS', '')
                    if allowed != '*' and message.to[0].lower() not in {
                        address.strip().lower() for address in allowed.split(',') if address.strip()
                    }:
                        raise ValueError('Recipient outside pilot')
                reserve(contact)
                response = requests.post(
                    'https://api.resend.com/emails',
                    headers={'Authorization': 'Bearer ' + settings.RESEND_API_KEY},
                    json={'from': settings.DEFAULT_FROM_EMAIL, 'to': message.to,
                          'subject': message.subject, 'text': message.body},
                    timeout=settings.EMAIL_TIMEOUT, allow_redirects=False,
                )
                if response.status_code != 200 or not response.json().get('id'):
                    raise ValueError('Rejected')
            except (requests.RequestException, ValueError, AttributeError):
                if not self.fail_silently:
                    raise RuntimeError('Resend no confirmó la aceptación del mensaje') from None
            else:
                sent += 1
        return sent
