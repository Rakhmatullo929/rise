from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from .phone import normalize_phone


class Language(models.TextChoices):
    RU = "ru", "Русский"
    UZ = "uz", "Oʻzbekcha"
    EN = "en", "English"


class PhoneField(models.CharField):
    """Строка с телефоном, которая сама приводит ввод к +998901234567."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_length", 16)
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        value = super().to_python(value)
        if value in (None, ""):
            return None
        return normalize_phone(value)

    def formfield(self, **kwargs):
        # В форму можно ввести номер с пробелами и скобками: длину проверяем после нормализации.
        kwargs.setdefault("max_length", 32)
        return super().formfield(**kwargs)


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, phone, password, **extra_fields):
        phone = normalize_phone(phone) if phone else None
        extra_fields["email"] = self.normalize_email(extra_fields.get("email", ""))
        user = self.model(phone=phone, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, phone=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(phone, password, **extra_fields)

    def create_superuser(self, phone, password, **extra_fields):
        if not phone:
            raise ValueError("У администратора должен быть телефон.")
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        return self._create_user(phone, password, **extra_fields)

    def get_by_natural_key(self, username):
        return super().get_by_natural_key(normalize_phone(username))


class User(AbstractBaseUser, PermissionsMixin):
    """Покупатель или сотрудник магазина.

    Логин — телефон. Телефон может быть пустым, пока покупатель вошёл только через
    Google или Telegram: его подтверждают по SMS при первом заказе.
    """

    phone = PhoneField("телефон", unique=True, null=True, blank=True)
    phone_verified_at = models.DateTimeField("телефон подтверждён", null=True, blank=True)
    email = models.EmailField("email", blank=True)
    first_name = models.CharField("имя", max_length=150, blank=True)
    last_name = models.CharField("фамилия", max_length=150, blank=True)
    language = models.CharField("язык", max_length=2, choices=Language.choices, default=Language.RU)
    is_active = models.BooleanField("активен", default=True)
    is_staff = models.BooleanField("доступ в админку", default=False)
    date_joined = models.DateTimeField("дата регистрации", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return self.phone or self.email or f"Пользователь #{self.pk}"

    def get_full_name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part)

    def get_short_name(self) -> str:
        return self.first_name


class SocialAccount(models.Model):
    """Вход через Google или Telegram. У одного покупателя может быть несколько способов входа."""

    class Provider(models.TextChoices):
        GOOGLE = "google", "Google"
        TELEGRAM = "telegram", "Telegram"
        APPLE = "apple", "Apple"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="social_accounts")
    provider = models.CharField("сервис", max_length=20, choices=Provider.choices)
    uid = models.CharField("идентификатор в сервисе", max_length=255)
    display_name = models.CharField("имя в сервисе", max_length=255, blank=True)
    created_at = models.DateTimeField("подключён", auto_now_add=True)

    class Meta:
        verbose_name = "вход через сервис"
        verbose_name_plural = "входы через сервисы"
        constraints = [models.UniqueConstraint(fields=["provider", "uid"], name="unique_social_account")]

    def __str__(self) -> str:
        return f"{self.get_provider_display()}: {self.display_name or self.uid}"


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField("название", max_length=60, blank=True, help_text="Дом, работа")
    city = models.CharField("город или район", max_length=120)
    street = models.CharField("улица", max_length=200)
    house = models.CharField("дом", max_length=20)
    apartment = models.CharField("квартира", max_length=20, blank=True)
    landmark = models.CharField("ориентир", max_length=200, blank=True)
    comment = models.CharField("комментарий курьеру", max_length=300, blank=True)
    is_default = models.BooleanField("основной", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "адрес"
        verbose_name_plural = "адреса"
        ordering = ["-is_default", "-created_at"]

    def __str__(self) -> str:
        return ", ".join(part for part in (self.city, self.street, self.house) if part)


class PhoneCode(models.Model):
    """Код из SMS. Храним только хеш кода."""

    class Purpose(models.TextChoices):
        REGISTER = "register", "Регистрация"
        RESET = "reset", "Восстановление пароля"
        VERIFY = "verify", "Подтверждение телефона"

    phone = models.CharField("телефон", max_length=16, db_index=True)
    purpose = models.CharField("назначение", max_length=10, choices=Purpose.choices)
    code_hash = models.CharField(max_length=64)
    ip = models.GenericIPAddressField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField("попыток ввода", default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "код из SMS"
        verbose_name_plural = "коды из SMS"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.phone} · {self.get_purpose_display()}"
