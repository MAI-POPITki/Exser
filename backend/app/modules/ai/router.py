from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.core.limits import rate_limit
from app.core.security import get_current_user
from app.modules.ai.assistant import HelpRequest, reply
from app.modules.ai.provider import AIProvider, get_ai_provider
from app.modules.ai.schemas import GenerateTaskRequest, GenerateTaskResponse
from app.modules.categories.models import Category
from app.modules.users.models import User

router = APIRouter(prefix="/ai", tags=["AI"], dependencies=[Depends(rate_limit)])


@router.post("/generate-task", response_model=GenerateTaskResponse)
def generate_task(
    payload: GenerateTaskRequest,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    ai_provider: AIProvider = Depends(get_ai_provider),
) -> GenerateTaskResponse:
    moderation = ai_provider.moderate_text(payload.prompt)
    if not moderation.is_safe:
        raise BadRequestError(
            "Текст запроса не прошёл проверку модерации",
            code="MODERATION_REJECTED",
        )

    draft = ai_provider.generate_task_draft(payload.prompt)
    category = db.scalar(select(Category).where(Category.slug == draft.category_slug))

    if not category and draft.provider != "mock":
        raise BadRequestError("Категория недоступна. Выберите её вручную.")
    return GenerateTaskResponse(
        title=draft.title,
        description=draft.description,
        category_slug=draft.category_slug,
        category_id=category.id if category is not None else None,
        estimated_budget=draft.estimated_budget,
        checklist=draft.checklist,
        provider=draft.provider,
    )


@router.post("/help")
def help_chat(payload: HelpRequest):
    return reply(payload)
