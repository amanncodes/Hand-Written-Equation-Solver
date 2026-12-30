from django.contrib import admin
from solver.models import EquationFeedback, LearningEvent, RetrainingRun, SymbolFeedback

admin.site.register(SymbolFeedback)
admin.site.register(EquationFeedback)
admin.site.register(RetrainingRun)
admin.site.register(LearningEvent)
