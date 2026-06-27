from django.views.generic import TemplateView, ListView, CreateView, UpdateView, DeleteView, DetailView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin, UserPassesTestMixin
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.core.cache import cache
from .models import Recipient, Message, Mailing, MailingAttempt
from .forms import RecipientForm, MessageForm, MailingForm


class HomeView(TemplateView):
    template_name = 'mailing/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        total_mailings = cache.get('total_mailings')
        if total_mailings is None:
            total_mailings = Mailing.objects.count()
            cache.set('total_mailings', total_mailings, 60)

        active_mailings = cache.get('active_mailings')
        if active_mailings is None:
            now = timezone.now()
            active_mailings = Mailing.objects.filter(
                status='launched',
                is_active=True,
                start_time__lte=now,
                end_time__gte=now
            ).count()
            cache.set('active_mailings', active_mailings, 60)

        total_recipients = cache.get('total_recipients')
        if total_recipients is None:
            total_recipients = Recipient.objects.count()
            cache.set('total_recipients', total_recipients, 60)

        context['total_mailings'] = total_mailings
        context['active_mailings'] = active_mailings
        context['total_recipients'] = total_recipients

        if self.request.user.is_authenticated:
            user_mailings = Mailing.objects.filter(owner=self.request.user)
            context['user_total_mailings'] = user_mailings.count()

            successful_attempts = MailingAttempt.objects.filter(
                mailing__owner=self.request.user,
                status='success'
            ).count()
            failed_attempts = MailingAttempt.objects.filter(
                mailing__owner=self.request.user,
                status='failed'
            ).count()
            context['successful_attempts'] = successful_attempts
            context['failed_attempts'] = failed_attempts

        return context


class OwnerMixin:
    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        return qs.filter(owner=user)


class OwnerCreateMixin:
    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class RecipientListView(LoginRequiredMixin, ListView):
    model = Recipient
    template_name = 'mailing/recipient_list.html'
    context_object_name = 'recipients'
    paginate_by = 10

    def get_queryset(self):
        qs = Recipient.objects.all()
        user = self.request.user
        if user.has_perm('mailing.can_view_all_recipients') or user.is_superuser:
            return qs
        return qs.filter(owner=user)


class RecipientCreateView(LoginRequiredMixin, OwnerCreateMixin, CreateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailing/recipient_form.html'
    success_url = reverse_lazy('mailing:recipient_list')

    def form_valid(self, form):
        messages.success(self.request, 'Получатель успешно добавлен!')
        return super().form_valid(form)


class RecipientUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailing/recipient_form.html'
    success_url = reverse_lazy('mailing:recipient_list')

    def test_func(self):
        obj = self.get_object()
        user = self.request.user
        return user.is_superuser or obj.owner == user

    def form_valid(self, form):
        messages.success(self.request, 'Получатель успешно обновлен!')
        return super().form_valid(form)


class RecipientDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Recipient
    template_name = 'mailing/recipient_confirm_delete.html'
    success_url = reverse_lazy('mailing:recipient_list')

    def test_func(self):
        obj = self.get_object()
        user = self.request.user
        return user.is_superuser or obj.owner == user

    def delete(self, request, *args, **kwargs):
        messages.success(self.request, 'Получатель успешно удален!')
        return super().delete(request, *args, **kwargs)


class MessageListView(LoginRequiredMixin, ListView):
    model = Message
    template_name = 'mailing/message_list.html'
    context_object_name = 'messages'
    paginate_by = 10

    def get_queryset(self):
        qs = Message.objects.all()
        user = self.request.user
        if user.has_perm('mailing.can_view_all_messages') or user.is_superuser:
            return qs
        return qs.filter(owner=user)


class MessageCreateView(LoginRequiredMixin, OwnerCreateMixin, CreateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailing/message_form.html'
    success_url = reverse_lazy('mailing:message_list')

    def form_valid(self, form):
        messages.success(self.request, 'Сообщение успешно создано!')
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailing/message_form.html'
    success_url = reverse_lazy('mailing:message_list')

    def test_func(self):
        obj = self.get_object()
        user = self.request.user
        return user.is_superuser or obj.owner == user

    def form_valid(self, form):
        messages.success(self.request, 'Сообщение успешно обновлено!')
        return super().form_valid(form)


class MessageDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Message
    template_name = 'mailing/message_confirm_delete.html'
    success_url = reverse_lazy('mailing:message_list')

    def test_func(self):
        obj = self.get_object()
        user = self.request.user
        return user.is_superuser or obj.owner == user

    def delete(self, request, *args, **kwargs):
        messages.success(self.request, 'Сообщение успешно удалено!')
        return super().delete(request, *args, **kwargs)


class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = 'mailing/mailing_list.html'
    context_object_name = 'mailings'
    paginate_by = 10

    def get_queryset(self):
        qs = Mailing.objects.select_related('message').prefetch_related('recipients')
        user = self.request.user
        if user.has_perm('mailing.can_view_all_mailings') or user.is_superuser:
            mailings = qs
        else:
            mailings = qs.filter(owner=user)
        for mailing in mailings:
            mailing.update_status()
        return mailings


class MailingDetailView(LoginRequiredMixin, DetailView):
    model = Mailing
    template_name = 'mailing/mailing_detail.html'
    context_object_name = 'mailing'

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        obj.update_status()
        return obj

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['attempts'] = self.object.attempts.all()[:20]
        return context


class MailingCreateView(LoginRequiredMixin, OwnerCreateMixin, CreateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailing/mailing_form.html'
    success_url = reverse_lazy('mailing:mailing_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, 'Рассылка успешно создана!')
        return response


class MailingUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailing/mailing_form.html'

    def test_func(self):
        obj = self.get_object()
        user = self.request.user
        return user.is_superuser or obj.owner == user

    def get_success_url(self):
        return reverse_lazy('mailing:mailing_detail', kwargs={'pk': self.object.pk})


class MailingDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Mailing
    template_name = 'mailing/mailing_confirm_delete.html'

    def test_func(self):
        obj = self.get_object()
        user = self.request.user
        return user.is_superuser or obj.owner == user

    def get_success_url(self):
        return reverse_lazy('mailing:mailing_detail', kwargs={'pk': self.object.pk})

    def delete(self, request, *args, **kwargs):
        messages.success(self.request, 'Рассылка успешно удалена!')
        return super().delete(request, *args, **kwargs)


def send_mailing(request, pk):
    """Ручной запуск рассылки"""
    mailing = get_object_or_404(Mailing, pk=pk)
    mailing.update_status()

    if not mailing.is_active_now():
        messages.error(request, 'Рассылка не активна или её время ещё не наступило!')
        return redirect('mailing:mailing_detail', pk=pk)

    if not mailing.is_active:
        messages.error(request, 'Рассылка отключена!')
        return redirect('mailing:mailing_detail', pk=pk)

    recipients = mailing.recipients.all()
    attempts = []
    success_count = 0
    fail_count = 0

    for recipient in recipients:
        try:
            send_mail(
                subject=mailing.message.subject,
                message=mailing.message.body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=False,
            )

            attempts.append(MailingAttempt(
                mailing=mailing,
                recipient=recipient,
                status='success',
                server_response='OK'
            ))
            success_count += 1

        except Exception as e:
            attempts.append(MailingAttempt(
                mailing=mailing,
                recipient=recipient,
                status='failed',
                server_response=str(e)
            ))
            fail_count += 1

    if attempts:
        MailingAttempt.objects.bulk_create(attempts)

    messages.success(
        request,
        f'Рассылка отправлена! Успешно: {success_count}, Ошибок: {fail_count}'
    )
    return redirect('mailing:mailing_detail', pk=pk)
