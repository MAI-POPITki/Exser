import json
import logging
import math

import httpx
from sqlalchemy import delete, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.modules.ai.remote import post
from app.modules.marketplace.models import ServiceVector


def embed(value: str, query=False) -> str:
    if get_settings().EMBEDDING_MODEL == "local-e5":
        from app.modules.services.local_encoder import encode

        return json.dumps(encode(value, query))
    data = post("embeddings", model=get_settings().EMBEDDING_MODEL, input=value)
    values = [float(v) for v in data["data"][0]["embedding"]]
    if not values or not all(map(math.isfinite, values)) or not any(values):
        raise ValueError
    return json.dumps(values)


def enabled(db):
    cfg = get_settings()
    return (
        cfg.EMBEDDING_MODEL
        and (cfg.EMBEDDING_MODEL == "local-e5" or cfg.AI_API_KEY)
        and db.scalar(text("SELECT EXISTS(SELECT FROM pg_extension WHERE extname='vector')"))
    )


FAILURES = (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError)


def reindex(db, svc):
    db.flush()
    db.execute(delete(ServiceVector).where(ServiceVector.service_id == svc.id))
    if enabled(db):
        try:
            vector = embed(f"{svc.title} {svc.description}")
        except FAILURES:
            logging.warning("Не удалось обновить вектор услуги %s", svc.id)
            return
        db.add(
            ServiceVector(service_id=svc.id, model=get_settings().EMBEDDING_MODEL, embedding=vector)
        )

        return True
    return False


def nearest(db, q):
    if not enabled(db):
        return {}
    try:
        vector = embed(q, query=True)
        with db.begin_nested():
            rows = db.execute(
                text("""
                SELECT service_id,1-(embedding::vector <=> cast(:v as vector)) AS score
                FROM service_vectors WHERE model=:model
                ORDER BY score DESC LIMIT 100
            """),
                {"v": vector, "model": get_settings().EMBEDDING_MODEL},
            )
            matches = list(rows)
            threshold = (
                max(0.82, matches[0][1] - 0.014)
                if matches and get_settings().EMBEDDING_MODEL == "local-e5"
                else 0.45
            )
            return {i: score for i, score in matches if score >= threshold}
    except (*FAILURES, SQLAlchemyError):
        logging.warning("Векторный поиск недоступен")
        return {}


def concepts(q):
    words = q.lower().replace("ё", "е")
    groups = [
        (("кран", "смесител", "капает", "протеч"), ["смесител", "кран", "протеч"]),
        (("засор", "не уходит вода"), ["засор", "прочист"]),
        (("прибрать", "грязно", "убраться"), ["уборк", "клининг"]),
        (("песик", "пес ", "собак", "выгуля"), ["выгул", "собак"]),
        (("вайфай", "нет сети", "вай-фай"), ["wi-fi", "роутер", "интернет"]),
        (("завяли", "цветы", "полить"), ["полив", "растен"]),
        (("привез", "отвез"), ["достав", "курьер"]),
    ]
    return [term for keys, terms in groups if any(k in words for k in keys) for term in terms]
