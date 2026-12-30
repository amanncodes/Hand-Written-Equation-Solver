from django.db import models


class SymbolFeedback(models.Model):
    """A user-confirmed symbol example for the next offline training run."""

    image = models.BinaryField()
    predicted_label = models.CharField(max_length=1)
    corrected_label = models.CharField(max_length=1)
    confidence = models.FloatField(default=0.0)
    model_version = models.CharField(max_length=64, blank=True)
    accepted = models.BooleanField(default=True)
    retraining_cycle = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.predicted_label} → {self.corrected_label} ({self.created_at:%Y-%m-%d})'


class EquationFeedback(models.Model):
    original_equation = models.CharField(max_length=200)
    corrected_equation = models.CharField(max_length=200)
    whole_equation_correct = models.BooleanField()
    model_version = models.CharField(max_length=64, blank=True)
    accepted = models.BooleanField(default=True)
    retraining_cycle = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.original_equation} → {self.corrected_equation}'


class RetrainingRun(models.Model):
    cycle = models.PositiveIntegerField()
    status = models.CharField(max_length=20, default='queued')
    current_accuracy = models.FloatField(null=True)
    candidate_accuracy = models.FloatField(null=True)
    feedback_accuracy = models.FloatField(null=True)
    candidate_feedback_accuracy = models.FloatField(null=True)
    promoted = models.BooleanField(default=False)
    message = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True)

    def __str__(self):
        return f'Cycle {self.cycle}: {self.status}'


class LearningEvent(models.Model):
    event_type = models.CharField(max_length=30)
    model_version = models.CharField(max_length=64, blank=True)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
