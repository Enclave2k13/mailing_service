from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView
from django.contrib.auth.views import LoginView as BaseLoginView
from django.contrib.auth.views import LogoutView as BaseLogoutView
from django.contrib.auth.views import PasswordResetView as BasePasswordResetView
from django.contrib.auth.views import PasswordResetDoneView as BasePasswordResetDoneView
from django.contrib.auth.views import PasswordResetConfirmView as BasePasswordResetConfirmView
from django.contrib.auth.views import PasswordResetCompleteView as BasePasswordResetCompleteView
from django.contrib.auth import logout
from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin, UserPassesTestMixin
from django.contrib.auth import login
from django.contrib.sites.shortcuts import get_current_site
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.db.models import Q
from .forms import UserRegisterForm, UserLoginForm
from .models import User


def generate_email_token(user):
    from django.contrib.auth.tokens import default_token_generator
    return default_token_generator.make_token(user)


def send_verification_email(request, user):
    current_site = get_current_site(request)
    token = generate_email_token(user)
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    verification_url = f'http://{current_site.domain}/users/verify/{uid}/{token}/'

    send_mail(
        subject='Подтверждение регистрации',
        message=f'Перейдите по ссылке для подтверждения email: {verification_url}',
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def verify_email(request, uidb64, token):
    from django.contrib.auth.tokens import default_token_generator
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        user.email_verified = True
        user.save()
        messages.success(request, 'Email успешно подтверждён! Теперь вы можете войти.')
    else:
        messages.error(request, 'Ссылка для подтверждения недействительна.')

    return redirect('users:login')


class RegisterView(CreateView):
    model = User
    form_class = UserRegisterForm
    template_name = 'users/register.html'
    success_url = reverse_lazy('users:login')

    def form_valid(self, form):
        response = super().form_valid(form)
        user = form.instance
        send_verification_email(self.request, user)
        messages.success(
            self.request,
            'Регистрация прошла успешно! Письмо с подтверждением отправлено на ваш email.'
        )
        return response


class LoginView(BaseLoginView):
    form_class = UserLoginForm
    template_name = 'users/login.html'
    success_url = reverse_lazy('mailing:home')

    def form_valid(self, form):
        user = form.get_user()
        if not user.email_verified and not user.is_superuser:
            messages.error(self.request, 'Пожалуйста, подтвердите ваш email перед входом.')
            return self.form_invalid(form)
        messages.success(self.request, 'Вход выполнен успешно!')
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, 'Неверный email или пароль!')
        return super().form_invalid(form)


def logout_view(request):
    logout(request)
    messages.success(request, 'Вы вышли из системы.')
    return redirect('mailing:home')


class PasswordResetView(BasePasswordResetView):
    template_name = 'users/password_reset.html'
    email_template_name = 'users/password_reset_email.html'
    success_url = reverse_lazy('users:password_reset_done')


class PasswordResetDoneView(BasePasswordResetDoneView):
    template_name = 'users/password_reset_done.html'


class PasswordResetConfirmView(BasePasswordResetConfirmView):
    template_name = 'users/password_reset_confirm.html'
    success_url = reverse_lazy('users:password_reset_complete')


class PasswordResetCompleteView(BasePasswordResetCompleteView):
    template_name = 'users/password_reset_complete.html'


class UserListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = User
    template_name = 'users/user_list.html'
    context_object_name = 'users'
    permission_required = 'users.can_view_users'


class UserToggleActiveView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = User
    fields = ['is_active']
    permission_required = 'users.can_block_user'

    def post(self, request, *args, **kwargs):
        user = self.get_object()
        user.is_active = not user.is_active
        user.save()
        status = 'активирован' if user.is_active else 'заблокирован'
        messages.success(request, f'Пользователь {user.email} {status}.')
        return redirect('users:user_list')
