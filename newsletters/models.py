"""Which newsletters went out, so each one is sent once."""
from django.conf import settings
from django.db import models

from challenges.stats import MONTH, QUARTER, YEAR

KIND_CHOICES = [
    (MONTH, 'month'),
    (QUARTER, 'quarter'),
    (YEAR, 'year'),
]


class SentNewsletter(models.Model):
    """A newsletter of a user's month, quarter or year, sent or skipped: one with nothing logged, or one whose days a
    bigger newsletter sent the same day covered."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_newsletters')
    kind = models.CharField(max_length=7, choices=KIND_CHOICES)
    first_date = models.DateField()
    is_skipped = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'kind', 'first_date'], name='unique_sent_newsletter'),
        ]

    def __str__(self):
        return f'{self.user} {self.kind} {self.first_date}'
