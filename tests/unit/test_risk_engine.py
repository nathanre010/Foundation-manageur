from core.risk_engine import RiskSignal, assess_risk


def test_risk_assessment_is_explainable_and_never_exceeds_one_hundred() -> None:
    assessment = assess_risk(
        [
            RiskSignal("join_burst", 50, "Arrivées nombreuses sur une courte période."),
            RiskSignal("new_accounts", 40, "Plusieurs comptes viennent d'être créés."),
            RiskSignal("negative", -10, "Aucun point ne doit être soustrait."),
        ]
    )

    assert assessment.score == 90
    assert assessment.level == "critical"
    assert assessment.explanations == (
        "Arrivées nombreuses sur une courte période.",
        "Plusieurs comptes viennent d'être créés.",
    )


def test_empty_signal_list_has_low_risk() -> None:
    assessment = assess_risk([])

    assert assessment.score == 0
    assert assessment.level == "low"
    assert assessment.explanations == ()
