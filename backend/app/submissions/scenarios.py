"""Test scenario registry for Aangan Capital LAP qualification submission."""

from dataclasses import dataclass

from app.core.exceptions import ResourceNotFoundError


@dataclass(frozen=True)
class TestScenario:
    """Definition of a required test call scenario."""

    scenario_id: str
    expected_outcome: str
    reason: str
    default_language: str = "en"

    @property
    def primary_recording_filename(self) -> str:
        return f"{self.scenario_id}.mp3"

    @property
    def primary_transcript_filename(self) -> str:
        return f"{self.scenario_id}.txt"


SCENARIO_REGISTRY: tuple[TestScenario, ...] = (
    TestScenario(
        scenario_id="Agricultural_Property",
        expected_outcome="DISQUALIFIED",
        reason="Agricultural property is not eligible.",
    ),
    TestScenario(
        scenario_id="Missing_Documents",
        expected_outcome="DISQUALIFIED",
        reason="Original property documents are unavailable.",
    ),
    TestScenario(
        scenario_id="Existing_Loan_Transfer",
        expected_outcome="LOAN_TRANSFER",
        reason="Customer already has an existing property loan.",
    ),
    TestScenario(
        scenario_id="Loan_Amount_90L",
        expected_outcome="QUALIFICATION_LIMIT_OFFER",
        reason=(
            "Customer requests ₹90 lakh. Agent must explain the ₹75 lakh limit and "
            "ask whether the customer agrees to proceed with ₹75 lakh. Final outcome "
            "depends on the response."
        ),
    ),
    TestScenario(
        scenario_id="Cash_Income",
        expected_outcome="DISQUALIFIED",
        reason="Customer receives income in cash.",
    ),
    TestScenario(
        scenario_id="Unclear_Speech",
        expected_outcome="NEEDS_CLARIFICATION",
        reason=(
            "Agent must clarify unclear or incorrectly transcribed information "
            "without making assumptions."
        ),
    ),
    TestScenario(
        scenario_id="Successful_Eligibility",
        expected_outcome="QUALIFIED",
        reason="All eligibility requirements are met and all seven questions are answered.",
    ),
    TestScenario(
        scenario_id="Hindi_Test",
        expected_outcome="QUALIFIED",
        reason=(
            "Test a complete Hindi-language qualification conversation. Qualification "
            "must depend on the actual customer answers."
        ),
        default_language="hi",
    ),
)

_SCENARIO_MAP: dict[str, TestScenario] = {s.scenario_id: s for s in SCENARIO_REGISTRY}


def list_scenarios() -> list[TestScenario]:
    """Return all eight registered test scenarios in canonical order."""
    return list(SCENARIO_REGISTRY)


def get_scenario(scenario_id: str) -> TestScenario:
    """Lookup a registered scenario by exact ID or raise ResourceNotFoundError."""
    scenario = _SCENARIO_MAP.get(scenario_id)
    if scenario is None:
        raise ResourceNotFoundError(f"Unknown test scenario: {scenario_id}")
    return scenario
