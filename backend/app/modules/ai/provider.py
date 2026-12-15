from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class TaskDraft:
    title: str
    description: str
    category_slug: str
    estimated_budget: int
    checklist: list[str] = field(default_factory=list)
    provider: str = "mock"


@dataclass
class ModerationResult:
    is_safe: bool
    flagged_reasons: list[str] = field(default_factory=list)


class AIProvider(ABC):
    """Abstract interface for AI task drafting and text moderation (P1 LLM ready)."""

    @abstractmethod
    def generate_task_draft(self, prompt: str) -> TaskDraft:
        raise NotImplementedError

    @abstractmethod
    def moderate_text(self, text: str) -> ModerationResult:
        raise NotImplementedError


_RULES: list[dict[str, object]] = [
    {
        "slug": "plumbing",
        "keywords": ["кран", "смесител", "труб", "протеч", "засор", "сантех", "унитаз", "раковин"],
        "title": "Сантехнические работы на дому",
        "budget": 2000,
        "checklist": [
            "Уточнить место протечки или неисправности",
            "Проверить доступ к перекрытию воды",
            "Сообщить, нужны ли расходники или комплектующие",
        ],
    },
    {
        "slug": "cleaning",
        "keywords": ["уборк", "клининг", "помыть", "окн", "квартир", "чистк", "пыл"],
        "title": "Уборка квартиры",
        "budget": 3000,
        "checklist": [
            "Указать площадь квартиры и количество комнат",
            "Уточнить наличие домашних животных",
            "Сообщить, нужны ли моющие средства исполнителя",
        ],
    },
    {
        "slug": "pet-walking",
        "keywords": ["собак", "выгул", "питом", "кошк", "щенк", "прогулк"],
        "title": "Выгул или присмотр за питомцем",
        "budget": 900,
        "checklist": [
            "Указать породу, возраст и характер питомца",
            "Уточнить желаемое время и длительность прогулки",
            "Сообщить особенности питания или поведения",
        ],
    },
    {
        "slug": "courier",
        "keywords": ["достав", "курьер", "забрат", "привез", "аптек", "продукт", "документ"],
        "title": "Курьерская доставка по району",
        "budget": 700,
        "checklist": [
            "Указать район отправления и район получения",
            "Уточнить примерный вес и габариты посылки",
            "Сообщить желаемый временной интервал",
        ],
    },
    {
        "slug": "appliance-repair",
        "keywords": ["стирал", "холодиль", "духовк", "посудомо", "техник", "кофемашин", "ремонт"],
        "title": "Диагностика и ремонт бытовой техники",
        "budget": 2800,
        "checklist": [
            "Указать марку и модель устройства",
            "Описать симптомы неисправности или код ошибки",
            "Уточнить возраст техники и удобное время визита",
        ],
    },
    {
        "slug": "plant-care",
        "keywords": ["растен", "цвет", "полив", "пересад", "горшк", "фикус", "орхид"],
        "title": "Уход за комнатными растениями",
        "budget": 1200,
        "checklist": [
            "Указать количество и виды растений",
            "Уточнить периодичность полива или необходимость пересадки",
            "Сообщить, есть ли грунт и удобрения дома",
        ],
    },
    {
        "slug": "it-help",
        "keywords": ["компьютер", "ноутбук", "wi-fi", "роутер", "принтер", "интернет", "смартфон"],
        "title": "Компьютерная помощь и настройка техники",
        "budget": 1800,
        "checklist": [
            "Указать тип устройства и операционную систему",
            "Описать задачу (настройка сети, ускорение, установка ПО)",
            "Уточнить, нужен ли выезд на дом",
        ],
    },
]

_FORBIDDEN_PATTERNS = [
    "мошеннич",
    "наркотик",
    "взлом",
    "подделк",
    "нелегальн",
]


class MockAIProvider(AIProvider):
    """Deterministic keyword-based AI provider for P0 without external LLM dependencies."""

    def generate_task_draft(self, prompt: str) -> TaskDraft:
        cleaned = prompt.strip()
        lower = cleaned.lower()

        matched_rule: dict[str, object] | None = None
        for rule in _RULES:
            keywords = rule["keywords"]
            assert isinstance(keywords, list)
            if any(kw in lower for kw in keywords):
                matched_rule = rule
                break

        if matched_rule is None:
            slug = "errands"
            title = "Бытовое поручение по дому"
            budget = 1500
            checklist = [
                "Описать объём работ и ожидаемый результат",
                "Уточнить наличие необходимых инструментов",
                "Указать удобный день и временной интервал",
            ]
        else:
            slug = str(matched_rule["slug"])
            title = str(matched_rule["title"])
            budget = int(matched_rule["budget"])  # type: ignore[arg-type]
            checklist = list(matched_rule["checklist"])  # type: ignore[arg-type]

        checklist_lines = "\n".join(f"- {item}" for item in checklist)
        description = (
            f"Запрос пользователя: {cleaned}\n\n"
            f"Рекомендуемые детали для уточнения:\n{checklist_lines}"
        )

        return TaskDraft(
            title=title,
            description=description,
            category_slug=slug,
            estimated_budget=budget,
            checklist=checklist,
            provider="mock",
        )

    def moderate_text(self, text: str) -> ModerationResult:
        lower = text.lower()
        reasons = [
            f"Обнаружен запрещённый фрагмент: {pattern}"
            for pattern in _FORBIDDEN_PATTERNS
            if pattern in lower
        ]
        return ModerationResult(is_safe=len(reasons) == 0, flagged_reasons=reasons)


def get_ai_provider() -> AIProvider:
    from app.core.config import get_settings

    if get_settings().AI_API_KEY:
        from app.modules.ai.remote import RemoteAI

        return RemoteAI()
    return MockAIProvider()
