from collections import Counter
from dataclasses import asdict, dataclass
from itertools import islice, product
import re
from typing import Protocol


STAGES = ("plan", "draft", "review")
LOCALES = ("en", "ja")
TIERS = ("standard", "careful")
ID_PATTERN = re.compile(r"[a-z][a-z0-9-]{0,47}")


def fields(value, *names):
    if not isinstance(value, dict) or value.keys() != set(names):
        raise ValueError("Unexpected or missing fields")


def choice(value, options):
    if value not in options:
        raise ValueError("Unsupported option")
    return value


def string(value, limit):
    if not isinstance(value, str) or not (0 < len(value) <= limit):
        raise ValueError("String is missing or exceeds its size limit")
    if not value.isprintable() or value != value.strip():
        raise ValueError("Use printable text without surrounding whitespace")
    return value


def integer(value, limit):
    if type(value) is not int or not 1 <= value <= limit:
        raise ValueError("Integer outside the allowed range")
    return value


def options(value, allowed):
    if not isinstance(value, list) or not 1 <= len(value) <= len(allowed):
        raise ValueError("Provide a list of supported options")
    for item in value:
        choice(item, allowed)
    if len(value) != len(set(value)):
        raise ValueError("Options must be unique")
    return tuple(value)


def fact_lines(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 20:
        raise ValueError("Provide between 1 and 20 facts")
    lines = tuple(string(line, 320) for line in value)
    if len(set(lines)) != len(lines):
        raise ValueError("Facts must be unique")
    return lines


@dataclass(frozen=True)
class Task:
    title: str
    locale: str
    tier: str
    facts: tuple[str, ...]

    @classmethod
    def parse(cls, value):
        fields(value, "title", "locale", "tier", "facts")
        return cls(
            string(value["title"], 120),
            choice(value["locale"], LOCALES),
            choice(value["tier"], TIERS),
            fact_lines(value["facts"]),
        )


@dataclass(frozen=True)
class Model:
    name: str
    provider: str
    roles: tuple[str, ...]
    locales: tuple[str, ...]
    tier: str
    credits: int

    @classmethod
    def parse(cls, value):
        fields(value, "name", "provider", "roles", "locales", "tier", "credits")
        return cls(
            identifier(value["name"]),
            identifier(value["provider"]),
            options(value["roles"], STAGES),
            options(value["locales"], LOCALES),
            choice(value["tier"], TIERS),
            integer(value["credits"], 1000),
        )


def identifier(value):
    name = string(value, 48)
    if not ID_PATTERN.fullmatch(name):
        raise ValueError("Use lowercase IDs made of letters, digits, and hyphens")
    return name


@dataclass(frozen=True)
class Policy:
    budget: int
    models: tuple[Model, ...]

    @classmethod
    def parse(cls, value):
        fields(value, "budget", "models")
        models = value["models"]
        if not isinstance(models, list) or not 1 <= len(models) <= 16:
            raise ValueError("Provide between 1 and 16 models")
        models = tuple(Model.parse(model) for model in models)
        if len({model.name for model in models}) != len(models):
            raise ValueError("Model IDs must be unique")
        return cls(integer(value["budget"], 1000), models)


@dataclass(frozen=True)
class Review:
    passed: bool
    detail: str


class ProviderUnavailable(Exception):
    """The adapter confirmed that this model could not serve the stage."""


class Provider(Protocol):
    def plan(self, model: Model, task: Task) -> tuple[int, ...]: ...
    def draft(self, model: Model, task: Task, order: tuple[int, ...]) -> tuple[str, ...]: ...
    def review(self, model: Model, task: Task, draft: tuple[str, ...]) -> Review: ...


class OfflineProvider:
    """Deterministically plan, draft, and review supplied release facts."""

    def __init__(self, unavailable=None):
        self.unavailable = unavailable

    def check_availability(self, model):
        if model.name == self.unavailable:
            raise ProviderUnavailable()

    def plan(self, model, task):
        self.check_availability(model)
        return tuple(range(len(task.facts)))

    def draft(self, model, task, order):
        self.check_availability(model)
        return tuple(task.facts[index] for index in order)

    def review(self, model, task, draft):
        self.check_availability(model)
        passed = Counter(draft) == Counter(task.facts)
        detail = "Facts match." if passed else "Facts differ."
        return Review(passed, detail)


@dataclass
class Attempt:
    role: str
    provider: str
    model: str
    credits: int
    outcome: str


def choose_route(stages, task, models, remaining, draft_provider=None):
    eligible = [
        [
            model for model in models
            if role in model.roles and task.locale in model.locales
            and TIERS.index(model.tier) >= TIERS.index(task.tier)
        ]
        for role in stages
    ]

    def routes():
        for sequence in product(*eligible):
            by_role = dict(zip(stages, sequence))
            provider = by_role["draft"].provider if "draft" in by_role else draft_provider
            if by_role["review"].provider == provider:
                continue
            cost = sum(model.credits for model in sequence)
            if cost <= remaining:
                yield cost, tuple(model.name for model in sequence), sequence

    selected = min(routes(), default=None)
    return selected[2] if selected else ()


def run(task, policy, provider: Provider):
    attempts = []
    draft_provider = None
    models = policy.models
    budget_left = policy.budget
    order = ()
    draft = ()
    review_detail = None
    fallback_used = False
    status = "verified"
    reason = "checks-passed"

    for index, role in enumerate(STAGES):
        stages = STAGES[index:]
        while True:
            route = choose_route(stages, task, models, budget_left, draft_provider)
            if not route:
                status, reason = "blocked", "no-eligible-route"
                break
            model = route[0]
            budget_left -= model.credits
            attempt = Attempt(role, model.provider, model.name, model.credits, "completed")
            attempts.append(attempt)
            try:
                if role == "plan":
                    proposed = provider.plan(model, task)
                    order = tuple(islice(proposed, len(task.facts) + 1))
                    if (
                        any(type(entry) is not int for entry in order)
                        or sorted(order) != list(range(len(task.facts)))
                    ):
                        raise ValueError("Invalid plan")
                elif role == "draft":
                    proposed = provider.draft(model, task, order)
                    draft = fact_lines(list(islice(proposed, len(task.facts) + 1)))
                    draft_provider = model.provider
                else:
                    review = provider.review(model, task, draft)
                    if type(review.passed) is not bool:
                        raise ValueError("Invalid review verdict")
                    review_detail = string(review.detail, 320)
                    if not review.passed or draft != tuple(task.facts[index] for index in order):
                        status, reason = "blocked", "checks-failed"
                        attempt.outcome = "rejected"
            except ProviderUnavailable:
                attempt.outcome = "unavailable"
                if not fallback_used:
                    fallback_used = True
                    models = tuple(other for other in models if other.name != model.name)
                    continue
                status, reason = "blocked", "fallback-exhausted"
            except (AttributeError, TypeError, ValueError):
                attempt.outcome = "invalid-output"
                status, reason = "blocked", "invalid-stage-output"
            break
        if status == "blocked":
            break

    return {
        "version": 1,
        "title": task.title,
        "locale": task.locale,
        "status": status,
        "reason": reason,
        "budget": policy.budget,
        "credits_used": policy.budget - budget_left,
        "attempts": [asdict(attempt) for attempt in attempts],
        "draft": list(draft),
        "review": review_detail,
    }


def verified_note_fields(report):
    fields(
        report, "version", "title", "locale", "status", "reason", "budget",
        "credits_used", "attempts", "draft", "review",
    )
    if type(report["version"]) is not int or report["version"] != 1:
        raise ValueError("Unsupported report version")
    if (report["status"], report["reason"]) != ("verified", "checks-passed"):
        raise ValueError("Only verified reports can be exported")
    budget = integer(report["budget"], 1000)
    used = integer(report["credits_used"], budget)
    string(report["review"], 320)

    attempts = report["attempts"]
    if not isinstance(attempts, list) or len(attempts) not in (3, 4):
        raise ValueError("Invalid attempt count")
    completed = []
    unavailable = None
    total = 0
    model_profiles = {}
    for attempt in attempts:
        fields(attempt, "role", "provider", "model", "credits", "outcome")
        if len(completed) == len(STAGES) or attempt["role"] != STAGES[len(completed)]:
            raise ValueError("Invalid stage order")
        credits = integer(attempt["credits"], budget)
        total += credits
        provider = identifier(attempt["provider"])
        model = identifier(attempt["model"])
        if model_profiles.setdefault(model, (provider, credits)) != (provider, credits):
            raise ValueError("Inconsistent model profile")
        if attempt["outcome"] == "unavailable" and unavailable is None:
            unavailable = model
        elif attempt["outcome"] == "completed" and model != unavailable:
            completed.append(provider)
        else:
            raise ValueError("Invalid attempt outcome")
    if len(completed) != len(STAGES) or completed[1] == completed[2] or total != used:
        raise ValueError("Invalid review separation or credit total")

    return (
        choice(report["locale"], LOCALES),
        string(report["title"], 120),
        fact_lines(report["draft"]),
    )
