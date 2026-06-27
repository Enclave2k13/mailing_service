from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from mailing.models import Mailing, MailingAttempt


class Command(BaseCommand):
    help = 'Отправляет все активные рассылки'

    def handle(self, *args, **options):
        self.stdout.write('🔄 Проверка рассылок...')

        now = timezone.now()
        mailings = Mailing.objects.filter(
            is_active=True,
            start_time__lte=now,
            end_time__gte=now
        )

        if not mailings.exists():
            self.stdout.write('ℹ️ Нет активных рассылок для отправки')
            return

        self.stdout.write(f'📨 Найдено рассылок: {mailings.count()}')

        for mailing in mailings:
            self.stdout.write(f'\n🚀 Обработка рассылки #{mailing.id}')
            mailing.update_status()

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
                    self.stdout.write(f'  ✅ {recipient.email}')

                except Exception as e:
                    attempts.append(MailingAttempt(
                        mailing=mailing,
                        recipient=recipient,
                        status='failed',
                        server_response=str(e)
                    ))
                    fail_count += 1
                    self.stdout.write(f'  ❌ {recipient.email}: {e}')

            if attempts:
                MailingAttempt.objects.bulk_create(attempts)

            self.stdout.write(f'  📊 Итог: успешно {success_count}, ошибок {fail_count}')

            mailing.update_status()

        self.stdout.write(self.style.SUCCESS('\n✅ Все рассылки обработаны!'))