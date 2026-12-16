from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class MailingRecipient(models.Model):
    """Хранит контакт получателя рассылки независимо от аккаунта на сайте."""

    email = models.EmailField("Email", unique=True)
    full_name = models.CharField("Ф. И. О.", max_length=255)
    comment = models.TextField("Комментарий", blank=True)

    class Meta:
        """Задаёт название получателей в админке и порядок списка."""

        verbose_name = "Получатель рассылки"
        verbose_name_plural = "Получатели рассылки"
        ordering = ["full_name", "pk"]

    def __str__(self):
        """Показывает Ф. И. О. и почту для различения однофамильцев."""
        return f"{self.full_name} <{self.email}>"


class MailingMessage(models.Model):
    """Хранит тему и текст, которые можно использовать в нескольких рассылках."""

    subject = models.CharField("Тема письма", max_length=255)
    body = models.TextField("Тело письма")

    class Meta:
        """Задаёт русские названия и стабильный порядок сообщений."""

        verbose_name = "Сообщение рассылки"
        verbose_name_plural = "Сообщения рассылок"
        ordering = ["subject", "pk"]

    def clean(self):
        """Запрещает переносы строк в теме, недопустимые в заголовке письма."""
        super().clean()
        if "\n" in self.subject or "\r" in self.subject:
            raise ValidationError({"subject": "Тема письма должна быть одной строкой."})

    def __str__(self):
        """Возвращает тему для выбора сообщения в рассылке."""
        return self.subject


class Mailing(models.Model):
    """Объединяет сообщение, получателей и фактические даты ручной отправки."""

    class Status(models.TextChoices):
        """Описывает создание, выполнение и завершение ручной отправки."""

        CREATED = "Создана", "Создана"
        STARTED = "Запущена", "Запущена"
        FINISHED = "Завершена", "Завершена"

    class Audience(models.TextChoices):
        """Определяет источник адресов при каждом запуске."""

        SELECTED = "selected", "Выбранные получатели"
        USERS = "users", "Все пользователи"
        AUTHORS = "authors", "Авторы"
        ADMINS = "admins", "Администраторы"

    audience = models.CharField(
        "Аудитория", max_length=10, choices=Audience.choices, default=Audience.SELECTED, editable=False,
    )
    first_send_at = models.DateTimeField("Дата и время первой отправки", null=True, blank=True, editable=False)
    ends_at = models.DateTimeField("Дата и время окончания отправки", null=True, blank=True, editable=False)
    status = models.CharField("Статус", max_length=10, choices=Status.choices, default=Status.CREATED, editable=False)
    message = models.ForeignKey(
        MailingMessage, on_delete=models.PROTECT, verbose_name="Сообщение", related_name="mailings"
    )
    recipients = models.ManyToManyField(MailingRecipient, verbose_name="Получатели", related_name="mailings")

    class Meta:
        """Добавляет право отправки и проверку порядка дат в базе."""

        verbose_name = "Рассылка"
        verbose_name_plural = "Рассылки"
        ordering = ["-first_send_at", "-pk"]
        permissions = [("send_mailing", "Может отправлять рассылки")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gte=models.F("first_send_at")), name="mailing_end_after_start"
            )
        ]

    def __str__(self):
        """Показывает номер рассылки и выбранную тему."""
        return f"Рассылка №{self.pk}: {self.message}"


class MailingDashboard(Mailing):
    """Добавляет раздел статистики без отдельной таблицы."""

    class Meta:
        """Регистрирует название раздела в админке."""
        proxy = True
        verbose_name = "Главная страница"
        verbose_name_plural = "Главная страница"


class UsersMailing(Mailing):
    """Представляет рассылки всем активным аккаунтам."""

    class Meta:
        """Задаёт название раздела без дублирования таблицы."""
        proxy = True
        verbose_name = "Рассылка для всех пользователей"
        verbose_name_plural = "Рассылка для всех пользователей"


class AuthorsMailing(Mailing):
    """Представляет рассылки активным авторам."""

    class Meta:
        """Задаёт название раздела без дублирования таблицы."""
        proxy = True
        verbose_name = "Рассылка для авторов"
        verbose_name_plural = "Рассылка для авторов"


class AdminsMailing(Mailing):
    """Представляет рассылки активным администраторам."""

    class Meta:
        """Задаёт название раздела без дублирования таблицы."""
        proxy = True
        verbose_name = "Рассылка для админов"
        verbose_name_plural = "Рассылка для админов"


class MailingRun(models.Model):
    """Хранит одну строку истории на запуск с итогами и снимком аудитории."""

    mailing = models.ForeignKey(Mailing, on_delete=models.CASCADE, related_name="runs", verbose_name="Рассылка")
    audience = models.CharField("Аудитория", max_length=10, choices=Mailing.Audience.choices)
    started_at = models.DateTimeField("Начало", default=timezone.now)
    finished_at = models.DateTimeField("Окончание", null=True, blank=True)
    total = models.PositiveIntegerField("Всего получателей", default=0)
    succeeded = models.PositiveIntegerField("Успешно", default=0)
    failed = models.PositiveIntegerField("Не успешно", default=0)
    legacy = models.BooleanField("Объединённая прежняя история", default=False)

    class Meta:
        """Показывает новые запуски первыми."""
        verbose_name = "Запуск рассылки"
        verbose_name_plural = "История рассылок"
        ordering = ["-started_at", "-pk"]

    def __str__(self):
        """Возвращает номер запуска без перечисления получателей."""
        return f"Запуск №{self.pk}, рассылка №{self.mailing_id}"


class MailingReachedRecipient(models.Model):
    """Хранит один нормализованный email для общего счётчика успешных получателей."""

    email = models.EmailField(unique=True)

    class Meta:
        """Определяет служебный реестр без истории отдельных отправок."""
        verbose_name = "Уникальный получатель отправленных писем"
        verbose_name_plural = "Уникальные получатели отправленных писем"


class MailingAttempt(models.Model):
    """Фиксирует результат одного письма и сохраняет адрес на момент отправки."""

    class Status(models.TextChoices):
        """Различает принятие письма почтовым backend и ошибку отправки."""

        SUCCESS = "Успешно", "Успешно"
        FAILURE = "Не успешно", "Не успешно"

    run = models.ForeignKey(
        MailingRun, null=True, blank=True, on_delete=models.CASCADE, related_name="details", verbose_name="Запуск",
    )
    attempted_at = models.DateTimeField("Дата и время попытки", default=timezone.now, editable=False)
    status = models.CharField("Статус", max_length=10, choices=Status.choices)
    server_response = models.TextField("Ответ почтового сервера")
    mailing = models.ForeignKey(Mailing, on_delete=models.CASCADE, verbose_name="Рассылка", related_name="attempts")
    recipient_email = models.EmailField("Email получателя")

    class Meta:
        """Показывает свежие попытки первыми."""

        verbose_name = "Попытка рассылки"
        verbose_name_plural = "Попытки рассылок"
        ordering = ["-attempted_at", "-pk"]

    def __str__(self):
        """Обозначает письмо в журнале без включения его содержимого."""
        return f"{self.recipient_email}: {self.status}"


class ContactMessage(models.Model):
    """Сообщение, отправленное через форму обратной связи."""

    name = models.CharField("Имя", max_length=100)
    email = models.EmailField("Почта")
    message = models.TextField("Сообщение")
    created_at = models.DateTimeField("Отправлено", auto_now_add=True)

    class Meta:
        """Задаёт дополнительные настройки модели для Django и базы данных."""

        verbose_name = "Сообщение с формы"
        verbose_name_plural = "Сообщения с формы"
        ordering = ["-created_at"]

    def __str__(self):
        """Возвращает читаемое обозначение записи для админки и списков."""
        return f"{self.name} <{self.email}>"
