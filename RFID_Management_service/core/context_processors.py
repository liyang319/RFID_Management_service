from .models import Alert


def platform_context(request):
    if not request.user.is_authenticated:
        return {}
    return {
        'open_alert_count': Alert.objects.exclude(status=Alert.Status.CLOSED).count(),
    }
