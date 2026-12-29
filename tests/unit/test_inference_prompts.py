"""Gabarits et prompts de ``LLMMind`` (ODD v2 SM18, bloc D ; J94, J95 (3), (4), J98, J99 ;
T-122, T-121).

Critères d'acceptation :
- les gabarits sont dans ``config/prompts/`` et validés à la lecture : emplacements exacts, un
  gabarit par domaine délibéré, par variante, par option, par type d'erreur ; un gabarit mal
  écrit est refusé au chargement ;
- deux messages : le rôle générique (J95 (3)), puis, dans l'ordre, la consigne du domaine et le
  sens des options dans l'ordre montré, la perception, la situation montrée, la liste au cadre
  neutre suivie de la phrase du statu quo (J94 (1)), la consigne de sortie : la raison puis le
  choix, ou, pour la demande, la raison puis un niveau par poste (J99 (1)) ;
- la situation montrée est le JSON canonique à deux changements près : projections regroupées
  pour l'allocation (J95 (4)), écart au revenu actuel pour l'usage du temps (J98 (4)) ;
- la consigne des soins dit si le malade est le délibérant (J94 (2) (iii)) ; celle de
  l'allocation dit le sens de ``priority`` (J94 (2) (ii)) ;
- la reprise ajoute la réponse invalide et un message qui nomme l'erreur, sans clé ni
  emplacement, le même pour tous les domaines (J98 (3), J99 (1)) ;
- une situation illisible, une liste présentée vide, avec un doublon ou un statu quo hors de la
  liste, une allocation à structure libre (bras B et C, sans gabarit) sont refusées, avec le
  pas, le délibérant et le domaine ;
- toute situation du run de référence en bras A se met en prompt.
"""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.conftest import CONFIG_DIR

from family_abm.config.inference import PromptTemplates, Variant, placeholders
from family_abm.config.loader import load_config
from family_abm.core.errors import ConfigError, InferenceError
from family_abm.core.types import DecisionDomain, OutputFault
from family_abm.inference.journal import ASSISTANT, SYSTEM, USER, canonical_json
from family_abm.inference.prompts import build_prompt, retry_messages, shown_situation
from family_abm.minds.situation_json import to_canonical_json
from family_abm.model.deliberation import DeliberationRequest, resolve_together
from family_abm.model.family_model import FamilyModel
from family_abm.protocol.plans import Plan


@pytest.fixture(scope="module")
def templates() -> PromptTemplates:
    return load_config(CONFIG_DIR).prompts


def _situation(
    domain: str, options: Sequence[str], status_quo: Sequence[str] = (), **fields: Any
) -> str:
    content = {
        "domain": domain,
        "presented": {"options": list(options), "status_quo": list(status_quo)},
        "percept": {"person_id": "h0000-p1", "step": 7},
        **fields,
    }
    return canonical_json(content)


TIME_USE_MENU = {
    "current": "full",
    "current_income": "76277.19",
    "entries": [
        {"option": "full", "income": "76277.19", "studying": False},
        {"option": "rest", "income": "0.00", "studying": False},
        {"option": "reduced", "income": "38138.60", "studying": False},
    ],
}


def _user(prompt_messages: Sequence[Any]) -> str:
    return str(prompt_messages[1].content)


# --- messages


def test_two_messages_the_generic_role_then_the_deliberation(templates: PromptTemplates) -> None:
    prompt = build_prompt(
        templates, _situation("demand", ["norm", "asp", "sub"], ["norm"], menu={})
    )
    assert [m.role for m in prompt.messages] == [SYSTEM, USER]
    assert prompt.messages[0].content == templates.system
    assert prompt.domain is DecisionDomain.DEMAND
    assert prompt.options == ("norm", "asp", "sub")


def test_the_blocks_of_the_deliberation_come_in_order(templates: PromptTemplates) -> None:
    situation = _situation("demand", ["norm", "asp", "sub"], ["norm"], menu={})
    user = _user(build_prompt(templates, situation).messages)
    demand = templates.domains[DecisionDomain.DEMAND]
    blocks = [
        demand.instructions[Variant.DEFAULT],
        templates.glossary.sentence.split("{")[0],
        templates.perception,
        shown_situation(situation),
        templates.listing.split("{")[0],
        templates.status_quo.one[DecisionDomain.DEMAND].split("{")[0],
        templates.output.instruction.split("{")[0],
    ]
    positions = [user.index(block) for block in blocks]
    assert positions == sorted(positions)


def test_options_are_listed_and_explained_in_the_order_shown(templates: PromptTemplates) -> None:
    user = _user(
        build_prompt(templates, _situation("demand", ["asp", "sub", "norm"], menu={})).messages
    )
    meanings = templates.domains[DecisionDomain.DEMAND].options
    lines = [templates.option_line.format(option=o) for o in ("asp", "sub", "norm")]
    assert "\n".join(lines) in user
    explained = [user.index(f"`{o}` {meanings[o]}") for o in ("asp", "sub", "norm")]
    assert explained == sorted(explained)


def test_a_status_quo_is_named_by_the_sentence_of_its_domain(templates: PromptTemplates) -> None:
    words = templates.status_quo
    one = _user(
        build_prompt(
            templates, _situation("time_use", ["full", "rest"], ["full"], menu=TIME_USE_MENU)
        ).messages
    )
    label = words.label.format(option="full")
    assert words.one[DecisionDomain.TIME_USE].format(labels=label) in one
    two = _user(
        build_prompt(
            templates, _situation("demand", ["sub", "norm"], ["sub", "norm"], menu={})
        ).messages
    )
    labels = words.last_separator.join(words.label.format(option=o) for o in ("sub", "norm"))
    assert words.two[DecisionDomain.DEMAND].format(labels=labels) in two
    none = _user(build_prompt(templates, _situation("demand", ["sub", "norm"], menu={})).messages)
    assert not any(s.split("{")[0] in none for s in words.one.values())


def test_a_status_quo_without_a_sentence_is_refused(templates: PromptTemplates) -> None:
    with pytest.raises(InferenceError, match="statu quo de 2 options"):
        build_prompt(
            templates,
            _situation("time_use", ["full", "rest"], ["full", "rest"], menu=TIME_USE_MENU),
        )
    with pytest.raises(InferenceError, match="statu quo de 3 options"):
        build_prompt(
            templates, _situation("demand", ["sub", "norm", "asp"], ["sub", "norm", "asp"], menu={})
        )


def test_an_option_without_meaning_is_refused(templates: PromptTemplates) -> None:
    with pytest.raises(InferenceError, match="options sans sens"):
        build_prompt(templates, _situation("demand", ["norm", "max"], menu={}))


def test_the_output_instruction_asks_for_the_reason_then_the_choice(
    templates: PromptTemplates,
) -> None:
    prompt = build_prompt(templates, _situation("enrollment", ["enroll", "not_enroll"], menu={}))
    output = templates.output
    assert output.instruction.format(reason=output.reason, choice=output.choice) in _user(
        prompt.messages
    )
    assert (prompt.reason_key, prompt.choice_keys) == (output.reason, (output.choice,))


def test_the_demand_asks_for_the_reason_then_one_level_per_item(
    templates: PromptTemplates,
) -> None:
    """J99 (1) : un niveau pour l'alimentation et un pour les autres besoins."""
    prompt = build_prompt(templates, _situation("demand", ["norm", "sub"], menu={}))
    output, demand = templates.output, templates.output.demand
    instruction = demand.instruction.format(
        reason=output.reason, food=demand.food, other=demand.other
    )
    user = _user(prompt.messages)
    assert instruction in user
    assert output.instruction.format(reason=output.reason, choice=output.choice) not in user
    assert (prompt.reason_key, prompt.choice_keys) == (output.reason, (demand.food, demand.other))


# --- corrections des gabarits (J94 (2))


def test_the_care_instructions_say_whether_the_patient_is_the_deliberant(
    templates: PromptTemplates,
) -> None:
    care = templates.domains[DecisionDomain.CARE].instructions
    own = _situation("care", ["seek", "postpone"], menu={"patient": "h0000-p1"})
    minor = _situation("care", ["seek", "postpone"], menu={"patient": "h0000-p5"})
    assert care[Variant.SELF] in _user(build_prompt(templates, own).messages)
    assert care[Variant.OTHER] not in _user(build_prompt(templates, own).messages)
    assert care[Variant.OTHER] in _user(build_prompt(templates, minor).messages)


def test_the_allocation_instructions_say_what_priority_orders(templates: PromptTemplates) -> None:
    text = templates.domains[DecisionDomain.ALLOCATION].instructions[Variant.DEFAULT]
    assert "`priority` règle seulement l'ordre dans lequel les frais d'études des élèves" in text
    assert "`projections`" in text


def test_time_use_entries_carry_their_income_change() -> None:
    shown = json.loads(
        shown_situation(_situation("time_use", ["full", "rest", "reduced"], menu=TIME_USE_MENU))
    )
    changes = {e["option"]: e["income_change"] for e in shown["menu"]["entries"]}
    assert changes == {"full": "0.00", "rest": "-76277.19", "reduced": "-38138.59"}


def test_the_income_change_is_defined_when_the_current_income_is_nil() -> None:
    menu = {
        "current": "search",
        "current_income": "0.00",
        "entries": [
            {"option": "search", "income": "0.00"},
            {"option": "subsistence", "income": "12500.50"},
        ],
    }
    shown = json.loads(
        shown_situation(_situation("time_use", ["search", "subsistence"], menu=menu))
    )
    assert [e["income_change"] for e in shown["menu"]["entries"]] == ["0.00", "12500.50"]


def _outlook(option: str, months: list[dict[str, float]]) -> dict[str, Any]:
    return {"option_id": option, "structure": {"tiering": option}, "months": months}


A, B = [{"reserve_months": 1.5}], [{"reserve_months": 0.5}]


def test_each_distinct_projection_is_shown_once_with_its_options() -> None:
    outlooks = [_outlook("G6", A), _outlook("G4", B), _outlook("G1", A), _outlook("G3", B)]
    situation = _situation("allocation", ["G6", "G4", "G1", "G3"], outlooks=outlooks)
    shown = json.loads(shown_situation(situation))
    assert shown["projections"] == [
        {"options": ["G6", "G1"], "months": A},
        {"options": ["G4", "G3"], "months": B},
    ]
    assert shown["outlooks"] == [
        {"option_id": o, "structure": {"tiering": o}} for o in ("G6", "G4", "G1", "G3")
    ]


def test_projections_are_equal_only_if_identical() -> None:
    almost = [{"reserve_months": 1.5000000000000002}]
    situation = _situation(
        "allocation", ["G6", "G1"], outlooks=[_outlook("G6", A), _outlook("G1", almost)]
    )
    assert len(json.loads(shown_situation(situation))["projections"]) == 2


@given(st.lists(st.sampled_from([A, B, [{"reserve_months": 0}]]), min_size=1, max_size=8))
def test_grouping_keeps_every_option_once_in_the_order_presented(months: list[Any]) -> None:
    options = [f"G{i}" for i in range(len(months))]
    situation = _situation(
        "allocation",
        options,
        outlooks=[_outlook(o, m) for o, m in zip(options, months, strict=True)],
    )
    projections = json.loads(shown_situation(situation))["projections"]
    shown = [o for p in projections for o in p["options"]]
    assert sorted(shown) == sorted(options)
    firsts = [options.index(p["options"][0]) for p in projections]
    assert firsts == sorted(firsts)
    assert len({canonical_json(p["months"]) for p in projections}) == len(projections)
    for p in projections:
        assert p["options"] == sorted(p["options"], key=options.index)
        assert all(months[options.index(o)] == p["months"] for o in p["options"])


def test_the_other_domains_are_shown_as_written() -> None:
    for domain in ("demand", "care", "enrollment"):
        situation = _situation(domain, ["x"], menu={"patient": "h0000-p1"})
        assert shown_situation(situation) == situation


def test_an_added_field_must_not_exist_already() -> None:
    menu = {
        **TIME_USE_MENU,
        "entries": [{"option": "full", "income": "1.00", "income_change": "0.00"}],
    }
    with pytest.raises(InferenceError, match="income_change"):
        shown_situation(_situation("time_use", ["full"], menu=menu))
    with pytest.raises(InferenceError, match="projections"):
        shown_situation(
            _situation("allocation", ["G6"], outlooks=[_outlook("G6", A)], projections=[])
        )


# --- reprise


def test_the_retry_adds_the_invalid_answer_and_names_the_fault(templates: PromptTemplates) -> None:
    prompt = build_prompt(templates, _situation("demand", ["norm"], menu={}))
    messages = retry_messages(templates, prompt, '{"choix":"max"}', OutputFault.NOT_IN_LIST)
    assert messages[:2] == prompt.messages
    assert (messages[2].role, messages[2].content) == (ASSISTANT, '{"choix":"max"}')
    fault = templates.retry.faults[OutputFault.NOT_IN_LIST]
    assert (messages[3].role, messages[3].content) == (
        USER,
        templates.retry.message.format(fault=fault),
    )


def test_the_retry_is_the_same_for_every_domain(templates: PromptTemplates) -> None:
    """J99 (1) : le message de la reprise ne nomme aucune clé, et vaut pour la demande à trois
    clés comme pour les autres domaines."""
    demand = build_prompt(templates, _situation("demand", ["norm", "sub"], menu={}))
    enrollment = build_prompt(templates, _situation("enrollment", ["enroll"], menu={}))
    for fault in OutputFault:
        corrections = {
            retry_messages(templates, prompt, "{}", fault)[-1].content
            for prompt in (demand, enrollment)
        }
        (correction,) = corrections
        assert "{" not in correction
        assert f"`{templates.output.reason}`" not in correction


# --- situations refusées


@pytest.mark.parametrize(
    ("situation", "message"),
    [
        ("pas du JSON", "pas du JSON"),
        ("[1, 2]", "pas un objet"),
        (canonical_json({"percept": {"step": 7}}), "illisible.*'domain'"),
        (
            _situation("demand", ["norm"], menu={}).replace('"domain":"demand"', '"domain":"vote"'),
            "illisible",
        ),
        (canonical_json({"domain": "demand", "percept": {}}), "illisible.*'presented'"),
        (_situation("demand", ["norm"], menu={}).replace('["norm"]', '"norm"'), "liste de textes"),
        (_situation("demand", ["norm"], menu={}).replace('["norm"]', "[null]"), "liste de textes"),
        (_situation("care", ["seek", "postpone"], menu={}), "illisible.*'patient'"),
        (
            _situation("time_use", ["full"], menu={"current_income": None, "entries": []}),
            "illisible",
        ),
        (
            _situation("time_use", ["full"], menu={"current_income": "1,5", "entries": []}),
            "illisible",
        ),
    ],
)
def test_an_unreadable_situation_is_refused_with_its_context(
    templates: PromptTemplates, situation: str, message: str
) -> None:
    with pytest.raises(InferenceError, match=message):
        build_prompt(templates, situation)


def test_the_error_names_the_step_the_deliberant_and_the_domain(templates: PromptTemplates) -> None:
    with pytest.raises(InferenceError, match="^pas 7, h0000-p1, care : situation illisible"):
        build_prompt(templates, _situation("care", ["seek"], menu={}))


@pytest.mark.parametrize(
    ("options", "status_quo", "message"),
    [
        ([], [], "vides ou en double"),
        (["norm", "sub", "norm"], [], "vides ou en double"),
        (["norm", "sub"], ["asp"], "hors des options"),
        (["norm", "sub"], ["sub", "sub"], "hors des options"),
    ],
)
def test_the_presented_list_is_checked(
    templates: PromptTemplates, options: list[str], status_quo: list[str], message: str
) -> None:
    with pytest.raises(InferenceError, match=message):
        build_prompt(templates, _situation("demand", options, status_quo, menu={}))


def test_a_free_structure_has_no_template_yet(templates: PromptTemplates) -> None:
    """Bras B et C de M2 : en attente du bras principal (J92 ⚑ (b), J98)."""
    situation = _situation("allocation", ["G6"], outlooks=[_outlook("G6", A)], free_structure=True)
    with pytest.raises(InferenceError, match="structure libre"):
        build_prompt(templates, situation)
    reference = _situation("allocation", ["G6"], outlooks=[_outlook("G6", A)], free_structure=False)
    assert build_prompt(templates, reference).options == ("G6",)


# --- validation des gabarits


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        ("prompts.user", "{instructions} {situation} {listing} {output}", "perception"),
        ("prompts.listing", "{options} {extra}", "extra"),
        ("prompts.system", "Vous êtes {persona}.", "accolade"),
        ("prompts.domains.care.instructions", {"default": "Décision."}, "variantes"),
        ("prompts.domains.demand.options", {"sub": "a", "norm": "b"}, "options"),
        ("prompts.status_quo.two", {"demand": "{labels}", "care": "{labels}"}, "deux niveaux"),
        ("prompts.retry.faults", {"not_json": "x"}, "erreurs"),
        ("prompts.output.choice", "raison", "même clé"),
        ("prompts.system", "Répondez par {{json}}.", "accolade"),
        ("prompts.domains.demand.options.norm", "le niveau {normal}", "accolade"),
        ("prompts.listing", "{options:>{width}}", "format"),
        ("prompts.option_line", "- {option!r}", "format"),
        ("prompts.listing", "{options} }", "listing"),
        ("prompts.retry.faults.keys", "Clés {reason} et {choice}", "accolade"),
        ("prompts.output.demand.food", "raison", "trois clés"),
        ("prompts.output.demand.other", "alimentation", "trois clés"),
        ("prompts.output.demand.instruction", "{reason} {food}", "emplacements"),
        ("prompts.output.demand.instruction", "{reason} {food} {other} {choice}", "emplacements"),
    ],
)
def test_an_ill_formed_template_is_refused_when_loaded(
    path: str, value: object, message: str
) -> None:
    with pytest.raises(ConfigError, match=message):
        load_config(CONFIG_DIR, {path: value})


def test_placeholders_ignore_escaped_braces() -> None:
    assert placeholders('{{"{reason}": "…"}} {choice}') == {"reason", "choice"}


# --- run de référence


def test_every_situation_of_the_reference_run_becomes_a_prompt() -> None:
    """Douze mois du témoin en bras A, plus le mois des inscriptions : chaque situation remise
    se met en prompt, et la situation montrée ne diffère de la forme écrite que par les deux
    changements."""
    config = load_config(CONFIG_DIR, {"household.allocation.choice_set": "reference"})
    seen: dict[DecisionDomain, int] = {}
    templates = config.prompts

    async def resolver(requests: Sequence[DeliberationRequest]) -> list[Plan]:
        for request in requests:
            written = to_canonical_json(request.situation)
            prompt = build_prompt(templates, written)
            assert prompt.options == request.situation.presented.options
            shown = json.loads(shown_situation(written))
            original = json.loads(written)
            if prompt.domain is DecisionDomain.ALLOCATION:
                shown.pop("projections")
                original["outlooks"] = [
                    {k: v for k, v in o.items() if k != "months"} for o in original["outlooks"]
                ]
            if prompt.domain is DecisionDomain.TIME_USE:
                for entry in shown["menu"]["entries"]:
                    entry.pop("income_change")
            assert shown == original
            seen[prompt.domain] = seen.get(prompt.domain, 0) + 1
        return await resolve_together(requests)

    with FamilyModel(config, resolver=resolver) as model:
        for _ in range(13):
            model.step()
    assert set(seen) == {
        DecisionDomain.TIME_USE,
        DecisionDomain.DEMAND,
        DecisionDomain.CARE,
        DecisionDomain.ALLOCATION,
        DecisionDomain.ENROLLMENT,
    }
