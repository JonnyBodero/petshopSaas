import pytest

from app.services.appointment_service import is_valid_appointment_transition

STATUSES = ("agendado", "em_atendimento", "concluido", "cancelado")

ALLOWED_TRANSITIONS = {
    ("agendado", "em_atendimento"),
    ("em_atendimento", "concluido"),
    ("agendado", "cancelado"),
    ("em_atendimento", "cancelado"),
}


@pytest.mark.parametrize(("current", "target"), sorted(ALLOWED_TRANSITIONS))
def test_allowed_status_transitions(current: str, target: str) -> None:
    assert is_valid_appointment_transition(current, target) is True


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (current, target)
        for current in STATUSES
        for target in STATUSES
        if (current, target) not in ALLOWED_TRANSITIONS
    ],
)
def test_rejected_status_transitions_including_terminals_and_jumps(
    current: str, target: str
) -> None:
    assert is_valid_appointment_transition(current, target) is False


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("concluido", "agendado"),
        ("concluido", "em_atendimento"),
        ("concluido", "cancelado"),
        ("concluido", "concluido"),
        ("cancelado", "agendado"),
        ("cancelado", "em_atendimento"),
        ("cancelado", "concluido"),
        ("cancelado", "cancelado"),
        ("agendado", "concluido"),
        ("agendado", "agendado"),
        ("em_atendimento", "agendado"),
        ("em_atendimento", "em_atendimento"),
    ],
)
def test_terminal_states_same_state_and_skips_are_rejected(current: str, target: str) -> None:
    assert is_valid_appointment_transition(current, target) is False


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("desconhecido", "em_atendimento"),
        ("agendado", "desconhecido"),
        ("", "cancelado"),
    ],
)
def test_unknown_statuses_are_rejected(current: str, target: str) -> None:
    assert is_valid_appointment_transition(current, target) is False
