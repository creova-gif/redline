"""ATS outcome calibration — the ``/ee`` recruit-in-public tier.

Compares deterministic ``ScoreReport`` outputs against downstream hiring
decisions to measure whether the rubric's signal tracks real outcomes.
Deterministic, evidence-preserving, and gated on
``Feature.ATS_CALIBRATION``. Inputs carry a ``result_tag`` so pilot and
production calibration never masquerade as synthetic.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from ee.license import Feature, License, require_feature
from src.schemas import ResultTag, RubricDimension, SchemaError, ScoreReport


class Decision(str, Enum):
    HIRED = "hired"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Outcome:
    """An ATS-reported hiring decision for one assessment."""

    assessment_id: str
    decision: Decision
    at: str

    def __post_init__(self) -> None:
        if not self.assessment_id or not self.at:
            raise SchemaError("outcome requires assessment_id and at")
        if not isinstance(self.decision, Decision):
            raise SchemaError("decision must be a Decision")


@dataclass(frozen=True)
class CalibrationReport:
    """How well rubric scores separated hired from rejected."""

    result_tag: ResultTag
    n_outcomes: int
    n_matched: int
    mean_score_hired: float
    mean_score_rejected: float
    threshold: float
    threshold_accuracy: float

    def __post_init__(self) -> None:
        if not isinstance(self.result_tag, ResultTag):
            raise SchemaError("calibration report requires a ResultTag")


def _mean(scores: list[float]) -> float:
    return sum(scores) / len(scores) if scores else 0.0


def calibrate(
    reports: Iterable[ScoreReport],
    outcomes: Iterable[Outcome],
    license: License | None,
    *,
    result_tag: ResultTag,
    threshold: float = 0.5,
) -> CalibrationReport:
    """Match score reports to outcomes and compute separation metrics.

    ``threshold`` applies to the mean of the three rubric dimensions:
    mean >= threshold predicts HIRED.
    """
    require_feature(license, Feature.ATS_CALIBRATION)
    if not (0.0 <= threshold <= 1.0):
        raise SchemaError("threshold must be in [0, 1]")
    by_assessment = {r.assessment_id: r for r in reports}
    hired_scores: list[float] = []
    rejected_scores: list[float] = []
    matched = correct = 0
    n = 0
    for o in outcomes:
        n += 1
        report = by_assessment.get(o.assessment_id)
        if report is None:
            continue
        matched += 1
        dims = {s.dimension for s in report.scores}
        if dims != set(RubricDimension):
            continue
        mean = _mean([s.score for s in report.scores])
        (hired_scores if o.decision is Decision.HIRED else rejected_scores).append(mean)
        predicted = Decision.HIRED if mean >= threshold else Decision.REJECTED
        if predicted is o.decision:
            correct += 1
    return CalibrationReport(
        result_tag=result_tag,
        n_outcomes=n,
        n_matched=matched,
        mean_score_hired=round(_mean(hired_scores), 6),
        mean_score_rejected=round(_mean(rejected_scores), 6),
        threshold=threshold,
        threshold_accuracy=round(correct / matched, 6) if matched else 0.0,
    )
