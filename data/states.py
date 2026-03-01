from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    choosing_service = State()
    choosing_master = State()
    choosing_slot = State()
    waiting_contact = State()
    confirming = State()


class AdminStates(StatesGroup):
    # Управление мастерами
    adding_master_spec = State()
    adding_master_user_id = State()

    # Управление слотами
    choosing_master_for_slot = State()
    choosing_service_for_slot = State()
    entering_slot_date = State()
    entering_slot_time = State()

    # Удаление слота (выбор мастера -> выбор слота)
    deleting_slot_choose_master = State()

    # Управление услугами
    adding_service_name = State()
    adding_service_price = State()
    adding_service_duration = State()

    # Рассылка
    mailing_text = State()
    mailing_confirm = State()

    # Отмена записи с причиной
    cancel_reason = State()


class MasterStates(StatesGroup):
    entering_cancel_reason = State()


class RegistrationStates(StatesGroup):
    waiting_first_name = State()
    waiting_last_name = State()


class MasterPortfolioStates(StatesGroup):
    waiting_photo = State()
    waiting_caption = State()


class AdminManageStates(StatesGroup):
    adding_admin_id = State()


class MailingTargetStates(StatesGroup):
    choosing_target = State()
    entering_text = State()
    confirming = State()
