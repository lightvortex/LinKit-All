"""Answer bank lookups, AI drafts (non-sensitive only) and cover letters."""

import re
from dataclasses import replace
from pathlib import Path
from typing import Any, NamedTuple

import numpy as np
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from linkit_all.apply.answers import (
    CHOICE_KINDS,
    Context,
    Missing,
    Question,
    Resolution,
    is_cover_letter,
    pick_canonical,
    pick_option,
    resolve_static,
    scrub,
    secrets_seen,
    valid_for,
)  # fmt: skip
from linkit_all.apply.prose import clean, retry_note
from linkit_all.core import timing
from linkit_all.core.models import AnswerEntry
from linkit_all.matching.rank import Embed
from linkit_all.providers.base import LLMProvider, UsageLimitError, render
from linkit_all.sources.text import norm, norm_company
from linkit_all.tailor.patches import has_arabic

MATCH = 0.93  # paraphrase similarity needed to reuse a saved answer
MATCH_SENSITIVE = 0.97  # sensitive questions: near-identical wording, the user's own answers only
MATCH_CATEGORY = 0.85  # same AI category: similar enough wording is reused without a new AI call

# The fixed topic list the AI picks from when categorising a general question (classify.j2).
# Fixed on purpose: a category only helps reuse if every run names it the same way.
CATEGORIES = (
    "experience",
    "skills",
    "education",
    "availability",
    "compensation",
    "logistics",
    "motivation",
    "personal",
    "legal",
    "other",
)


class Scope(NamedTuple):
    kind: str  # general | role | company
    name: str = ""  # the job title or company it belongs to


GENERAL = Scope("general")
_COMPANY_Q = re.compile(
    r"why (do|would) you (want|like|wish) to (work|join)(?!.*\b(role|position|job)\b)|"
    r"why (us|here)\b|"
    r"\bour (company|team|mission|values|products?|culture|organi[sz]ation|business)\b|"
    r"this (company|organi[sz]ation|employer)|about (us|the company)\b|"
    r"(worked|employed|applied|interviewed) (at|for|with|to) (us|here|this|our)|"
    r"previously (worked|employed|applied)|"
    r"(know|relatives?|friends?|family)\b.*\b(work|works|working|employed)\b.*\b(here|at|for|with)\b|"
    r"شركتنا|هذه الشركة|العمل لدينا|الانضمام إلينا",
    re.IGNORECASE,
)
_ROLE_Q = re.compile(
    r"\b(this|the|that) (role|position|job|opening|vacancy)\b|\b(good|right|best|strong) fit\b|"
    r"why should we hire|what makes you|relevant (experience|background|skills)|"
    r"describe your (experience|background)|about your (experience|background)|motivat|"
    r"هذا الدور|هذه الوظيفة|هذا المنصب|الوظيفة المتقدم",
    re.IGNORECASE,
)
_LEVEL = re.compile(
    r"\b(senior|sr|junior|jr|lead|principal|staff|mid|level|intern|i{1,3}|iv|[1-5])\b"
)
_NO_COMPANY = norm_company("Unknown")


def role_key(title: str) -> str:
    """A job title without its level, so "Senior Backend Engineer" shares "Backend Engineer"."""
    return " ".join(_LEVEL.sub(" ", norm(re.sub(r"\(.*?\)", " ", title))).split())


def scope_of(question: str, title: str, company: str) -> Scope:
    """Who a question's answer is good for: read from its wording, no AI. A question naming the
    company, or asking about it, gets an answer for that company alone; one about the role is
    shared by jobs with the same title; anything else is the same everywhere."""
    key = norm_company(company)
    named = key and key != _NO_COMPANY and f" {key} " in f" {norm(question)} "
    if named or _COMPANY_Q.search(question):
        return Scope("company", company.strip())
    if _ROLE_Q.search(question):
        return Scope("role", title.strip())
    return GENERAL


def _same_scope(entry: AnswerEntry, scope: Scope) -> bool:
    if entry.scope != scope.kind:
        return False
    if scope.kind == "company":
        key = norm_company(scope.name)
        return bool(key) and key != _NO_COMPANY and norm_company(entry.scope_name) == key
    return scope.kind == "general" or (
        bool(role_key(scope.name)) and role_key(entry.scope_name) == role_key(scope.name)
    )


def keepable(scope: Scope) -> bool:
    """False for an answer tied to a role or company with no name: it could never be reused."""
    if scope.kind == "company":
        return norm_company(scope.name) not in ("", _NO_COMPANY)
    return scope.kind != "role" or bool(role_key(scope.name))


class AnswerBank:
    def __init__(self, db: sessionmaker[Session], embed: Embed | None = None) -> None:
        self.db, self.embed = db, embed
        self._entries: list[AnswerEntry] | None = None
        self._vecs: np.ndarray[Any, np.dtype[np.float64]] | None = None

    def _load(self) -> list[AnswerEntry]:
        if self.embed is None:
            raise RuntimeError("AnswerBank needs an embedder for lookups")
        if self._entries is None:
            with self.db() as s:
                self._entries = list(s.scalars(select(AnswerEntry)))
            self._vecs = self.embed([e.question for e in self._entries]) if self._entries else None
        return self._entries

    def lookup(
        self,
        q: Question,
        sensitive: bool = False,
        scope: Scope = GENERAL,
        category: str | None = None,
    ) -> Any:
        entries = self._load()
        if not entries or self._vecs is None:
            return None
        assert self.embed is not None  # _load checked  # noqa: S101
        sims = self._vecs @ self.embed([q.label])[0]
        base = MATCH_SENSITIVE if sensitive else MATCH
        floor = min(base, MATCH_CATEGORY) if category and not sensitive else base
        for i in np.argsort(-sims):
            if sims[i] < floor:
                break
            entry = entries[i]
            if (sensitive and entry.source != "user") or not _same_scope(entry, scope):
                continue
            threshold = base
            if category and not sensitive:
                if entry.category and entry.category != category:
                    continue  # a different topic: the wording may match but the answer would not
                threshold = MATCH_CATEGORY if entry.category else base
                # same topic: paraphrases count; an uncategorised entry cannot be vouched for
            if sims[i] < threshold:
                continue
            if (value := _fit(q, entry.answer)) is not None:
                with self.db.begin() as s:
                    s.get_one(AnswerEntry, entry.id).uses += 1
                return value
        return None

    def save(
        self,
        question: str,
        answer: Any,
        source: str,
        sensitive: bool = False,
        session: Session | None = None,
        scope: Scope = GENERAL,
        category: str | None = None,
        subcategory: str | None = None,
    ) -> None:
        """Save in `session` when given (the caller commits), else in a transaction of its own."""
        if not keepable(scope):
            return
        key = " ".join(question.lower().split())
        if session is None:
            with self.db.begin() as s:
                self.save(question, answer, source, sensitive, s, scope, category, subcategory)
            return
        existing = next(
            (
                e
                for e in session.scalars(select(AnswerEntry))
                if " ".join(e.question.lower().split()) == key and _same_scope(e, scope)
            ),
            None,
        )
        if existing is None:
            session.add(
                AnswerEntry(
                    question=question,
                    answer=answer,
                    source=source,
                    sensitive=sensitive,
                    scope=scope.kind,
                    scope_name=scope.name,
                    category=category,
                    subcategory=subcategory,
                )
            )
        elif source == "user" or existing.source == "ai":  # never overwrite the user's words
            existing.answer, existing.source = answer, source
            if not existing.category and category:  # a later categorised save fills the gap
                existing.category, existing.subcategory = category, subcategory
        self._entries = None


def remember_bank_secrets(db: sessionmaker[Session]) -> None:
    """Note the sensitive answers the user typed (a site may pre-fill or show them back)."""
    with db() as s:
        for a in s.scalars(select(AnswerEntry.answer).where(AnswerEntry.sensitive.is_(True))):
            if a is not None and not isinstance(a, bool):
                secrets_seen.update(a if isinstance(a, list) else [str(a)])


# A box for a link or handle (SmartRecruiters' "X (fka Twitter)", "Facebook"): a sentence never fits
_LINK_Q = re.compile(
    r"\b(x|twitter|facebook|instagram|github|gitlab|linkedin|portfolio|website|url|link|handle"
    r"|username|profile url|behance|dribbble|stack ?overflow|tiktok|youtube)\b",
    re.I,
)


def _fit(q: Question, answer: Any) -> Any:
    """A saved answer reshaped for this form's options, or None if it does not fit."""
    if (
        q.kind not in CHOICE_KINDS
        and isinstance(answer, str)
        and len(q.label) <= 40
        and _LINK_Q.search(q.label)
        and " " in answer.strip()
    ):
        return None  # "No, I do not have an X profile" in an X handle box: the site rejects it
    if valid_for(q, answer):
        return answer
    if q.kind in CHOICE_KINDS and isinstance(answer, str):
        return pick_option(q.options, answer) or pick_canonical(q.options, answer.strip().lower())
    if q.kind == "checkbox" and isinstance(answer, str):
        return answer.strip().lower() in ("yes", "true")
    return None


class Draft(BaseModel):
    key: str
    known: bool  # False when the CV/profile does not support an answer
    answer: str | list[str] | bool | None = None


class Drafts(BaseModel):
    answers: list[Draft]


class CategoryItem(BaseModel):
    key: str
    category: str
    subcategory: str = ""


class Categories(BaseModel):
    items: list[CategoryItem]


async def classify_questions(
    provider: LLMProvider, questions: list[Question]
) -> dict[str, tuple[str, str]]:
    """One batched call: a fixed-list category and a short subcategory per general question.
    Unknown categories fall back to "other"; a failed call is the caller's problem to swallow."""
    if not questions:
        return {}
    shown = [
        replace(
            q,
            label=scrub(q.label, secrets_seen, 4),
            description=scrub(q.description, secrets_seen, 4),
        )
        for q in questions
    ]
    prompt = render("classify.j2", questions=shown, categories=", ".join(CATEGORIES))
    result = await provider.complete(prompt, Categories)
    out: dict[str, tuple[str, str]] = {}
    for item in result.items:
        category = item.category.strip().lower()
        if category not in CATEGORIES:
            category = "other"
        subcategory = " ".join(item.subcategory.strip().lower().split())[:64]
        out[item.key] = (category, subcategory)
    return out


class CoverLetter(BaseModel):
    text: str


def _job_brief(job: dict[str, str]) -> dict[str, str]:
    return {**job, "description": job.get("description", "")[:4000]}


async def ai_drafts(
    provider: LLMProvider, questions: list[Question], cv: str, profile: str, job: dict[str, str]
) -> dict[str, Any]:
    if not questions:
        return {}
    # Only the prompt text is scrubbed (§2): a secret in a label must not leak, but the keys, the
    # bank and `sensitive_category` (already run on these questions) keep the real words.
    shown = [
        replace(
            q,
            label=scrub(q.label, secrets_seen, 4),
            description=scrub(q.description, secrets_seen, 4),
        )
        for q in questions
    ]
    prompt = render(
        "answer.j2", questions=shown, cv=cv[:6000], profile=profile, job=_job_brief(job)
    )
    result = await provider.complete(prompt, Drafts)
    by_key = {q.key: q for q in questions}
    out = {}
    for d in result.answers:
        q = by_key.get(d.key)
        if q is None or not d.known or (value := _fit(q, d.answer)) is None:
            continue
        if has_arabic(" ".join(value) if isinstance(value, list) else str(value)):
            logger.bind(code="ai_draft_discarded", params={"key": q.key}).warning(
                "AI draft for {} discarded: not English", q.key
            )  # goes to Needs you
            continue
        if isinstance(value, str) and q.kind not in CHOICE_KINDS:  # options stay exact copies
            value = clean(value)
        out[q.key] = value
    return out


class Rewritten(BaseModel):
    text: str


async def rewrite_answer(
    provider: LLMProvider,
    question: str,
    text: str,
    wish: str,
    cv: str,
    profile: str,
    job: dict[str, str],
) -> str:
    """The user's own answer to `question`, rewritten for this job ("Rewrite" in Needs you).
    Never for a sensitive question (the caller checks). Fresh each time (no cache), English
    only: one retry on Arabic or stock phrases, then `clean`."""
    prompt = render(
        "rewrite_answer.j2", question=scrub(question, secrets_seen, 4),
        text=scrub(text, secrets_seen), wish=scrub(wish, secrets_seen),
        cv=cv[:6000], profile=profile, job=_job_brief(job),
    )  # fmt: skip
    out = (await provider.complete(prompt, Rewritten, use_cache=False)).text
    if note := (_ENGLISH_ONLY if has_arabic(out) else "") + retry_note(out):
        out = (await provider.complete(prompt + note, Rewritten, use_cache=False)).text
        if has_arabic(out):
            raise NotEnglish("the AI wrote Arabic twice; edit the answer yourself")
    return clean(out).strip()


ARABIC_LETTER = "The AI wrote the cover letter in Arabic; write it yourself or retry"
_ENGLISH_ONLY = "\n\nYour previous answer contained Arabic script. Write in English only."


class NotEnglish(ValueError):
    """The model wrote Arabic twice in a row (the AI never writes Arabic)."""


async def write_cover_letter(
    provider: LLMProvider, cv: str, profile: str, job: dict[str, str], out_dir: Path
) -> tuple[str, Path]:
    """Letter text and a simple PDF of it (for upload fields). Raises NotEnglish."""
    import pymupdf

    prompt = render("cover_letter.j2", cv=cv[:6000], profile=profile, job=_job_brief(job))
    text = (await provider.complete(prompt, CoverLetter)).text.strip()
    note = (_ENGLISH_ONLY if has_arabic(text) else "") + retry_note(text)
    if note:  # retry once, uncached
        text = (await provider.complete(prompt + note, CoverLetter, use_cache=False)).text.strip()
        if has_arabic(text):
            raise NotEnglish(ARABIC_LETTER)
    text = clean(text)
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf = out_dir / "cover_letter.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(72, 72, page.rect.width - 72, page.rect.height - 72), text,
                        fontsize=11, fontname="helv")  # fmt: skip
    doc.save(str(pdf))
    return text, pdf


async def answer_questions(
    questions: list[Question],
    ctx: Context,
    bank: AnswerBank,
    provider: LLMProvider | None,
    cv: str,
    profile: str,
    job: dict[str, str],
    out_dir: Path,
    *,
    ai_optional: bool = True,
    categories: bool = False,
) -> Resolution:
    """Full resolution; anything required and still unanswered ends in `missing`. `ai_optional`
    False: the AI is asked only for required questions and open text boxes (when nothing has
    told the fields of a page apart, an optional box may be anything). `categories`: general
    questions get an AI category, and a saved answer in the same category is reused at a lower
    similarity bar (fewer AI calls)."""
    with timing.step("answer questions"):
        timing.note(f"{len(questions)} questions")
        return await _answer_questions(
            questions,
            ctx,
            bank,
            provider,
            cv,
            profile,
            job,
            out_dir,
            ai_optional=ai_optional,
            categories=categories,
        )


async def _answer_questions(
    questions: list[Question],
    ctx: Context,
    bank: AnswerBank,
    provider: LLMProvider | None,
    cv: str,
    profile: str,
    job: dict[str, str],
    out_dir: Path,
    *,
    ai_optional: bool,
    categories: bool,
) -> Resolution:
    letter, letter_arabic = "", False
    if provider is not None and any(is_cover_letter(q) for q in questions):
        try:
            letter, pdf = await write_cover_letter(provider, cv, profile, job, out_dir)
            ctx.cover_letter_path = str(pdf)
        except NotEnglish:
            letter_arabic = True  # optional fields stay empty; required ones go to Needs you

    r = resolve_static(questions, ctx)
    if letter_arabic:
        r.missing = [
            Missing(m.question, ARABIC_LETTER, m.sensitive) if is_cover_letter(m.question) else m
            for m in r.missing
        ]
    still_missing = []
    for m in r.missing:  # the user may have answered this exact question before
        if m.sensitive and (value := bank.lookup(m.question, sensitive=True)) is not None:
            r.answers[m.question.key], r.sources[m.question.key] = value, "bank"
        else:
            still_missing.append(m)
    r.missing = still_missing

    for_ai = []
    scopes = {
        q.key: scope_of(q.label, job.get("title", ""), job.get("company", "")) for q in r.pending
    }
    cat_map: dict[str, tuple[str, str]] = {}  # key -> (category, subcategory), general scope only
    if categories and provider is not None:
        general = [
            q for q in r.pending if scopes[q.key] == GENERAL and not is_cover_letter(q)
        ]  # fmt: skip
        if general:
            try:
                cat_map = await classify_questions(provider, general)
            except UsageLimitError:
                raise  # pause the run; the job is retried later instead of parked
            except Exception as e:  # categorisation is an optimisation: never lose the application
                logger.bind(code="classify_failed", params={"error": type(e).__name__}).warning(
                    "question categorization failed: {}", e
                )
    for q in r.pending:
        category = cat_map.get(q.key, ("", ""))[0] or None
        if is_cover_letter(q) and q.kind == "textarea" and letter:
            r.answers[q.key], r.sources[q.key] = letter, "ai"
        elif (value := bank.lookup(q, scope=scopes[q.key], category=category)) is not None:
            r.answers[q.key], r.sources[q.key] = value, "bank"
        elif letter_arabic and is_cover_letter(q):
            if q.required:
                r.missing.append(Missing(q, ARABIC_LETTER))
        elif ai_optional or q.required or q.kind == "textarea":
            for_ai.append(q)
    if provider is not None and for_ai:
        try:
            drafted = await ai_drafts(provider, for_ai, cv, profile, job)
        except UsageLimitError:
            raise  # pause the run; the job is retried later instead of parked
        except Exception as e:  # a bad AI answer must not lose the application
            logger.bind(code="ai_drafts_failed", params={"error": type(e).__name__}).warning(
                "AI drafts failed: {}", e
            )
            drafted = {}
        for q in for_ai:
            if q.key in drafted:
                r.answers[q.key], r.sources[q.key] = drafted[q.key], "ai"
                cat, subcat = cat_map.get(q.key, ("", ""))
                bank.save(
                    q.label,
                    drafted[q.key],
                    "ai",
                    scope=scopes[q.key],
                    category=cat or None,
                    subcategory=subcat or None,
                )
            elif q.required:
                r.missing.append(Missing(q, "not answerable from your CV or profile"))
    else:
        r.missing += [Missing(q, "no saved answer") for q in for_ai if q.required]
    r.pending = []
    return r


_SPACES = re.compile(r"\s+")


def profile_summary(ctx: Context) -> str:
    """Non-sensitive profile facts the AI may use (no salary, visa or demographics)."""
    a = ctx.answers
    facts = {
        "Name": ctx.full_name,
        "Location": a.city or ctx.location,
        "Current company": a.current_company,
        "Current title": a.current_title,
        "Years of experience": a.years_experience,
        "Notice period": a.notice_period,
        "LinkedIn": a.linkedin,
        "GitHub": a.github,
        "Portfolio": a.portfolio,
        "Willing to relocate": a.willing_to_relocate,
        "Open to remote work": True if ctx.open_to_remote else None,
    }
    return "\n".join(f"{k}: {v}" for k, v in facts.items() if v not in (None, ""))
