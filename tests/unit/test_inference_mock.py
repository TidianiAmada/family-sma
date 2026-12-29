"""LLM simulé (ODD v2 SM18 ; J93 (3) ; T-120 ; règle dure 16).

Critères d'acceptation :
- il rend des réponses écrites à l'avance, par empreinte de la requête ou dans l'ordre, y
  compris des sorties invalides, sans les contrôler ;
- pour un run long, une règle de réponse injectée par le test répond à toute requête qu'aucun
  texte écrit ne couvre ;
- une requête sans réponse est une erreur ; ``assert_exhausted`` signale une réponse écrite
  qui n'a pas servi ;
- il ne tire aucun aléa : deux simulés écrits de même rendent à chaque empreinte les mêmes
  réponses, dans l'ordre.
"""

import asyncio

import pytest

from family_abm.core.errors import InferenceError
from family_abm.inference.journal import LLMRequest, LLMResponse, Message
from family_abm.inference.mock import ScriptedLLM


def _request(content: str) -> LLMRequest:
    return LLMRequest(
        model="simulé",
        revision="0",
        thinking=False,
        messages=(Message("user", content),),
        temperature=0.7,
        top_p=0.8,
        top_k=20,
        max_tokens=64,
        seed=1,
        response_schema=None,
    )


def _ask(mock: ScriptedLLM, content: str) -> LLMResponse:
    return asyncio.run(mock(_request(content)))


def test_a_written_text_becomes_a_stopped_response_without_tokens() -> None:
    assert _ask(ScriptedLLM(in_order=("{}",)), "A") == LLMResponse("{}", "stop", 0, 0)


def test_answers_by_fingerprint_follow_their_own_queue() -> None:
    a, b = _request("A").fingerprint(), _request("B").fingerprint()
    mock = ScriptedLLM(by_fingerprint={a: ("a1", "a2"), b: ("b1",)})
    assert [_ask(mock, c).text for c in ("A", "B", "A")] == ["a1", "b1", "a2"]
    mock.assert_exhausted()


def test_answers_in_order_serve_any_request_not_scripted_by_fingerprint() -> None:
    a = _request("A").fingerprint()
    mock = ScriptedLLM(by_fingerprint={a: ("a1",)}, in_order=("x1", "x2"))
    assert [_ask(mock, c).text for c in ("B", "A", "C")] == ["x1", "a1", "x2"]


def test_an_exhausted_fingerprint_does_not_fall_back_to_the_order() -> None:
    a = _request("A").fingerprint()
    mock = ScriptedLLM(by_fingerprint={a: ("a1",)}, in_order=("x1",))
    _ask(mock, "A")
    with pytest.raises(InferenceError, match="simulé"):
        _ask(mock, "A")


def test_the_injected_rule_answers_what_no_written_text_covers() -> None:
    mock = ScriptedLLM(in_order=("écrit",), rule=lambda r: r.messages[-1].content.upper())
    assert [_ask(mock, c).text for c in ("a", "b", "c")] == ["écrit", "B", "C"]


def test_the_rule_may_return_a_full_response() -> None:
    response = LLMResponse("{", "length", 12, 64)
    assert _ask(ScriptedLLM(rule=lambda r: response), "A") == response


def test_an_invalid_output_is_returned_as_written() -> None:
    assert _ask(ScriptedLLM(in_order=("pas du JSON",)), "A").text == "pas du JSON"


def test_a_request_without_answer_is_an_error() -> None:
    with pytest.raises(InferenceError, match="simulé"):
        _ask(ScriptedLLM(), "A")


def test_assert_exhausted_reports_an_unused_written_answer() -> None:
    a = _request("A").fingerprint()
    for mock in (ScriptedLLM(in_order=("x",)), ScriptedLLM(by_fingerprint={a: ("a1",)})):
        with pytest.raises(InferenceError, match="non servie"):
            mock.assert_exhausted()


def test_the_mock_keeps_the_requests_it_received_in_order() -> None:
    mock = ScriptedLLM(rule=lambda r: "ok")
    for content in ("A", "B"):
        _ask(mock, content)
    assert mock.requests == (_request("A"), _request("B"))


def test_answers_by_fingerprint_do_not_depend_on_the_order_of_other_requests() -> None:
    """Deux simulés écrits de même rendent à chaque empreinte la même suite de réponses, dans
    quelque ordre que leur arrivent des requêtes d'empreintes différentes."""
    scripts = {_request(c).fingerprint(): (f"{c}1", f"{c}2") for c in "AB"}
    first, second = ScriptedLLM(by_fingerprint=scripts), ScriptedLLM(by_fingerprint=scripts)
    answers_first = [(c, _ask(first, c).text) for c in "AABB"]
    answers_second = [(c, _ask(second, c).text) for c in "BABA"]
    assert sorted(answers_first) == sorted(answers_second)
