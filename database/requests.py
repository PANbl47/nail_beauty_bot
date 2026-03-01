from datetime import datetime, timedelta, timezone
from sqlalchemy import select, update, and_, delete
from sqlalchemy.orm import selectinload

from database.engine import async_session_maker
from database.models import (
    User, Master, Service, Slot, Appointment,
    Portfolio, UserRole, AppointmentStatus
)
from data.config import HOLD_MINUTES

MSK = timezone(timedelta(hours=3))


def _now_msk() -> datetime:
    return datetime.now(MSK).replace(tzinfo=None)


# ─── USERS ────────────────────────────────────────────────────────────────────

async def get_or_create_user(tg_id: int, full_name: str, username: str | None) -> User:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.tg_id == tg_id))
        user = result.scalar_one_or_none()
        if not user:
            user = User(tg_id=tg_id, full_name=full_name, username=username)
            session.add(user)
            await session.commit()
            await session.refresh(user)
        else:
            # Обновляем имя и username если изменились
            changed = False
            if user.full_name != full_name:
                user.full_name = full_name
                changed = True
            if user.username != username:
                user.username = username
                changed = True
            if changed:
                await session.commit()
                await session.refresh(user)
        return user


async def get_user_by_tg_id(tg_id: int) -> User | None:
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.tg_id == tg_id))
        return result.scalar_one_or_none()


async def get_user_by_username(username: str) -> User | None:
    """Поиск пользователя по @username (регистронезависимо, @ в начале необязателен)."""
    async with async_session_maker() as session:
        clean = username.lstrip("@").lower()
        result = await session.execute(
            select(User).where(User.username.ilike(clean))
        )
        return result.scalar_one_or_none()


async def update_user_phone(tg_id: int, phone: str):
    async with async_session_maker() as session:
        await session.execute(
            update(User).where(User.tg_id == tg_id).values(phone=phone)
        )
        await session.commit()


async def ban_user(tg_id: int, is_banned: bool = True):
    async with async_session_maker() as session:
        await session.execute(
            update(User).where(User.tg_id == tg_id).values(is_banned=is_banned)
        )
        await session.commit()


async def get_all_clients() -> list[User]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.role == UserRole.client, User.is_banned == False)
        )
        return result.scalars().all()

async def complete_registration(tg_id: int, full_name: str) -> None:
    """Завершает регистрацию пользователя — сохраняет имя и отмечает как зарегистрированного."""
    async with async_session_maker() as session:
        await session.execute(
            update(User)
            .where(User.tg_id == tg_id)
            .values(full_name=full_name, is_registered=True)
        )
        await session.commit()


async def is_user_registered(tg_id: int) -> bool:
    """Проверяет, прошёл ли пользователь регистрацию."""
    async with async_session_maker() as session:
        result = await session.execute(
            select(User.is_registered).where(User.tg_id == tg_id)
        )
        row = result.scalar_one_or_none()
        return bool(row) if row is not None else False



# ─── MASTERS ──────────────────────────────────────────────────────────────────

async def get_all_masters() -> list[Master]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Master)
            .where(Master.is_active == True)
            .options(selectinload(Master.user))
        )
        return result.scalars().all()


async def get_master_by_id(master_id: int) -> Master | None:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Master)
            .where(Master.id == master_id)
            .options(selectinload(Master.user))
        )
        return result.scalar_one_or_none()


async def get_master_by_user_id(user_id: int) -> Master | None:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Master)
            .where(Master.user_id == user_id)
            .options(selectinload(Master.user))
        )
        return result.scalar_one_or_none()


async def get_master_by_tg_id(tg_id: int) -> Master | None:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Master)
            .join(User)
            .where(User.tg_id == tg_id)
            .options(selectinload(Master.user))
        )
        return result.scalar_one_or_none()


async def add_master(user_id: int, specialization: str, description: str | None = None) -> Master | None:
    """Добавляет мастера. Возвращает None если мастер уже существует."""
    async with async_session_maker() as session:
        # Проверяем что мастера ещё нет
        existing = await session.execute(
            select(Master).where(Master.user_id == user_id)
        )
        if existing.scalar_one_or_none():
            return None
        master = Master(user_id=user_id, specialization=specialization, description=description)
        session.add(master)
        await session.execute(
            update(User).where(User.id == user_id).values(role=UserRole.master)
        )
        await session.commit()
        await session.refresh(master)
        return master


async def delete_master(master_id: int) -> bool:
    """
    Удаляет мастера со всеми связанными данными.
    cascade="all, delete-orphan" в моделях + ondelete="CASCADE" в FK
    обеспечивают правильный порядок удаления на уровне ORM и БД.
    """
    async with async_session_maker() as session:
        result = await session.execute(
            select(Master)
            .where(Master.id == master_id)
            .options(
                selectinload(Master.slots),
                selectinload(Master.appointments),
                selectinload(Master.portfolio),
            )
        )
        master = result.scalar_one_or_none()
        if not master:
            return False

        # Снимаем роль мастера с пользователя
        await session.execute(
            update(User).where(User.id == master.user_id).values(role=UserRole.client)
        )

        # ORM cascade удалит slots, appointments, portfolio автоматически
        await session.delete(master)
        await session.commit()
        return True


# ─── SERVICES ─────────────────────────────────────────────────────────────────

async def get_all_services() -> list[Service]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Service).where(Service.is_active == True)
        )
        return result.scalars().all()


async def get_service_by_id(service_id: int) -> Service | None:
    async with async_session_maker() as session:
        result = await session.execute(select(Service).where(Service.id == service_id))
        return result.scalar_one_or_none()


async def add_service(name: str, price: int, duration: int, description: str | None = None) -> Service:
    async with async_session_maker() as session:
        service = Service(name=name, price=price, duration=duration, description=description)
        session.add(service)
        await session.commit()
        await session.refresh(service)
        return service


async def delete_service(service_id: int) -> bool:
    """
    Удаляет услугу.
    Отменяет все активные записи с этой услугой перед удалением.
    """
    async with async_session_maker() as session:
        result = await session.execute(select(Service).where(Service.id == service_id))
        service = result.scalar_one_or_none()
        if not service:
            return False

        # Отменяем все активные записи с этой услугой
        await session.execute(
            update(Appointment)
            .where(
                and_(
                    Appointment.service_id == service_id,
                    Appointment.status.in_([AppointmentStatus.pending, AppointmentStatus.confirmed]),
                )
            )
            .values(status=AppointmentStatus.cancelled)
        )

        await session.delete(service)
        await session.commit()
        return True


# ─── SLOTS ────────────────────────────────────────────────────────────────────

async def get_free_slots(master_id: int, service_id: int | None = None) -> list[Slot]:
    """
    Свободные слоты мастера.
    Если service_id указан — только слоты под эту услугу.
    """
    async with async_session_maker() as session:
        now_msk = _now_msk()
        min_time = now_msk + timedelta(hours=2)

        conditions = [
            Slot.master_id == master_id,
            Slot.is_free == True,
            Slot.start_time > min_time,
        ]
        if service_id is not None:
            conditions.append(Slot.service_id == service_id)

        result = await session.execute(
            select(Slot).where(and_(*conditions)).order_by(Slot.start_time)
        )
        slots = result.scalars().all()

        return [
            slot for slot in slots
            if slot.temp_hold_until is None or slot.temp_hold_until < now_msk
        ]


async def get_all_slots() -> list[Slot]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Slot)
            .options(selectinload(Slot.master).selectinload(Master.user))
            .order_by(Slot.start_time)
        )
        return result.scalars().all()


async def get_slot_by_id(slot_id: int) -> Slot | None:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Slot)
            .where(Slot.id == slot_id)
            .options(selectinload(Slot.master).selectinload(Master.user))
        )
        return result.scalar_one_or_none()


async def hold_slot(slot_id: int) -> bool:
    """Временная бронь слота на HOLD_MINUTES минут."""
    async with async_session_maker() as session:
        result = await session.execute(select(Slot).where(Slot.id == slot_id))
        slot = result.scalar_one_or_none()
        if not slot:
            return False
        now_msk = _now_msk()
        if not slot.is_free or (slot.temp_hold_until and slot.temp_hold_until > now_msk):
            return False
        slot.temp_hold_until = now_msk + timedelta(minutes=HOLD_MINUTES)
        await session.commit()
        return True


async def release_slot(slot_id: int | None):
    """Сброс холда — слот снова доступен для записи."""
    if slot_id is None:
        return
    async with async_session_maker() as session:
        await session.execute(
            update(Slot)
            .where(Slot.id == slot_id)
            .values(temp_hold_until=None)
        )
        await session.commit()


async def book_slot(slot_id: int):
    """Окончательно забронировать — никто больше не может записаться."""
    async with async_session_maker() as session:
        await session.execute(
            update(Slot)
            .where(Slot.id == slot_id)
            .values(is_free=False, temp_hold_until=None)
        )
        await session.commit()


async def free_slot_after_cancel(slot_id: int):
    """Освободить слот после отмены клиентом."""
    async with async_session_maker() as session:
        await session.execute(
            update(Slot)
            .where(Slot.id == slot_id)
            .values(is_free=True, temp_hold_until=None)
        )
        await session.commit()


async def get_masters_by_service(service_id: int) -> list[Master]:
    """
    Мастера у которых есть хотя бы один свободный слот под эту услугу.
    Два условия: слот привязан к услуге (slot.service_id) + мастер связан с услугой (master_services).
    """
    async with async_session_maker() as session:
        now_msk = _now_msk()
        min_time = now_msk + timedelta(hours=2)

        # ID мастеров у которых есть свободный слот под эту услугу
        subq = (
            select(Slot.master_id)
            .where(and_(
                Slot.service_id == service_id,
                Slot.is_free == True,
                Slot.start_time > min_time,
            ))
            .distinct()
            .scalar_subquery()
        )

        result = await session.execute(
            select(Master)
            .where(Master.id.in_(subq))
            .where(Master.is_active == True)
            .options(selectinload(Master.user))
        )
        return result.scalars().all()


async def add_master_service(master_id: int, service_id: int) -> bool:
    """Привязать услугу к мастеру."""
    async with async_session_maker() as session:
        result = await session.execute(
            select(Master).where(Master.id == master_id).options(selectinload(Master.services))
        )
        master = result.scalar_one_or_none()
        if not master:
            return False
        svc_result = await session.execute(select(Service).where(Service.id == service_id))
        service = svc_result.scalar_one_or_none()
        if not service:
            return False
        if service not in master.services:
            master.services.append(service)
            await session.commit()
        return True


async def get_master_services(master_id: int) -> list:
    """Список услуг мастера."""
    async with async_session_maker() as session:
        result = await session.execute(
            select(Master).where(Master.id == master_id).options(selectinload(Master.services))
        )
        master = result.scalar_one_or_none()
        return master.services if master else []


async def add_slot(master_id: int, start_time, end_time, service_id: int | None = None) -> "Slot":
    async with async_session_maker() as session:
        slot = Slot(master_id=master_id, start_time=start_time, end_time=end_time, service_id=service_id)
        session.add(slot)
        await session.commit()
        await session.refresh(slot)
        return slot


async def delete_slot(slot_id: int) -> bool:
    """
    Удаляет слот.
    Если на слот есть активная запись — отменяет её перед удалением.
    """
    async with async_session_maker() as session:
        result = await session.execute(
            select(Slot)
            .where(Slot.id == slot_id)
            .options(selectinload(Slot.appointment))
        )
        slot = result.scalar_one_or_none()
        if not slot:
            return False

        # Отменяем активную запись если есть
        if slot.appointment and slot.appointment.status in (
            AppointmentStatus.pending, AppointmentStatus.confirmed
        ):
            slot.appointment.status = AppointmentStatus.cancelled

        await session.delete(slot)
        await session.commit()
        return True


async def release_expired_holds():
    """Освободить все истёкшие холды."""
    async with async_session_maker() as session:
        now_msk = _now_msk()
        await session.execute(
            update(Slot)
            .where(
                and_(
                    Slot.temp_hold_until != None,
                    Slot.temp_hold_until < now_msk,
                    Slot.is_free == True,
                )
            )
            .values(temp_hold_until=None)
        )
        await session.commit()


async def get_slots_by_master_id(master_id: int) -> list[Slot]:
    """Получить все слоты конкретного мастера."""
    async with async_session_maker() as session:
        result = await session.execute(
            select(Slot)
            .where(Slot.master_id == master_id)
            .options(selectinload(Slot.master).selectinload(Master.user))
            .order_by(Slot.start_time)
        )
        return result.scalars().all()


async def delete_past_slots():
    """Удалить прошедшие слоты БЕЗ активных записей."""
    async with async_session_maker() as session:
        now_msk = _now_msk()
        # Ищем только свободные прошедшие слоты (без записей)
        result = await session.execute(
            select(Slot)
            .where(
                and_(
                    Slot.end_time < now_msk,
                    Slot.is_free == True,
                )
            )
            .options(selectinload(Slot.appointment))
        )
        slots = result.scalars().all()
        deleted = 0
        for slot in slots:
            if slot.appointment is None:
                await session.delete(slot)
                deleted += 1
        await session.commit()
        return deleted


# ─── APPOINTMENTS ─────────────────────────────────────────────────────────────

async def create_appointment(
    client_id: int, master_id: int, service_id: int, slot_id: int
) -> Appointment:
    async with async_session_maker() as session:
        appointment = Appointment(
            client_id=client_id,
            master_id=master_id,
            service_id=service_id,
            slot_id=slot_id,
        )
        session.add(appointment)
        await session.commit()
        await session.refresh(appointment)
        return appointment


async def get_appointment_by_id(appointment_id: int) -> Appointment | None:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Appointment)
            .where(Appointment.id == appointment_id)
            .options(
                selectinload(Appointment.client),
                selectinload(Appointment.master).selectinload(Master.user),
                selectinload(Appointment.service),
                selectinload(Appointment.slot),
            )
        )
        return result.scalar_one_or_none()


async def update_appointment_status(appointment_id: int, status: AppointmentStatus):
    async with async_session_maker() as session:
        await session.execute(
            update(Appointment)
            .where(Appointment.id == appointment_id)
            .values(status=status)
        )
        await session.commit()


async def get_master_appointments(master_id: int) -> list[Appointment]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Appointment)
            .where(
                and_(
                    Appointment.master_id == master_id,
                    Appointment.status.in_([AppointmentStatus.pending, AppointmentStatus.confirmed]),
                )
            )
            .options(
                selectinload(Appointment.client),
                selectinload(Appointment.service),
                selectinload(Appointment.slot),
            )
            .order_by(Appointment.created_at.desc())
        )
        return result.scalars().all()


async def get_client_appointments(user_id: int) -> list[Appointment]:
    """Активные записи клиента (pending + confirmed) — только будущие."""
    async with async_session_maker() as session:
        now_msk = _now_msk()
        result = await session.execute(
            select(Appointment)
            .join(Slot)
            .where(
                and_(
                    Appointment.client_id == user_id,
                    Appointment.status.in_([AppointmentStatus.pending, AppointmentStatus.confirmed]),
                    Slot.start_time > now_msk,
                )
            )
            .options(
                selectinload(Appointment.master).selectinload(Master.user),
                selectinload(Appointment.service),
                selectinload(Appointment.slot),
            )
            .order_by(Slot.start_time)
        )
        return result.scalars().all()


async def get_all_appointments() -> list[Appointment]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Appointment)
            .options(
                selectinload(Appointment.client),
                selectinload(Appointment.master).selectinload(Master.user),
                selectinload(Appointment.service),
                selectinload(Appointment.slot),
            )
            .order_by(Appointment.created_at.desc())
        )
        return result.scalars().all()


async def cancel_appointment(appointment_id: int) -> bool:
    """
    Отменить запись администратором или мастером.
    Слот освобождается обратно для записи.
    """
    async with async_session_maker() as session:
        result = await session.execute(
            select(Appointment)
            .where(Appointment.id == appointment_id)
            .options(selectinload(Appointment.slot))
        )
        appointment = result.scalar_one_or_none()
        if not appointment:
            return False
        appointment.status = AppointmentStatus.cancelled
        # Освобождаем слот
        if appointment.slot:
            appointment.slot.is_free = True
            appointment.slot.temp_hold_until = None
        await session.commit()
        return True


async def cancel_appointment_by_client(appointment_id: int) -> bool:
    """
    Отменить запись клиентом.
    Слот освобождается и становится доступным для всех.
    """
    async with async_session_maker() as session:
        result = await session.execute(
            select(Appointment)
            .where(Appointment.id == appointment_id)
            .options(selectinload(Appointment.slot))
        )
        appointment = result.scalar_one_or_none()
        if not appointment:
            return False
        appointment.status = AppointmentStatus.cancelled
        if appointment.slot:
            appointment.slot.is_free = True
            appointment.slot.temp_hold_until = None
        await session.commit()
        return True


async def get_upcoming_appointments_for_reminder() -> list[Appointment]:
    from data.config import REMINDER_HOURS
    async with async_session_maker() as session:
        now_msk = _now_msk()
        remind_time = now_msk + timedelta(hours=REMINDER_HOURS)
        result = await session.execute(
            select(Appointment)
            .join(Slot)
            .where(
                and_(
                    Slot.start_time >= now_msk,
                    Slot.start_time <= remind_time,
                    Appointment.reminder_sent == False,
                    Appointment.status == AppointmentStatus.confirmed,
                )
            )
            .options(
                selectinload(Appointment.client),
                selectinload(Appointment.master).selectinload(Master.user),
                selectinload(Appointment.service),
                selectinload(Appointment.slot),
            )
        )
        return result.scalars().all()


async def mark_reminder_sent(appointment_id: int):
    async with async_session_maker() as session:
        await session.execute(
            update(Appointment)
            .where(Appointment.id == appointment_id)
            .values(reminder_sent=True)
        )
        await session.commit()


# ─── PORTFOLIO ────────────────────────────────────────────────────────────────

async def get_master_portfolio(master_id: int) -> list[Portfolio]:
    async with async_session_maker() as session:
        result = await session.execute(
            select(Portfolio)
            .where(Portfolio.master_id == master_id)
            .order_by(Portfolio.created_at.desc())
        )
        return result.scalars().all()


async def add_portfolio_photo(master_id: int, photo_file_id: str, caption: str | None = None):
    async with async_session_maker() as session:
        photo = Portfolio(master_id=master_id, photo_file_id=photo_file_id, caption=caption)
        session.add(photo)
        await session.commit()



# ─── PORTFOLIO MANAGEMENT ─────────────────────────────────────────────────────

async def delete_portfolio_photo(photo_id: int, master_id: int) -> bool:
    """Удаляет фото портфолио. Проверяет что фото принадлежит этому мастеру."""
    async with async_session_maker() as session:
        result = await session.execute(
            select(Portfolio).where(Portfolio.id == photo_id, Portfolio.master_id == master_id)
        )
        photo = result.scalar_one_or_none()
        if not photo:
            return False
        await session.delete(photo)
        await session.commit()
        return True


# ─── ADMIN MANAGEMENT ────────────────────────────────────────────────────────

async def get_all_admins() -> list[User]:
    """Все пользователи с ролью admin."""
    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.role == UserRole.admin)
        )
        return result.scalars().all()


async def set_admin(tg_id: int, is_admin: bool) -> bool:
    """Назначить или снять роль администратора."""
    async with async_session_maker() as session:
        result = await session.execute(select(User).where(User.tg_id == tg_id))
        user = result.scalar_one_or_none()
        if not user:
            return False
        user.role = UserRole.admin if is_admin else UserRole.client
        await session.commit()
        return True


async def get_all_masters_users() -> list[User]:
    """Все пользователи с ролью master — для рассылки по мастерам."""
    async with async_session_maker() as session:
        result = await session.execute(
            select(User).where(User.role == UserRole.master, User.is_banned == False)
        )
        return result.scalars().all()


async def get_stats() -> dict:
    """Статистика для дашборда админа."""
    async with async_session_maker() as session:
        from sqlalchemy import func
        masters_count = (await session.execute(
            select(func.count()).select_from(Master).where(Master.is_active == True)
        )).scalar()
        services_count = (await session.execute(
            select(func.count()).select_from(Service).where(Service.is_active == True)
        )).scalar()
        slots_free = (await session.execute(
            select(func.count()).select_from(Slot).where(Slot.is_free == True)
        )).scalar()
        slots_total = (await session.execute(
            select(func.count()).select_from(Slot)
        )).scalar()
        pending = (await session.execute(
            select(func.count()).select_from(Appointment)
            .where(Appointment.status == AppointmentStatus.pending)
        )).scalar()
        confirmed = (await session.execute(
            select(func.count()).select_from(Appointment)
            .where(Appointment.status == AppointmentStatus.confirmed)
        )).scalar()
        return {
            "masters": masters_count,
            "services": services_count,
            "slots_free": slots_free,
            "slots_total": slots_total,
            "pending": pending,
            "confirmed": confirmed,
        }
