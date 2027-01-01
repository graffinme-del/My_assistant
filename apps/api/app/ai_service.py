from __future__ import annotations

import json
import re
import zipfile
from datetime import date
from email import policy
from email.parser import BytesParser
from html import unescape
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import httpx
from openpyxl import load_workbook
from PIL import Image
from pypdf import PdfReader
import pypdfium2 as pdfium
import pytesseract
from sqlalchemy import func
from sqlalchemy.orm import Session

from .case_number import arbitr_case_number_lookup_keys, normalize_arbitr_case_number
from .config import settings
from .models import Case, CaseEvent, CaseTag, Document, Task


def _chat_completions_url() -> str:
    base = settings.openai_base_url.rstrip("/")
    return f"{base}/chat/completions"


def _llm_headers() -> dict[str, str]:
    h: dict[str, str] = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }
    if settings.llm_http_referer.strip():
        h["HTTP-Referer"] = settings.llm_http_referer.strip()
    if settings.llm_app_title.strip():
        h["X-Title"] = settings.llm_app_title.strip()
    return h


async def _llm_chat(user_content: str, *, timeout: float = 45.0) -> str:
    payload = {
        "model": settings.openai_model,
        "messages": [{"role": "user", "content": user_content}],
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(_chat_completions_url(), headers=_llm_headers(), json=payload)
    try:
        resp.raise_for_status()
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        if code == 401:
            raise ValueError(
                "OpenAI/OpenRouter вернул 401: ключ неверный, не тот для этого URL, или истёк. "
                "На сервере в /opt/my_assistant/.env задайте OPENAI_API_KEY (sk-… с platform.openai.com). "
                "Если ключ от OpenRouter — OPENAI_BASE_URL=https://openrouter.ai/api/v1 и модель вида openai/gpt-4o-mini."
            ) from e
        if code == 429:
            raise ValueError(
                "Провайдер вернул 429 (лимит или нет оплаты). Проверьте биллинг и квоты."
            ) from e
        raise
    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        return ""
    msg = (choices[0].get("message") or {}).get("content") or ""
    return str(msg).strip()


async def llm_system_user(
    system: str,
    user: str,
    *,
    timeout: float = 120.0,
    max_tokens: int | None = None,
) -> str:
    """Двухролевой вызов (system + user) для специализированных сценариев (материалы, сравнение и т.д.)."""
    if not settings.openai_api_key.strip():
        return ""
    payload: dict[str, Any] = {
        "model": settings.openai_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(_chat_completions_url(), headers=_llm_headers(), json=payload)
    try:
        resp.raise_for_status()
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        if code == 401:
            raise ValueError(
                "OpenAI/OpenRouter вернул 401: проверьте OPENAI_API_KEY и OPENAI_BASE_URL."
            ) from e
        raise
    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        return ""
    msg = (choices[0].get("message") or {}).get("content") or ""
    return str(msg).strip()


def _extract_date(text: str) -> date | None:
    match = re.search(r"(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?", text)
    if not match:
        return None
    day = int(match.group(1))
    month = int(match.group(2))
    year_raw = match.group(3)
    year = int(year_raw) if year_raw else date.today().year
    if year < 100:
        year += 2000
    try:
        return date(year, month, day)
    except ValueError:
        return None


def build_case_summary(case: Case, events: list[CaseEvent], tasks: list[Task]) -> str:
    open_tasks = [t for t in tasks if t.status != "done"]
    latest_events = sorted(events, key=lambda e: e.created_at, reverse=True)[:3]
    events_block = "\n".join([f"- {e.event_type}: {e.body[:160]}" for e in latest_events]) or "- нет"
    tasks_block = "\n".join([f"- {t.title} ({t.priority})" for t in open_tasks[:5]]) or "- нет"
    tags_block = ", ".join(sorted({t.value for t in getattr(case, "tags", [])})) or "нет"
    return (
        f"Дело: {case.title}\n"
        f"Статус: {case.status}, стадия: {case.stage}\n"
        f"Теги/алиасы: {tags_block}\n"
        f"Следующее заседание: {case.next_hearing_date or 'не указано'}\n"
        f"Последние события:\n{events_block}\n"
        f"Открытые задачи:\n{tasks_block}"
    )


async def llm_assistant_chat_reply(user_message: str, case: Case, *, prompt_override: str | None = None) -> str:
    """Ответ в стиле чата (не юридическая консультация — организация и краткие пояснения)."""
    if not settings.openai_api_key.strip():
        return (
            "Сообщение сохранено. Чтобы я отвечал как ассистент на базе модели, "
            "нужен ключ API (OPENAI_API_KEY; для OpenRouter также OPENAI_BASE_URL)."
        )

    user_content = prompt_override or (
        "Ты личный помощник по организации материалов по судебным делам. "
        "Отвечай по-русски, кратко, уверенно и прикладно, как сильный операционный ассистент. "
        "Сначала говори результат или следующий конкретный шаг, потом 1-3 важных детали. "
        "Не выдавай юридических консультаций: не оценивай шансы, не подсказывай стратегию и не указывай, "
        "какие нормы «должны» применяться. Можно помочь структурировать мысли, напомнить о сроках и фактах из контекста. "
        "Если пользователь уже пишет, что архив/файлы загружены, не проси загрузить их повторно. "
        "Если данных не хватает, задай только один самый полезный уточняющий вопрос. "
        "Если речь о разборе документов по делам, предлагай конкретное следующее действие, а не общие рассуждения. "
        "Не пиши шаблонных фраз вроде 'могу помочь', если действие уже можно выполнить. "
        "Не вставляй сырые технические логи, stack trace и длинные URL; ответ — короткие абзацы простым языком, как в обычном мессенджере.\n\n"
        f"Контекст: дело «{case.title}», номер {case.case_number}, статус {case.status}.\n\n"
        f"Сообщение пользователя:\n{user_message}"
    )
    text = await _llm_chat(user_content, timeout=90.0)
    return text or "Не удалось получить текст ответа от модели."


async def llm_summary(prompt: str) -> str:
    if not settings.openai_api_key:
        return "LLM ключ не настроен. Возвращаю локальную сводку без внешнего ИИ."

    user_content = (
        "Ты личный помощник по судебным делам. Дай короткую сводку в 5-8 строках. "
        "Только факты из входных данных.\n\n"
        f"{prompt}"
    )
    text = await _llm_chat(user_content, timeout=60.0)
    return text or "Не удалось получить ответ модели."


async def llm_digest_incoming_case_note(text: str, case_title: str) -> str:
    """Структурированная выжимка пересланного сообщения / заметки для «памяти» по делу."""
    if not settings.openai_api_key.strip():
        return ""
    user_content = (
        "Ты помощник для организации материалов по делу. Ниже — заметка, пересланное сообщение или текст от юристов.\n"
        "Выдели только факты и операционные детали. Не давай юридических консультаций и не оценивай перспективы.\n"
        "Верни 4–10 пунктов, каждый с новой строки, начинай с «- ». В каждом пункте одна мысль: факты, даты, стороны, "
        "суммы, сроки, следующие шаги, что от нас ждут или что предложили. Если даты в тексте нет — не выдумывай.\n"
        "Если в тексте нет содержательных фактов — верни одну строку: «Содержательных фактов не извлечено».\n\n"
        f"Дело (контекст): {case_title}\n\n"
        f"Текст:\n{text[:8000]}"
    )
    return (await _llm_chat(user_content, timeout=75.0)).strip()


def parse_hearing_note(db: Session, case: Case, text: str) -> tuple[CaseEvent, list[Task], date | None]:
    extracted_date = _extract_date(text)
    if extracted_date:
        case.next_hearing_date = extracted_date

    event = CaseEvent(case_id=case.id, event_type="hearing_note", body=text)
    db.add(event)

    tasks: list[Task] = []
    for line in text.splitlines():
        normalized = line.strip("- ").strip()
        if not normalized:
            continue
        if any(token in normalized.lower() for token in ["подготов", "приобщ", "направ", "предостав"]):
            task = Task(
                case_id=case.id,
                title=normalized[:200],
                description="Создано автоматически из сообщения после заседания",
                priority="high",
                status="open",
            )
            db.add(task)
            tasks.append(task)

    db.commit()
    db.refresh(event)
    for task in tasks:
        db.refresh(task)

    return event, tasks, extracted_date


def extract_document_text(file_path: Path, filename: str) -> str:
    suffix = filename.lower().split(".")[-1] if "." in filename else ""
    if suffix in {"txt", "md"}:
        return file_path.read_text(encoding="utf-8", errors="ignore")
    if suffix == "pdf":
        reader = PdfReader(str(file_path))
        chunks: list[str] = []
        for page in reader.pages[:30]:
            chunks.append(page.extract_text() or "")
        text = "\n".join(chunks).strip()
        if _looks_like_meaningful_text(text):
            return text
        ocr_text = _extract_pdf_text_with_ocr(file_path)
        return ocr_text or text
    if suffix in {"csv", "log"}:
        return file_path.read_text(encoding="utf-8", errors="ignore")
    if suffix == "docx":
        chunks: list[str] = []
        try:
            with zipfile.ZipFile(file_path) as zf:
                xml_bytes = zf.read("word/document.xml")
            root = ET.fromstring(xml_bytes)
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            for paragraph in root.findall(".//w:p", ns):
                parts = [node.text or "" for node in paragraph.findall(".//w:t", ns)]
                line = "".join(parts).strip()
                if line:
                    chunks.append(line)
        except Exception:
            return ""
        return "\n".join(chunks).strip()
    if suffix == "rtf":
        raw = file_path.read_text(encoding="utf-8", errors="ignore")
        text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", raw)
        text = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", text)
        text = re.sub(r"[{}]", " ", text)
        text = re.sub(r"\s+", " ", text)
        return unescape(text).strip()
    if suffix == "xlsx":
        wb = load_workbook(filename=str(file_path), read_only=True, data_only=True)
        chunks: list[str] = []
        for ws in wb.worksheets[:10]:
            rows_seen = 0
            chunks.append(f"Лист: {ws.title}")
            for row in ws.iter_rows(values_only=True):
                values = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if not values:
                    continue
                chunks.append(" | ".join(values[:20]))
                rows_seen += 1
                if rows_seen >= 200:
                    break
        return "\n".join(chunks).strip()
    if suffix == "eml":
        try:
            message = BytesParser(policy=policy.default).parsebytes(file_path.read_bytes())
        except Exception:
            return ""
        chunks: list[str] = []
        for header in ("subject", "from", "to", "date"):
            value = message.get(header)
            if value:
                chunks.append(f"{header.title()}: {value}")
        if message.is_multipart():
            for part in message.walk():
                if part.get_content_type() == "text/plain":
                    try:
                        body = part.get_content()
                    except Exception:
                        body = ""
                    if body:
                        chunks.append(str(body))
                        break
        else:
            try:
                body = message.get_content()
            except Exception:
                body = ""
            if body:
                chunks.append(str(body))
        return "\n".join(chunks).strip()
    if suffix in {"jpg", "jpeg", "png", "webp"}:
        return _extract_image_text_with_ocr(file_path)
    return ""


def _looks_like_meaningful_text(text: str, *, min_chars: int = 80) -> bool:
    compact = re.sub(r"\s+", "", text or "")
    letters = re.findall(r"[A-Za-zА-Яа-я0-9]", compact)
    return len(letters) >= min_chars


def _ocr_image(image: Image.Image) -> str:
    if image.mode not in {"L", "RGB"}:
        image = image.convert("RGB")
    try:
        text = pytesseract.image_to_string(image, lang="rus+eng")
    except Exception:
        return ""
    return re.sub(r"\s+\n", "\n", text).strip()


def _extract_image_text_with_ocr(file_path: Path) -> str:
    try:
        with Image.open(file_path) as img:
            return _ocr_image(img)
    except Exception:
        return ""


def _extract_pdf_text_with_ocr(file_path: Path, *, max_pages: int = 12) -> str:
    try:
        pdf = pdfium.PdfDocument(str(file_path))
    except Exception:
        return ""
    chunks: list[str] = []
    page_count = min(len(pdf), max_pages)
    for page_index in range(page_count):
        try:
            page = pdf[page_index]
            bitmap = page.render(scale=2.0)
            pil_image = bitmap.to_pil()
            text = _ocr_image(pil_image)
            if text:
                chunks.append(text)
        except Exception:
            continue
    return "\n\n".join(chunks).strip()


def classify_document(filename: str, text: str) -> tuple[str, float]:
    probe = f"{filename}\n{text}".lower()
    mapping = [
        ("court_act", ["определение", "решение суда", "постановление"]),
        ("power_of_attorney", ["доверенность", "power of attorney"]),
        ("claim", ["исковое заявление", "иск", "claim"]),
        ("review", ["отзыв", "возражения"]),
        ("complaint", ["жалоба", "апелляция", "кассация"]),
        ("evidence", ["cmr", "доказательств", "приложени"]),
    ]
    for category, keys in mapping:
        if any(key in probe for key in keys):
            return category, 0.85
    return "other", 0.55


def _normalize(value: str) -> str:
    return re.sub(r"[^a-zа-я0-9]", "", value.lower())


def _tokenize_tag_values(raw: str) -> list[str]:
    quoted = [m.strip() for m in re.findall(r'"([^"]+)"|«([^»]+)»', raw) for m in m if m.strip()]
    cleaned = re.sub(r'"[^"]+"|«[^»]+»', ",", raw)
    parts = re.split(r"[,\n;•|]+", cleaned)
    values = quoted + [p.strip(" -\t\r\n") for p in parts]
    deduped: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not value:
            continue
        key = _normalize(value)
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(value)
    return deduped


def find_case_by_hint(cases: list[Case], hint: str, *, db: Session | None = None) -> Case | None:
    """
    Подбор дела по названию/номеру/тегам. Если совпадений несколько (одинаковое имя папки у TAG-… и у дела с номером),
    при переданном db предпочитаем дело с документами и «настоящим» номером, а не пустой TAG-папкой.
    """
    norm_hint = _normalize(hint)
    if not norm_hint:
        return None

    scored: list[tuple[Case, float]] = []
    for case in cases:
        score = 0.0
        title_norm = _normalize(case.title)
        if title_norm and (title_norm in norm_hint or norm_hint in title_norm):
            score += 0.8
        if title_norm == norm_hint:
            score += 0.12
        if case.case_number and _normalize(case.case_number) in norm_hint:
            score += 0.95
        for tag in getattr(case, "tags", []):
            tag_norm = _normalize(tag.value)
            if not tag_norm:
                continue
            if tag_norm in norm_hint or norm_hint in tag_norm:
                if tag.kind == "participant":
                    score += 0.72
                elif tag.kind == "alias":
                    score += 0.7
                else:
                    score += 0.45
        if score >= 0.65:
            scored.append((case, score))

    if not scored:
        return None
    if len(scored) == 1:
        return scored[0][0]

    if db is None:
        return max(scored, key=lambda x: x[1])[0]

    case_ids = [c.id for c, _ in scored]
    counts_rows = (
        db.query(Document.case_id, func.count(Document.id))
        .filter(Document.case_id.in_(case_ids))
        .group_by(Document.case_id)
        .all()
    )
    count_map = {int(cid): int(n) for cid, n in counts_rows}

    hint_lower = (hint or "").lower()

    def sort_key(item: tuple[Case, float]) -> tuple:
        case, sc = item
        cn = case.case_number or ""
        tag_penalty = 0
        if cn.startswith("TAG-") and "tag" not in norm_hint and "тег" not in hint_lower:
            tag_penalty = 1
        dc = count_map.get(case.id, 0)
        return (-sc, tag_penalty, -dc, case.id)

    scored.sort(key=sort_key)
    return scored[0][0]


def looks_like_case_tag_update(text: str) -> bool:
    t = text.lower()
    return (
        any(marker in t for marker in ["теги", "теги", "ключевые слова", "алиасы", "алиас", "синоним"])
        and any(marker in t for marker in ["дело", "папк", "банкрот"])
    )


def parse_case_tag_update(text: str) -> dict[str, Any] | None:
    if not looks_like_case_tag_update(text):
        return None

    normalized = " ".join(text.replace("\r", "\n").split())
    tag_match = re.search(
        r"(?:теги|теги|ключевые слова|алиасы|алиас|синонимы?)\s*[:\-]\s*(.+)$",
        normalized,
        flags=re.IGNORECASE,
    )
    if not tag_match:
        return None

    tags_raw = tag_match.group(1).strip()
    before_tags = normalized[: tag_match.start()].strip(" .:-")
    case_match = re.search(
        r"(?:для|по)\s+(?:папк[еи]|дел[ауо]?|банкротств[ауо]?)\s+(.+)$|дело\s+(.+)$",
        before_tags,
        flags=re.IGNORECASE,
    )
    case_hint = ""
    if case_match:
        case_hint = next((g for g in case_match.groups() if g), "").strip(" .:-")
    if not case_hint:
        return None

    aliases = _tokenize_tag_values(re.sub(r"\s+или\s+", ", ", case_hint, flags=re.IGNORECASE))
    tags = _tokenize_tag_values(tags_raw)
    if not tags:
        return None
    return {
        "case_hint": case_hint,
        "title_candidate": aliases[0] if aliases else case_hint,
        "aliases": aliases,
        "tags": tags,
    }


async def llm_parse_case_tag_update(text: str, cases: list[Case]) -> dict[str, Any] | None:
    if not settings.openai_api_key.strip() or not looks_like_case_tag_update(text):
        return None
    prompt = (
        "Извлеки из сообщения пользователя настройку тегов для судебного дела.\n"
        "Верни JSON строго такого вида:\n"
        '{"case_hint":"...","title_candidate":"...","aliases":["..."],"tags":["..."]}\n'
        "Если это не запрос на сохранение тегов по делу, верни {}.\n"
        "aliases — варианты названия дела. tags — ключевые слова для автопривязки документов.\n"
        f"Уже существующие дела: {[c.title for c in cases[:30]]}\n\n"
        f"Сообщение:\n{text}"
    )
    raw = await _llm_chat(prompt, timeout=45.0)
    try:
        parsed = json.loads(raw)
    except Exception:
        return None
    if not isinstance(parsed, dict) or not parsed.get("tags") or not parsed.get("case_hint"):
        return None
    parsed["aliases"] = _tokenize_tag_values(", ".join(parsed.get("aliases") or []))
    parsed["tags"] = _tokenize_tag_values(", ".join(parsed.get("tags") or []))
    parsed["title_candidate"] = str(parsed.get("title_candidate") or parsed["case_hint"]).strip()
    parsed["case_hint"] = str(parsed["case_hint"]).strip()
    return parsed if parsed["tags"] and parsed["case_hint"] else None


def _strip_json_fence(raw: str) -> str:
    s = (raw or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```\s*$", "", s)
    return s.strip()


async def llm_parse_delete_case_folder_request(
    text: str,
    cases: list[Case],
    *,
    active_case: Case | None = None,
) -> str | None:
    """
    Когда жёсткие шаблоны не извлекли подсказку, модель решает, удалить ли папку (дело) целиком,
    и какую строку сопоставить с существующими делами (номер или фрагмент названия).
    """
    if not settings.openai_api_key.strip():
        return None
    case_lines = [
        f"- «{c.title}» — номер: {c.case_number!r}"
        for c in cases[:55]
    ]
    active_line = ""
    if active_case is not None:
        active_line = (
            f"Сейчас в интерфейсе открыта папка: «{active_case.title}» ({active_case.case_number}).\n"
        )
    system = (
        "Ты классификатор намерений для приложения «папки = судебные дела». Пользователь пишет по-русски.\n"
        "Нужно понять: просит ли он УДАЛИТЬ ИЗ ПРИЛОЖЕНИЯ саму ПАПКУ/ДЕЛО (карточку дела), а не отдельные файлы, "
        "не задачи КАД и не документы на сайте суда.\n"
        'Верни ТОЛЬКО один JSON-объект без пояснений:\n'
        '{"delete_folder":true/false,"case_hint":"","confidence":0.0}\n'
        "case_hint — короткая строка для поиска в списке: номер дела (как в интерфейсе) или ключевые слова из названия. "
        "Если имеется в виду «эта/текущая папка» — подставь название или номер открытой папки из контекста.\n"
        "Если речь об удалении файлов, PDF, вложений или «документов» — delete_folder:false, confidence ниже 0.5.\n"
        "Если delete_folder:false — case_hint оставь пустой строкой."
    )
    user = (
        f"{active_line}"
        "Список папок:\n"
        + "\n".join(case_lines)
        + f"\n\nСообщение пользователя:\n{(text or '')[:4000]}"
    )
    raw = await llm_system_user(system, user, timeout=35.0)
    try:
        parsed = json.loads(_strip_json_fence(raw))
    except Exception:
        return None
    if not isinstance(parsed, dict):
        return None
    if not parsed.get("delete_folder"):
        return None
    try:
        conf = float(parsed.get("confidence") or 0.0)
    except (TypeError, ValueError):
        conf = 0.0
    if conf < 0.72:
        return None
    hint = str(parsed.get("case_hint") or "").strip()
    return hint or None


def _case_number_search_variants(case_number: str) -> list[str]:
    """Formatted case-number spellings that may appear in a filename or document body."""
    raw = (case_number or "").strip()
    if not raw:
        return []
    keys = list(arbitr_case_number_lookup_keys(raw))
    if raw not in keys:
        keys.append(raw)
    out: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        v = (value or "").strip()
        if not v:
            return
        marker = v.lower()
        if marker in seen:
            return
        seen.add(marker)
        out.append(v)

    for key in keys:
        add(key)
        if key[:1] in ("A", "a"):
            add("А" + key[1:])
            add("а" + key[1:])
        m = re.match(r"^([AАаa]\d{1,4}-\d{1,7})/(\d{2,4})$", key)
        if m:
            add(f"{m.group(1)}-{m.group(2)}")
            if m.group(1)[:1] in ("A", "a"):
                add(f"А{m.group(1)[1:]}-{m.group(2)}")
    return out


def case_number_mentioned_in_text(case_number: str, blob: str) -> bool:
    """True when the formatted case number appears in text, not a punctuation-stripped digit run."""
    haystack = blob or ""
    if not haystack.strip():
        return False
    for variant in _case_number_search_variants(case_number):
        if len(re.sub(r"[^0-9A-Za-zА-Яа-я]", "", variant)) < 5:
            continue
        pat = re.escape(variant).replace(r"\-", r"\s*-\s*").replace(r"\/", r"\s*/\s*")
        if re.search(rf"(?<![\w]){pat}(?!\d)", haystack, flags=re.IGNORECASE):
            return True
    return False


def _is_full_participant_fio(value: str) -> bool:
    parts = [p for p in re.split(r"\s+", (value or "").strip()) if p]
    return len(parts) >= 3


def match_case(db: Session, filename: str, text: str, preferred_case_id: int | None = None) -> tuple[Case | None, float]:
    if preferred_case_id:
        case = db.query(Case).filter(Case.id == preferred_case_id).first()
        if case:
            return case, 0.9

    cases = db.query(Case).all()
    if not cases:
        return None, 0.0

    blob = f"{filename}\n{text}"
    numbered: list[Case] = []
    for case in cases:
        if case_number_mentioned_in_text(case.case_number or "", blob):
            numbered.append(case)
    if len(numbered) == 1:
        return numbered[0], 0.95
    if len(numbered) > 1:
        return None, 0.0

    corpus = _normalize(blob)[:30000]
    best: Case | None = None
    best_score = 0.0
    for case in cases:
        score = 0.0
        title_token = _normalize(case.title)
        # Full title only: a 12-character prefix is too common in unrelated filings.
        if title_token and len(title_token) >= 12 and title_token in corpus:
            score += 0.35
        for tag in getattr(case, "tags", []):
            tag_token = _normalize(tag.value)
            if not tag_token or len(tag_token) < 3:
                continue
            if tag.kind == "participant":
                # Surname-only tags are auto-learned and collide across different people.
                if not _is_full_participant_fio(tag.value):
                    continue
                if tag_token in corpus:
                    score += 0.72
            elif tag.kind == "alias":
                if tag_token in corpus:
                    score += 0.7
        if score > best_score:
            best_score = score
            best = case
    # Keyword tags such as «договор» and court-name overlap are not distinctive enough to file.
    if best and best_score >= 0.70:
        return best, max(0.6, best_score)
    return None, 0.0


def extract_case_number(text: str) -> str | None:
    # Examples:
    # - А40-12345/2026
    # - 2-123/2026
    # - A40-19021-2025_дата_....pdf (имя файла из КАД: год через дефис)
    # Keep it intentionally permissive for messy Telegram copies.
    m_fn = re.search(
        r"([АA]\d{1,4})-(\d{1,7})-(\d{2,4})(?=[_\.\s\[\]\-]|$)",
        text or "",
        flags=re.IGNORECASE,
    )
    if m_fn:
        p1 = m_fn.group(1)
        if len(p1) >= 1 and p1[0] in "\u0410\u0430":
            p1 = "A" + p1[1:]
        elif len(p1) >= 1 and p1[0] in "aA":
            p1 = "A" + p1[1:]
        raw = f"{p1}-{m_fn.group(2)}/{m_fn.group(3)}"
        return normalize_arbitr_case_number(raw)
    patterns = [
        r"([АA]\d{1,4}\s*-\s*\d{1,7}\s*/\s*\d{2,4})",
        r"(\d{1,2}\s*-\s*\d{1,7}\s*/\s*\d{2,4})",
        r"(\d{1,4}\s*\/\s*\d{2,4})",
    ]
    for p in patterns:
        m = re.search(p, text, flags=re.IGNORECASE)
        if m:
            raw = m.group(1) if m.lastindex else m.group(0)
            raw = raw.replace(" ", "").replace("\n", "")
            raw = raw.replace("\\", "")
            return normalize_arbitr_case_number(raw)
    return None


def looks_like_hearing_note(text: str) -> bool:
    t = text.lower()
    keywords = [
        "отлож",
        "заседан",
        "судья",
        "попросил",
        "письменно",
        "приобщ",
        "доказательств",
        "экземпляр",
        "сопостав",
        "залуч",
    ]
    if any(k in t for k in keywords):
        return True
    # Date-only hint.
    return bool(re.search(r"\d{1,2}\.\d{1,2}", text))


async def llm_document_routing(
    *,
    filename: str,
    text: str,
    available_case_numbers: list[str],
    participant_context: str = "",
) -> dict[str, Any] | None:
    if not settings.openai_api_key:
        return None

    text_sample = text[:8000]
    prompt = (
        "Ты помощник для сортировки судебных документов.\n"
        "Верни JSON строго в формате:\n"
        '{"category":"...","case_number":"...","confidence":0.0,"short_note":"..."}\n'
        "category выбирай из: court_act, power_of_attorney, claim, review, complaint, evidence, correspondence, other.\n"
        "case_number выбери из списка доступных номеров дел, либо пустую строку если не уверен.\n"
        "Если в тексте явно указан номер дела — он приоритетнее.\n"
        "Если номера нет, но есть ФИО участника из списка ниже — выбери case_number того дела, где этот участник указан.\n"
        "confidence от 0 до 1.\n\n"
        f"Доступные номера дел: {available_case_numbers}\n"
    )
    ctx = (participant_context or "").strip()
    if ctx:
        prompt += f"Участники по делам (подсказка):\n{ctx}\n\n"
    owner = (settings.assistant_owner_participants or "").strip()
    if owner:
        prompt += (
            f"Владелец ассистента / клиент (если ФИО совпадают с текстом, предпочти связанные с ним дела): {owner}\n\n"
        )
    prompt += f"Имя файла: {filename}\nТекст:\n{text_sample}"
    raw = await _llm_chat(prompt, timeout=60.0)
    try:
        import json

        return json.loads(raw)
    except Exception:
        return None


async def llm_disambiguate_document_among_cases(
    *,
    filename: str,
    text: str,
    person_hint: str,
    candidates_text: str,
) -> dict[str, Any] | None:
    """Один проход LLM: выбрать номер дела из узкого списка кандидатов по контексту документа."""
    if not settings.openai_api_key.strip():
        return None
    sample = (text or "")[:6500]
    prompt = (
        "Ты помогаешь отнести судебный документ к одному делу из списка.\n"
        "Верни ТОЛЬКО JSON вида:\n"
        '{"case_number":"","confidence":0.0,"reason":""}\n'
        "case_number — строго один из номеров из списка кандидатов (как написано там), либо пустая строка, "
        "если выбрать нельзя.\n"
        "confidence — твоя уверенность от 0 до 1.\n\n"
        f"Кандидаты:\n{candidates_text}\n\n"
        f"Имя файла: {filename}\n"
        f"Подсказка по лицу (ФИО/участник): {person_hint}\n\n"
        f"Фрагмент текста документа:\n{sample}"
    )
    raw = await _llm_chat(prompt, timeout=55.0)
    try:
        return json.loads(raw)
    except Exception:
        return None


async def llm_participant_clarification_message(
    *,
    filename: str,
    person_hint: str,
    candidates_text: str,
) -> str | None:
    """Короткий вопрос пользователю, если автоматика не выбрала дело (тот же LLM, что и остальной ассистент)."""
    if not settings.openai_api_key.strip():
        return None
    system = (
        "Ты помощник по судебным делам. Пользователь не обязан помнить номера дел. "
        "Напиши по-русски один короткий блок текста (до 1200 символов): вежливо спроси, к какому из перечисленных дел "
        "отнести загруженный файл, перечисли варианты с номерами дел в отдельных строках. "
        "Явно скажи, что документ пока в папке «Неразобранное», и что можно ответить номером дела или фразой "
        "«Привяжи к делу … участника …». Без канцелярита."
    )
    user = f"Файл: {filename}\nЛицо из контекста: {person_hint}\nВарианты дел:\n{candidates_text}"
    raw = await llm_system_user(system, user, timeout=45.0)
    text = (raw or "").strip()
    return text or None


async def llm_chat_with_tool_choice(
    *,
    system: str,
    user_message: str,
    tools: list[dict[str, Any]],
    timeout: float = 45.0,
) -> tuple[str | None, list[dict[str, Any]]]:
    """
    Один вызов chat/completions с tools. Возвращает (content, tool_calls),
    где tool_calls — список {id, name, arguments: dict}.
    """
    payload: dict[str, Any] = {
        "model": settings.openai_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_message},
        ],
        "tools": tools,
        "tool_choice": "auto",
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(_chat_completions_url(), headers=_llm_headers(), json=payload)
    try:
        resp.raise_for_status()
    except httpx.HTTPStatusError:
        return None, []
    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        return None, []
    msg = (choices[0].get("message") or {})
    content = msg.get("content")
    if content is not None:
        content = str(content).strip() or None
    raw_calls = msg.get("tool_calls") or []
    out: list[dict[str, Any]] = []
    for tc in raw_calls:
        fn = tc.get("function") or {}
        name = fn.get("name") or ""
        raw_args = fn.get("arguments") or "{}"
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
        except json.JSONDecodeError:
            args = {}
        if not isinstance(args, dict):
            args = {}
        out.append({"id": tc.get("id") or "", "name": name, "arguments": args})
    return content, out
