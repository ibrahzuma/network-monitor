"""Reusable view mixins for permission gating."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect


class WriteRequiredMixin(LoginRequiredMixin):
    """LoginRequired + write capability check.

    Viewer-role users are blocked from any view inheriting this mixin. Apply
    to all mutation views (create / update / delete / clone / bulk-delete /
    pause / run-check). Admins and standard users pass through.
    """

    redirect_url_name = 'dashboard'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.can_write():
            messages.error(request, 'Read-only viewer — write access required for that action.')
            return redirect(self.redirect_url_name)
        return super().dispatch(request, *args, **kwargs)


class AdminRequiredMixin(LoginRequiredMixin):
    """LoginRequired + role check.

    Standard users (`role=standard`, non-superuser) get a flash error and
    redirect to the dashboard. Use on any view that mutates dangerous state
    (executes scripts, configures notifications, scans networks, etc).
    """

    redirect_url_name = 'dashboard'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.is_admin():
            messages.error(request, 'Admin privileges required for that action.')
            return redirect(self.redirect_url_name)
        return super().dispatch(request, *args, **kwargs)
