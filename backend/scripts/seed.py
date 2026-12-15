"""Idempotent seed script for Exser P0 demo data."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import models  # noqa: F401
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.applications.models import Application, ApplicationStatus
from app.modules.categories.models import Category
from app.modules.companies.models import Company
from app.modules.orders.models import Order, OrderStatus
from app.modules.reports.models import Report, ReportStatus, ReportTargetType
from app.modules.reviews.models import Review
from app.modules.services.models import Service
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import Profile, User, UserRole

DEMO_PASSWORD = "Password123!"

CATEGORIES_DATA = [
    ("plumbing", "Сантехника", "Установка и ремонт смесителей, труб, сантехники"),
    ("cleaning", "Клининг", "Поддерживающая и генеральная уборка квартир и офисов"),
    ("pet-walking", "Выгул животных", "Прогулки с собаками, уход и присмотр за питомцами"),
    ("courier", "Курьерские услуги", "Доставка документов, продуктов и поручений по району"),
    ("appliance-repair", "Ремонт техники", "Диагностика и ремонт бытовой техники на дому"),
    ("plant-care", "Уход за растениями", "Полив, пересадка и уход за комнатными растениями"),
    ("it-help", "Компьютерная помощь", "Настройка Wi-Fi, ПК, принтеров и программ"),
    ("errands", "Бытовые поручения", "Мелкий ремонт по дому, сборка мебели, помощь в быту"),
]

USERS_DATA = [
    # 4 fixed test accounts
    {
        "email": "admin@exser.local",
        "role": UserRole.ADMIN,
        "is_verified": True,
        "full_name": "Администратор Exser",
        "bio": "Модерация и поддержка платформы Exser.",
        "district": "Центральный",
        "skills": ["модерация"],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.7558,
        "lon": 37.6173,
    },
    {
        "email": "customer@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Мария Соколова",
        "bio": "Ищу надёжных специалистов рядом с домом.",
        "district": "Центральный",
        "skills": [],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.7580,
        "lon": 37.6150,
    },
    {
        "email": "provider@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Алексей Громов",
        "bio": "Частный мастер с опытом 8 лет: сантехника и мелкий бытовой ремонт.",
        "district": "Центральный",
        "skills": ["сантехника", "сборка мебели", "мелкий ремонт"],
        "is_provider": True,
        "rating": 4.9,
        "reviews_count": 18,
        "lat": 55.7565,
        "lon": 37.6210,
    },
    {
        "email": "company@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Дмитрий Волков",
        "bio": "Руководитель сервисной компании Чистый Дом Про.",
        "district": "Северный",
        "skills": ["клининг", "управление"],
        "is_provider": False,
        "rating": 4.8,
        "reviews_count": 9,
        "lat": 55.8100,
        "lon": 37.5900,
    },
    # Additional users (14 more -> total 18 users)
    {
        "email": "elena.morozova@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Елена Морозова",
        "bio": "Профессиональная уборка квартир, эко-средства, пунктуальность.",
        "district": "Западный",
        "skills": ["клининг", "глажка", "мытьё окон"],
        "is_provider": True,
        "rating": 4.8,
        "reviews_count": 14,
        "lat": 55.7400,
        "lon": 37.5100,
    },
    {
        "email": "sergey.kuznetsov@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Сергей Кузнецов",
        "bio": "Ремонт стиральных машин, холодильников и мелкой бытовой техники.",
        "district": "Южный",
        "skills": ["ремонт техники", "диагностика", "электрика"],
        "is_provider": True,
        "rating": 4.7,
        "reviews_count": 11,
        "lat": 55.6600,
        "lon": 37.6200,
    },
    {
        "email": "anna.belova@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Анна Белова",
        "bio": "Люблю собак и кошек, выгул в любое время дня с фотоотчётом.",
        "district": "Центральный",
        "skills": ["выгул собак", "зооняня", "уход за питомцами"],
        "is_provider": True,
        "rating": 5.0,
        "reviews_count": 22,
        "lat": 55.7610,
        "lon": 37.6050,
    },
    {
        "email": "ivan.orlov@exser.local",
        "role": UserRole.USER,
        "is_verified": False,
        "full_name": "Иван Орлов",
        "bio": "Пеший и велокурьер по центральным и восточным районам.",
        "district": "Восточный",
        "skills": ["курьер", "доставка продуктов", "поручения"],
        "is_provider": True,
        "rating": 4.5,
        "reviews_count": 7,
        "lat": 55.7800,
        "lon": 37.7300,
    },
    {
        "email": "olga.lebedeva@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Ольга Лебедева",
        "bio": "Флорист и специалист по уходу за комнатными и садовыми растениями.",
        "district": "Западный",
        "skills": ["уход за растениями", "пересадка", "полив на время отпуска"],
        "is_provider": True,
        "rating": 4.9,
        "reviews_count": 10,
        "lat": 55.7350,
        "lon": 37.5200,
    },
    {
        "email": "maxim.petrov@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Максим Петров",
        "bio": "Системный администратор: помощь с ПК, ноутбуками, Wi-Fi и Smart TV.",
        "district": "Северный",
        "skills": ["компьютерная помощь", "настройка Wi-Fi", "установка ПО"],
        "is_provider": True,
        "rating": 4.85,
        "reviews_count": 16,
        "lat": 55.8200,
        "lon": 37.5800,
    },
    {
        "email": "natalia.zaitseva@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Наталья Зайцева",
        "bio": "Владелица студии ухода за питомцами Лапа рядом.",
        "district": "Центральный",
        "skills": ["выгул животных"],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.7520,
        "lon": 37.6250,
    },
    {
        "email": "viktor.sokolov@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Виктор Соколов",
        "bio": "Основатель службы Мастер на час Экспресс.",
        "district": "Южный",
        "skills": ["сантехника", "ремонт"],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.6700,
        "lon": 37.6100,
    },
    {
        "email": "pavel.frolov@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Павел Фролов",
        "bio": "Основатель IT-сервиса Цифровой Помощник.",
        "district": "Западный",
        "skills": ["IT-поддержка"],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.7450,
        "lon": 37.5300,
    },
    {
        "email": "irina.popova@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Ирина Попова",
        "bio": "Руководитель ботанической студии Зелёный Уголок.",
        "district": "Восточный",
        "skills": ["растения"],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.7750,
        "lon": 37.7100,
    },
    {
        "email": "kirill.novikov@exser.local",
        "role": UserRole.USER,
        "is_verified": False,
        "full_name": "Кирилл Новиков",
        "bio": "Мастер по сборке мебели и установке карнизов, полок, замков.",
        "district": "Восточный",
        "skills": ["сборка мебели", "бытовые поручения", "ремонт"],
        "is_provider": True,
        "rating": 4.4,
        "reviews_count": 6,
        "lat": 55.7850,
        "lon": 37.7400,
    },
    {
        "email": "svetlana.romanova@exser.local",
        "role": UserRole.USER,
        "is_verified": False,
        "full_name": "Светлана Романова",
        "bio": "Заказчик бытовых услуг.",
        "district": "Северный",
        "skills": [],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.8150,
        "lon": 37.6000,
    },
    {
        "email": "artem.egorov@exser.local",
        "role": UserRole.USER,
        "is_verified": False,
        "full_name": "Артём Егоров",
        "bio": "Заказчик услуг по ремонту и доставке.",
        "district": "Южный",
        "skills": [],
        "is_provider": False,
        "rating": 0.0,
        "reviews_count": 0,
        "lat": 55.6650,
        "lon": 37.6300,
    },
    {
        "email": "daria.karpova@exser.local",
        "role": UserRole.USER,
        "is_verified": True,
        "full_name": "Дарья Карпова",
        "bio": "Помощь по дому, закупка продуктов, сопровождение поручений.",
        "district": "Южный",
        "skills": ["бытовые поручения", "курьер", "клининг"],
        "is_provider": True,
        "rating": 4.6,
        "reviews_count": 8,
        "lat": 55.6720,
        "lon": 37.6250,
    },
]

COMPANIES_DATA = [
    {
        "owner_email": "company@exser.local",
        "name": "Чистый Дом Про",
        "description": (
            "Сервисная клининговая компания: генеральная уборка, химчистка и мытьё окон."
        ),
        "district": "Северный",
        "inn_or_requisites": "ИНН 7701234567",
        "is_verified": True,
        "rating": 4.9,
        "reviews_count": 34,
    },
    {
        "owner_email": "viktor.sokolov@exser.local",
        "name": "Мастер на час Экспресс",
        "description": "Срочный выезд сантехников, электриков и мастеров бытового ремонта.",
        "district": "Южный",
        "inn_or_requisites": "ИНН 7702345678",
        "is_verified": True,
        "rating": 4.7,
        "reviews_count": 27,
    },
    {
        "owner_email": "natalia.zaitseva@exser.local",
        "name": "Лапа Рядом",
        "description": "Сертифицированные догситтеры и выгульщики с GPS-трекингом прогулок.",
        "district": "Центральный",
        "inn_or_requisites": "ИНН 7703456789",
        "is_verified": True,
        "rating": 4.95,
        "reviews_count": 41,
    },
    {
        "owner_email": "pavel.frolov@exser.local",
        "name": "Цифровой Помощник",
        "description": "Выездная компьютерная помощь и ремонт бытовой электроники с гарантией.",
        "district": "Западный",
        "inn_or_requisites": "ИНН 7704567890",
        "is_verified": True,
        "rating": 4.6,
        "reviews_count": 19,
    },
    {
        "owner_email": "irina.popova@exser.local",
        "name": "Зелёный Уголок",
        "description": "Профессиональный уход за комнатными растениями, озеленение и фитосервис.",
        "district": "Восточный",
        "inn_or_requisites": "ИНН 7705678901",
        "is_verified": False,
        "rating": 4.8,
        "reviews_count": 12,
    },
]

# 30 realistic services across all 8 categories (18 private + 12 company)
SERVICES_DATA = [
    # Сантехника (4)
    (
        "plumbing",
        "user",
        "provider@exser.local",
        "Замена смесителя на кухне или в ванной",
        "Аккуратный демонтаж старого и установка нового смесителя с проверкой герметичности.",
        1500,
        2500,
        60,
        "Центральный",
        True,
    ),
    (
        "plumbing",
        "user",
        "provider@exser.local",
        "Устранение засора раковины и ванны",
        "Механическая и гидродинамическая прочистка сифонов и труб без повреждения сантехники.",
        1200,
        2200,
        45,
        "Центральный",
        True,
    ),
    (
        "plumbing",
        "company",
        "Мастер на час Экспресс",
        "Срочный выезд сантехника 24/7",
        "Устранение протечек, замена гибкой подводки, ремонт бачка унитаза с гарантией.",
        2500,
        5000,
        90,
        "Южный",
        True,
    ),
    (
        "plumbing",
        "company",
        "Мастер на час Экспресс",
        "Установка и подключение посудомоечной машины",
        "Подключение к водопроводу и канализации, проверка на протечки и тестовый запуск.",
        3200,
        4500,
        120,
        "Южный",
        True,
    ),
    # Клининг (4)
    (
        "cleaning",
        "user",
        "elena.morozova@exser.local",
        "Поддерживающая уборка 1–2 комнатной квартиры",
        "Влажная уборка, пылесос, санузел, кухня и вынос мусора. Эко-средства включены.",
        2200,
        3200,
        180,
        "Западный",
        True,
    ),
    (
        "cleaning",
        "user",
        "elena.morozova@exser.local",
        "Мытьё окон и балконов",
        "Двусторонняя мойка стёкол, рам, подоконников и откосов без разводов.",
        1800,
        3500,
        120,
        "Западный",
        True,
    ),
    (
        "cleaning",
        "company",
        "Чистый Дом Про",
        "Генеральная уборка квартиры под ключ",
        (
            "Бригада из двух клинеров, профессиональная химия и парогенератор, "
            "уборка труднодоступных мест."
        ),
        5500,
        9000,
        300,
        "Северный",
        True,
    ),
    (
        "cleaning",
        "company",
        "Чистый Дом Про",
        "Уборка после ремонта",
        "Удаление строительной пыли, следов краски и затирки, мойка всех поверхностей.",
        7500,
        12000,
        360,
        "Северный",
        True,
    ),
    # Выгул животных (4)
    (
        "pet-walking",
        "user",
        "anna.belova@exser.local",
        "Индивидуальный выгул собаки 60 минут",
        "Спокойная или активная прогулка в парке, мытьё лап и фотоотчёт после возвращения.",
        700,
        1000,
        60,
        "Центральный",
        True,
    ),
    (
        "pet-walking",
        "user",
        "anna.belova@exser.local",
        "Визит зооняни к кошке на время отпуска",
        "Кормление, свежая вода, уборка лотка, игры и ежедневный видеоотчёт.",
        800,
        1200,
        45,
        "Центральный",
        True,
    ),
    (
        "pet-walking",
        "company",
        "Лапа Рядом",
        "Регулярный выгул собак с GPS-треком",
        "Закреплённый выгульщик, страхование прогулки и отчёт маршрута в приложении.",
        950,
        1400,
        60,
        "Центральный",
        True,
    ),
    (
        "pet-walking",
        "company",
        "Лапа Рядом",
        "Дневной присмотр за щенком на дому",
        "Присмотр за питомцем у вас дома, кормление по графику и базовые игры.",
        2000,
        3000,
        240,
        "Центральный",
        False,
    ),
    # Курьерские услуги (4)
    (
        "courier",
        "user",
        "ivan.orlov@exser.local",
        "Срочная доставка документов по району",
        "Быстрая передача договоров и посылок из рук в руки в течение 1–2 часов.",
        500,
        900,
        60,
        "Восточный",
        True,
    ),
    (
        "courier",
        "user",
        "ivan.orlov@exser.local",
        "Закупка и доставка продуктов из супермаркета",
        "Покупка по вашему списку с проверкой сроков годности и фото чека.",
        600,
        1100,
        75,
        "Восточный",
        True,
    ),
    (
        "courier",
        "user",
        "daria.karpova@exser.local",
        "Доставка лекарств из аптеки и мелкие поручения",
        "Помощь пожилым и занятым жителям: аптека, почта, пункт выдачи заказов.",
        550,
        850,
        60,
        "Южный",
        True,
    ),
    (
        "courier",
        "company",
        "Чистый Дом Про",
        "Курьерская доставка вещей в химчистку и обратно",
        "Заберём текстиль, шторы или пледы, передадим в химчистку и вернём чистыми.",
        900,
        1500,
        90,
        "Северный",
        True,
    ),
    # Ремонт техники (4)
    (
        "appliance-repair",
        "user",
        "sergey.kuznetsov@exser.local",
        "Ремонт стиральной машины на дому",
        "Замена насоса, ТЭНа, подшипников и устранение ошибок слива в день обращения.",
        2000,
        4800,
        90,
        "Южный",
        True,
    ),
    (
        "appliance-repair",
        "user",
        "sergey.kuznetsov@exser.local",
        "Диагностика и ремонт холодильника",
        "Заправка фреоном, замена термостата, ремонт уплотнителей и электроники.",
        2500,
        6000,
        120,
        "Южный",
        True,
    ),
    (
        "appliance-repair",
        "company",
        "Цифровой Помощник",
        "Ремонт кофемашин и мелкой кухонной техники",
        "Декальцинация, замена уплотнителей и ремонт электроники с гарантией 6 месяцев.",
        2400,
        5200,
        90,
        "Западный",
        True,
    ),
    (
        "appliance-repair",
        "company",
        "Мастер на час Экспресс",
        "Ремонт духовых шкафов и варочных панелей",
        "Замена конфорок, переключателей, термодатчиков и безопасное подключение.",
        2800,
        5500,
        100,
        "Южный",
        True,
    ),
    # Уход за растениями (3)
    (
        "plant-care",
        "user",
        "olga.lebedeva@exser.local",
        "Пересадка и лечение комнатных растений",
        "Подбор грунта, дренажа и горшка, обрезка и обработка от вредителей.",
        1200,
        2500,
        90,
        "Западный",
        True,
    ),
    (
        "plant-care",
        "user",
        "olga.lebedeva@exser.local",
        "Полив растений на время вашего отпуска",
        "Регулярные визиты по графику, опрыскивание, уход за листьями и фотоотчёт.",
        900,
        1500,
        45,
        "Западный",
        True,
    ),
    (
        "plant-care",
        "company",
        "Зелёный Уголок",
        "Комплексный уход за домашней оранжереей",
        "Сезонная подкормка, пересадка крупномеров, диагностика освещённости и влажности.",
        3000,
        6000,
        150,
        "Восточный",
        True,
    ),
    # Компьютерная помощь (4)
    (
        "it-help",
        "user",
        "maxim.petrov@exser.local",
        "Настройка Wi-Fi роутера и домашней сети",
        "Подбор оптимального канала, настройка безопасности, подключение Smart TV и принтера.",
        1300,
        2200,
        60,
        "Северный",
        True,
    ),
    (
        "it-help",
        "user",
        "maxim.petrov@exser.local",
        "Ускорение ноутбука и чистка от пыли",
        "Замена термопасты, чистка системы охлаждения, оптимизация загрузки ОС.",
        2000,
        3500,
        90,
        "Северный",
        True,
    ),
    (
        "it-help",
        "company",
        "Цифровой Помощник",
        "Установка и настройка ОС и офисных программ",
        "Лицензионная установка, перенос данных, настройка резервного копирования.",
        1900,
        3800,
        90,
        "Западный",
        True,
    ),
    (
        "it-help",
        "company",
        "Цифровой Помощник",
        "Помощь с настройкой смартфона и Госуслуг",
        "Бережная и понятная помощь для пользователей любого возраста, обучение базовым функциям.",
        1000,
        1800,
        60,
        "Западный",
        True,
    ),
    # Бытовые поручения (3)
    (
        "errands",
        "user",
        "kirill.novikov@exser.local",
        "Сборка корпусной мебели (шкафы, комоды, столы)",
        "Сборка мебели IKEA, Hoff и других производителей со своим профессиональным инструментом.",
        1800,
        4000,
        120,
        "Восточный",
        True,
    ),
    (
        "errands",
        "user",
        "provider@exser.local",
        "Навеска полок, карнизов, зеркал и ТВ-кронштейнов",
        "Точный монтаж по уровню на бетон, кирпич и гипсокартон.",
        1400,
        2800,
        60,
        "Центральный",
        True,
    ),
    (
        "errands",
        "user",
        "daria.karpova@exser.local",
        "Помощь в организации хранения и разборе гардероба",
        "Аккуратная систематизация вещей, подготовка к переезду или сезонному хранению.",
        1600,
        3000,
        150,
        "Южный",
        False,
    ),
]


def seed_database(db: Session) -> dict[str, int]:
    password_hash = hash_password(DEMO_PASSWORD)

    # 1. Categories
    categories_by_slug: dict[str, Category] = {}
    for slug, name, description in CATEGORIES_DATA:
        cat = db.scalar(select(Category).where(Category.slug == slug))
        if cat is None:
            cat = Category(slug=slug, name=name, description=description)
            db.add(cat)
            db.flush()
        categories_by_slug[slug] = cat

    # 2. Users + Profiles
    users_by_email: dict[str, User] = {}
    for item in USERS_DATA:
        user = db.scalar(select(User).where(User.email == item["email"]))
        if user is None:
            user = User(
                email=item["email"],
                hashed_password=password_hash,
                role=item["role"],
                is_active=True,
                is_verified=item["is_verified"],
            )
            profile = Profile(
                user=user,
                full_name=item["full_name"],
                bio=item["bio"],
                district=item["district"],
                skills=item["skills"],
                is_provider=item["is_provider"],
                is_available=True,
                rating=item["rating"],
                reviews_count=item["reviews_count"],
                latitude=item["lat"],
                longitude=item["lon"],
            )
            db.add(user)
            db.add(profile)
            db.flush()
        users_by_email[item["email"]] = user

    # 3. Companies
    companies_by_name: dict[str, Company] = {}
    for item in COMPANIES_DATA:
        owner = users_by_email[item["owner_email"]]
        company = db.scalar(
            select(Company).where(
                Company.owner_id == owner.id,
                Company.name == item["name"],
            )
        )
        if company is None:
            company = Company(
                owner_id=owner.id,
                name=item["name"],
                description=item["description"],
                district=item["district"],
                inn_or_requisites=item["inn_or_requisites"],
                is_verified=item["is_verified"],
                rating=item["rating"],
                reviews_count=item["reviews_count"],
            )
            db.add(company)
            db.flush()
        companies_by_name[item["name"]] = company

    # Approximate district centers for the fictional demo services.
    district_points = {
        "Центральный": (55.75, 37.62), "Северный": (55.84, 37.53),
        "Южный": (55.62, 37.66), "Восточный": (55.79, 37.78), "Западный": (55.71, 37.45),
    }

    # 4. Services
    for (
        cat_slug,
        owner_type,
        owner_key,
        title,
        description,
        price_min,
        price_max,
        duration_minutes,
        district,
        is_available,
    ) in SERVICES_DATA:
        category = categories_by_slug[cat_slug]
        latitude, longitude = district_points[district]
        if owner_type == "user":
            provider_user = users_by_email[owner_key]
            existing = db.scalar(
                select(Service).where(
                    Service.provider_user_id == provider_user.id,
                    Service.title == title,
                )
            )
            if existing is None:
                db.add(
                    Service(
                        category_id=category.id,
                        provider_user_id=provider_user.id,
                        company_id=None,
                        title=title,
                        description=description,
                        price_min=price_min,
                        price_max=price_max,
                        duration_minutes=duration_minutes,
                        district=district,
                        latitude=latitude,
                        longitude=longitude,
                        is_available=is_available,
                    )
                )
        else:
            company = companies_by_name[owner_key]
            existing = db.scalar(
                select(Service).where(
                    Service.company_id == company.id,
                    Service.title == title,
                )
            )
            if existing is None:
                db.add(
                    Service(
                        category_id=category.id,
                        provider_user_id=None,
                        company_id=company.id,
                        title=title,
                        description=description,
                        price_min=price_min,
                        price_max=price_max,
                        duration_minutes=duration_minutes,
                        district=district,
                        latitude=latitude,
                        longitude=longitude,
                        is_available=is_available,
                    )
                )

        if existing is not None and existing.latitude is None and existing.longitude is None:
            existing.latitude = latitude
            existing.longitude = longitude

    db.flush()

    now = datetime.now(UTC)

    # 5. Tasks (16 tasks across categories and districts)
    tasks_data = [
        ("customer@exser.local", "plumbing", "Починить подтекающий кран на кухне",
         "Капает смеситель на кухне, нужен мастер с прокладками и ключами.",
         2000, "Центральный", TaskStatus.OPEN),
        ("customer@exser.local", "cleaning", "Уборка двухкомнатной квартиры перед выходными",
         "Нужна качественная поддерживающая уборка 54 кв.м., санузел и кухня.",
         3200, "Центральный", TaskStatus.OPEN),
        ("customer@exser.local", "pet-walking", "Выгулять корги вечером в будни",
         "Ищу надёжного выгульщика на 45–60 минут в парке рядом с домом.",
         900, "Центральный", TaskStatus.OPEN),
        ("svetlana.romanova@exser.local", "it-help", "Настроить новый Wi-Fi роутер и принтер",
         "Нужно подключить двухдиапазонный роутер и сетевой принтер к двум ноутбукам.",
         1800, "Северный", TaskStatus.OPEN),
        ("svetlana.romanova@exser.local", "cleaning", "Помыть 4 окна и застеклённый балкон",
         "Этаж 6, стандартные пластиковые окна, желательно со своим инвентарём.",
         3000, "Северный", TaskStatus.OPEN),
        ("artem.egorov@exser.local", "appliance-repair", "Стиральная машина не сливает воду",
         "Выдаёт ошибку слива в конце цикла, модель Bosch, нужен выезд и диагностика.",
         3500, "Южный", TaskStatus.OPEN),
        ("artem.egorov@exser.local", "courier", "Забрать документы и доставить в офис",
         "Нужно забрать конверт в Южном районе и передать на ресепшн в Центре.",
         800, "Южный", TaskStatus.OPEN),
        ("customer@exser.local", "plant-care", "Пересадить 5 комнатных растений",
         "Фикус, монстера и три орхидеи. Горшки куплены, нужен свежий грунт.",
         2200, "Центральный", TaskStatus.OPEN),
        ("svetlana.romanova@exser.local", "errands", "Собрать шкаф-купе и комод",
         "Мебель в коробках, схема сборки есть, нужен шуруповёрт.",
         3800, "Северный", TaskStatus.OPEN),
        ("artem.egorov@exser.local", "plumbing", "Установить фильтр питьевой воды под мойку",
         "Комплект фильтра уже куплен, нужно аккуратно врезать отдельный краник.",
         2400, "Южный", TaskStatus.OPEN),
        ("customer@exser.local", "it-help", "Почистить ноутбук от пыли и ускорить работу",
         "Ноутбук сильно греется при видеозвонках, нужна профилактика.",
         2500, "Западный", TaskStatus.OPEN),
        ("svetlana.romanova@exser.local", "pet-walking", "Присмотреть за кошкой на 3 дня",
         "Приходить раз в день: покормить, поменять воду и почистить лоток.",
         2400, "Северный", TaskStatus.OPEN),
        ("artem.egorov@exser.local", "errands", "Повесить 3 полки и зеркало в прихожей",
         "Стены бетонные, нужен перфоратор и дюбели.",
         2000, "Восточный", TaskStatus.OPEN),
        ("customer@exser.local", "courier", "Купить продукты по списку для бабушки",
         "Список из 12 позиций в ближайшем супермаркете, подъём на 4 этаж.",
         700, "Центральный", TaskStatus.OPEN),
        ("svetlana.romanova@exser.local", "plant-care", "Полив цветов на время командировки",
         "Два визита за неделю, 10 комнатных растений.",
         1600, "Западный", TaskStatus.ASSIGNED),
        ("artem.egorov@exser.local", "plumbing", "Замена гибкой подводки в ванной",
         "Старый шланг подтекает, нужно заменить на новый армированный.",
         1800, "Южный", TaskStatus.COMPLETED),
    ]

    tasks_by_title: dict[str, Task] = {}
    for idx, (cust_email, cat_slug, title, desc, budget, district, status_val) in enumerate(
        tasks_data
    ):
        customer = users_by_email[cust_email]
        existing_task = db.scalar(
            select(Task).where(Task.customer_id == customer.id, Task.title == title)
        )
        if existing_task is None:
            existing_task = Task(
                customer_id=customer.id,
                category_id=categories_by_slug[cat_slug].id,
                title=title,
                description=desc,
                budget=budget,
                district=district,
                scheduled_date=now + timedelta(days=(idx % 7) + 1),
                status=status_val,
            )
            db.add(existing_task)
            db.flush()
        tasks_by_title[title] = existing_task

    # 6. Applications on first few open tasks
    applications_data = [
        ("Починить подтекающий кран на кухне", "user", "provider@exser.local",
         1800, "Готов приехать сегодня вечером, все прокладки и ключи с собой.",
         ApplicationStatus.PENDING),
        ("Починить подтекающий кран на кухне", "company", "Мастер на час Экспресс",
         2200, "Выезд мастера в течение 2 часов, гарантия на работы 1 год.",
         ApplicationStatus.PENDING),
        ("Уборка двухкомнатной квартиры перед выходными", "company", "Чистый Дом Про",
         3100, "Приедем со своими эко-средствами и парогенератором.",
         ApplicationStatus.PENDING),
        ("Уборка двухкомнатной квартиры перед выходными", "user", "elena.morozova@exser.local",
         2900, "Свободна в пятницу утром, опыт уборки более 5 лет.",
         ApplicationStatus.PENDING),
        ("Выгулять корги вечером в будни", "user", "anna.belova@exser.local",
         850, "Обожаю корги! Буду присылать фото с прогулки.",
         ApplicationStatus.PENDING),
    ]

    for task_title, app_type, app_key, price, msg, app_status in applications_data:
        task = tasks_by_title[task_title]
        if app_type == "user":
            applicant = users_by_email[app_key]
            existing_app = db.scalar(
                select(Application).where(
                    Application.task_id == task.id,
                    Application.applicant_user_id == applicant.id,
                )
            )
            if existing_app is None:
                db.add(
                    Application(
                        task_id=task.id,
                        applicant_user_id=applicant.id,
                        company_id=None,
                        proposed_price=price,
                        message=msg,
                        status=app_status,
                    )
                )
        else:
            comp = companies_by_name[app_key]
            existing_app = db.scalar(
                select(Application).where(
                    Application.task_id == task.id,
                    Application.company_id == comp.id,
                )
            )
            if existing_app is None:
                db.add(
                    Application(
                        task_id=task.id,
                        applicant_user_id=None,
                        company_id=comp.id,
                        proposed_price=price,
                        message=msg,
                        status=app_status,
                    )
                )

    # 7. Orders in diverse statuses (7 orders)
    orders_data = [
        ("customer@exser.local", "user", "provider@exser.local",
         "Замена смесителя на кухне", "Прямой заказ на замену смесителя.",
         1800, OrderStatus.CREATED),
        ("customer@exser.local", "company", "Чистый Дом Про",
         "Генеральная уборка квартиры", "Уборка 2-комнатной квартиры под ключ.",
         5500, OrderStatus.CONFIRMED),
        ("svetlana.romanova@exser.local", "user", "maxim.petrov@exser.local",
         "Настройка домашнего Wi-Fi", "Оптимизация роутера и подключение Smart TV.",
         1500, OrderStatus.IN_PROGRESS),
        ("customer@exser.local", "user", "provider@exser.local",
         "Устранение засора в ванной", "Прочистка сифона и проверка герметичности.",
         1400, OrderStatus.COMPLETED),
        ("customer@exser.local", "company", "Чистый Дом Про",
         "Мытьё окон и балкона", "Двусторонняя мойка всех стёкол.",
         3200, OrderStatus.COMPLETED),
        ("artem.egorov@exser.local", "user", "anna.belova@exser.local",
         "Прогулка с собакой", "Отменённый заказ по просьбе заказчика.",
         800, OrderStatus.CANCELLED),
        ("artem.egorov@exser.local", "user", "sergey.kuznetsov@exser.local",
         "Диагностика холодильника", "Спор по стоимости дополнительных деталей.",
         3000, OrderStatus.DISPUTED),
    ]

    orders_by_title: dict[str, Order] = {}
    for idx, (cust_email, prov_type, prov_key, title, desc, price, status_val) in enumerate(
        orders_data
    ):
        customer = users_by_email[cust_email]
        existing_order = db.scalar(
            select(Order).where(Order.customer_id == customer.id, Order.title == title)
        )
        if existing_order is None:
            existing_order = Order(
                customer_id=customer.id,
                provider_user_id=users_by_email[prov_key].id if prov_type == "user" else None,
                company_id=companies_by_name[prov_key].id if prov_type == "company" else None,
                service_id=None,
                task_id=None,
                title=title,
                description=desc,
                price=price,
                scheduled_at=now + timedelta(days=idx - 2),
                status=status_val,
            )
            db.add(existing_order)
            db.flush()
        orders_by_title[title] = existing_order

    # 8. Reviews on COMPLETED orders
    reviews_data = [
        ("Устранение засора в ванной", "customer@exser.local", "user", "provider@exser.local",
         5, "Алексей приехал вовремя, всё сделал быстро и аккуратно. Рекомендую!"),
        ("Мытьё окон и балкона", "customer@exser.local", "company", "Чистый Дом Про",
         5, "Окна идеально чистые, бригада вежливая и пунктуальная."),
    ]
    for order_title, author_email, target_type, target_key, rating, comment in reviews_data:
        order = orders_by_title[order_title]
        author = users_by_email[author_email]
        existing_rev = db.scalar(
            select(Review).where(Review.order_id == order.id, Review.author_id == author.id)
        )
        if existing_rev is None:
            db.add(
                Review(
                    order_id=order.id,
                    author_id=author.id,
                    target_user_id=(
                        users_by_email[target_key].id if target_type == "user" else None
                    ),
                    target_company_id=(
                        companies_by_name[target_key].id if target_type == "company" else None
                    ),
                    rating=rating,
                    comment=comment,
                )
            )

    # 9. Sample reports for admin moderation tab
    first_task = tasks_by_title["Починить подтекающий кран на кухне"]
    existing_report = db.scalar(
        select(Report).where(
            Report.target_type == ReportTargetType.TASK,
            Report.target_id == first_task.id,
            Report.reason == "Подозрение на дублирующееся объявление (демо-жалоба).",
        )
    )
    if existing_report is None:
        db.add(
            Report(
                reporter_id=users_by_email["provider@exser.local"].id,
                target_type=ReportTargetType.TASK,
                target_id=first_task.id,
                reason="Подозрение на дублирующееся объявление (демо-жалоба).",
                status=ReportStatus.OPEN,
            )
        )

    db.commit()

    return {
        "categories": db.query(Category).count(),
        "users": db.query(User).count(),
        "companies": db.query(Company).count(),
        "services": db.query(Service).count(),
        "tasks": db.query(Task).count(),
        "applications": db.query(Application).count(),
        "orders": db.query(Order).count(),
        "reviews": db.query(Review).count(),
        "reports": db.query(Report).count(),
    }


def main() -> None:
    if get_settings().PRODUCTION:
        raise RuntimeError("Демоданные запрещены в рабочем окружении")
    db = SessionLocal()
    try:
        counts = seed_database(db)
        print(f"Seed complete: {counts}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
