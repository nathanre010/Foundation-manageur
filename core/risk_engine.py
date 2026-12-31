from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RiskSignal:
    code: str
    points: int
    explanation: str


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    score: int
    level: str
    explanations: tuple[str, ...]


def assess_risk(signals: list[RiskSignal]) -> RiskAssessment:
    """Calcule un niveau explicable; ce résultat ne déclenche aucune sanction."""
    score = min(100, sum(max(0, signal.points) for signal in signals))
    if score >= 75:
        level = "critical"
    elif score >= 50:
        level = "high"
    elif score >= 25:
        level = "elevated"
    else:
        level = "low"
    explanations = tuple(signal.explanation for signal in signals if signal.points > 0)
    return RiskAssessment(score=score, level=level, explanations=explanations)
