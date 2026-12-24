"""T-129 : essai hors moteur de Qwen3-8B sur des situations du témoin (J91).

Pour chaque situation tirée par ``prepare.py``, chaque reformulation du prompt (R1, R2, R3) et
chaque condition du protocole (``docs/essais/essai_llm_T129.md``), construit le prompt à partir
des gabarits de ``prompts/``, demande au modèle une sortie contrainte par un schéma JSON et
journalise chaque appel : messages, paramètres, graine, réponse, empreintes, jetons, durée.
Aucun appel n'est repris : la validité se mesure au premier essai.

Conditions :
- bras ``reference`` (tous les domaines) : A, liste dans l'ordre présenté par le monde, graine a ;
  B, même ordre, graine b ; R, liste renversée, graine r (une graine propre : à graine égale, le
  moteur V0 tire le même bruit, et A et R seraient couplés quand A et B ne le sont pas). En R,
  tout ce qui suit l'ordre de la liste est renversé avec elle : la liste à puces, la phrase qui
  donne le sens des options et, dans le JSON canonique, ``presented.options``, ``menu.entries``
  (une entrée par option) et ``outlooks`` ; le contenu ne change pas (J91 (4)) ;
- bras ``free`` (allocation à structure libre) : A et B ;
- ``L`` : quelques appels un par un (R1, ordre présenté), pour la durée d'un appel isolé ; les
  situations sont tirées dans chaque domaine avec une graine déclarée (``LATENCY_SEED``).

Hors moteur : aucun code de ``src/`` n'est importé, aucun test du moteur ne l'appelle (règle
dure 16) ; le journal tient lieu de celui de ``inference/client.py`` (règle dure 15), qui
n'existe pas encore (T-120, T-122).

Usage ::

    python spike.py --situations data/situations_T129.jsonl --prompts prompts --out out \
        --backend vllm --model <chemin du modèle>
    python spike.py ... --backend dry      # à blanc, sans modèle (vérification locale)
"""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import random
import statistics
import time
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPHRASINGS = ("R1", "R2", "R3")
LEVELS = ["sub", "norm", "asp"]
PRIORITIES = ["younger_first", "eldest_first", "proportional"]
# Réglages recommandés pour Qwen3 sans mode réflexion (carte du modèle, « Best Practices »).
SAMPLING: dict[str, float | int] = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0}
MAX_TOKENS = {"reference": 384, "free": 1024}
CONDITIONS = {"reference": ("A", "B", "R"), "free": ("A", "B")}
SEED_TAG = {"A": "a", "B": "b", "R": "r", "L": "l"}
ENGINE_SEED = 0  # graine du moteur vLLM ; chaque appel porte en outre sa propre graine
LATENCY_SEED = 129  # tirage des situations des appels isolés
PREFIX_CACHING = (
    False  # un cache de préfixes gonflerait le débit des lots (A et B ont le même prompt)
)


@dataclass(frozen=True)
class Call:
    """Un appel au modèle."""

    item: dict[str, Any]
    arm: str
    rephrasing: str
    condition: str
    seed: int
    options: tuple[str, ...]  # dans l'ordre montré
    situation_sha256: str  # du JSON montré
    messages: tuple[dict[str, str], ...]
    schema: dict[str, Any]
    members: tuple[str, ...]  # membres du foyer (bras free)


# --- gabarits


class Prompts:
    """Gabarits provisoires de ``prompts/`` (français), lus une fois, avec leurs empreintes."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.digests: dict[str, str] = {}
        self.system = {r: self._read(f"systeme_{r}.md").strip() for r in REPHRASINGS}
        self.user = self._read("utilisateur.md")
        self.listing = self._read("liste.md")
        self.status_quo = self._lines("statu_quo.md")
        self.perception = self._read("perception.md").strip()
        self.output = {
            "reference": self._read("sortie.md").strip(),
            "free": self._read("sortie_libre.md").strip(),
        }
        names = ("time_use", "demand", "care", "allocation", "enrollment", "allocation_libre")
        self.domain = {n: self._read(f"domaines/{n}.md").strip() for n in names}
        self.option_sentence = self._read("options.md").strip()
        self.glossary = {
            n: self._glossary(f"domaines/{n}.options.md")
            for n in ("time_use", "demand", "care", "enrollment")
        }

    def _read(self, name: str) -> str:
        data = (self.folder / name).read_bytes()
        self.digests[name] = hashlib.sha256(data).hexdigest()
        return data.decode("utf-8")

    def _lines(self, name: str) -> dict[str, str]:
        """Fichier d'une ligne ``clé : texte`` par entrée."""
        lines = [line for line in self._read(name).splitlines() if line.strip()]
        return dict(line.split(" : ", 1) for line in lines)

    def _glossary(self, name: str) -> dict[str, str]:
        """Sens de chaque option du domaine, une ligne ``option : sens`` par option."""
        return self._lines(name)

    def described(self, domain: str, options: Sequence[str]) -> str:
        """Phrase qui donne le sens des options présentées, dans l'ordre montré ; vide pour
        l'allocation, dont les options sont des structures décrites champ par champ."""
        glossary = self.glossary.get(domain)
        if glossary is None:
            return ""
        missing = [o for o in options if o not in glossary]
        if missing:
            raise SystemExit(f"options sans sens dans domaines/{domain}.options.md : {missing}")
        parts = " ; ".join(f"`{o}` {glossary[o]}" for o in options)
        return self.option_sentence.format(descriptions=parts)

    def messages(
        self, item: dict[str, Any], arm: str, rephrasing: str, options: Sequence[str]
    ) -> tuple[dict[str, str], ...]:
        listing = self.listing.format(options="\n".join(f"- {o}" for o in options)).strip()
        status_quo = item["status_quo"]
        if status_quo:
            labels = [f"« {label} »" for label in status_quo]
            joined = labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " et " + labels[-1]
            key = item["domain"] if len(labels) == 1 else f"{item['domain']}/{len(labels)}"
            listing += "\n" + self.status_quo[key].format(etiquettes=joined)
        domain = "allocation_libre" if arm == "free" else item["domain"]
        consigne = "\n\n".join(
            p for p in (self.domain[domain], self.described(domain, options)) if p
        )
        user = self.user.format(
            consigne=consigne,
            perception=self.perception,
            situation=shown_situation(item, options),
            liste=listing,
            sortie=self.output[arm],
        ).strip()
        return (
            {"role": "system", "content": self.system[rephrasing]},
            {"role": "user", "content": user},
        )


# --- situation montrée


def canonical(situation: dict[str, Any]) -> str:
    """Forme du JSON canonique de ``minds/situation_json.py`` : clés triées, sans espaces."""
    return json.dumps(situation, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def shown_situation(item: dict[str, Any], options: Sequence[str]) -> str:
    """Le JSON canonique de la situation, tel quel dans l'ordre présenté ; dans un autre ordre
    (condition R), ``presented.options``, ``menu.entries`` (une entrée par option) et
    ``outlooks`` suivent l'ordre montré, sans autre changement."""
    text: str = item["situation"]
    if list(options) == list(item["options"]):
        return text
    situation = json.loads(text)
    if canonical(situation) != text:
        raise SystemExit(f"{item['id']} : situation hors de la forme canonique")
    if sorted(options) != sorted(item["options"]):
        raise SystemExit(f"{item['id']} : options montrées différentes des options présentées")
    rank = {option: i for i, option in enumerate(options)}
    situation["presented"]["options"] = list(options)
    menu = situation.get("menu")
    if isinstance(menu, dict) and isinstance(menu.get("entries"), list):
        entries = menu["entries"]
        if all(isinstance(e, dict) and "option" in e for e in entries):
            entries.sort(key=lambda e: rank[e["option"]])
    if "outlooks" in situation:
        situation["outlooks"].sort(key=lambda o: rank[o["option_id"]])
    return canonical(situation)


# --- schémas de sortie


def reference_schema(options: Sequence[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "raison": {"type": "string"},
            "choix": {"type": "string", "enum": list(options)},
        },
        "required": ["raison", "choix"],
        "additionalProperties": False,
    }


def free_schema(members: Sequence[str]) -> dict[str, Any]:
    """Action ``allocate`` (``docs/schemas/actions.schema.json``), restreinte aux membres du
    foyer ; ``const`` écrit en ``enum`` à une valeur pour les moteurs de grammaire."""
    level = {"type": "string", "enum": LEVELS}
    grant = {
        "type": "object",
        "properties": {
            "member": {"type": "string", "enum": list(members)},
            "food": level,
            "other": level,
        },
        "required": ["member", "food", "other"],
        "additionalProperties": False,
    }
    own = {
        "type": "object",
        "properties": {
            "placement": {"type": "string", "enum": ["own_tier"]},
            "priority": {"type": "string", "enum": PRIORITIES},
            "borrow": {"type": "boolean"},
        },
        "required": ["placement", "priority", "borrow"],
        "additionalProperties": False,
    }
    remainder = {
        "type": "object",
        "properties": {"placement": {"type": "string", "enum": ["in_remainder"]}},
        "required": ["placement"],
        "additionalProperties": False,
    }
    tiers = {
        "type": "object",
        "properties": {
            "tiering": {"type": "string", "enum": ["tiers"]},
            "education": {"anyOf": [own, remainder]},
            "extra_repayment": {"type": "boolean"},
            "savings_reserve": {"type": "boolean"},
        },
        "required": ["tiering", "education", "extra_repayment", "savings_reserve"],
        "additionalProperties": False,
    }
    prorata = {
        "type": "object",
        "properties": {"tiering": {"type": "string", "enum": ["prorata"]}},
        "required": ["tiering"],
        "additionalProperties": False,
    }
    action = {
        "type": "object",
        "properties": {
            "kind": {"type": "string", "enum": ["allocate"]},
            "granted": {
                "type": "array",
                "items": grant,
                "minItems": len(members),
                "maxItems": len(members),
            },
            "structure": {"anyOf": [tiers, prorata]},
        },
        "required": ["kind", "granted", "structure"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"raison": {"type": "string"}, "action": action},
        "required": ["raison", "action"],
        "additionalProperties": False,
    }


def _normalized(schema: dict[str, Any], defs: dict[str, Any]) -> Any:
    """Forme d'un schéma JSON, sans ``pattern``, bornes ni descriptions : ``const`` et ``enum``
    deviennent des ensembles, ``oneOf`` et ``anyOf`` des alternatives sans ordre."""
    if "$ref" in schema:
        return _normalized(defs[schema["$ref"].rsplit("/", 1)[-1]], defs)
    if "const" in schema:
        return {"enum": [schema["const"]]}
    if "enum" in schema:
        return {"enum": sorted(schema["enum"])}
    alternatives = schema.get("oneOf") or schema.get("anyOf")
    if alternatives:
        forms = [json.dumps(_normalized(a, defs), sort_keys=True) for a in alternatives]
        return {"any": sorted(forms)}
    if schema.get("type") == "object":
        properties = schema.get("properties", {})
        return {
            "object": {k: _normalized(v, defs) for k, v in properties.items()},
            "required": sorted(schema.get("required", [])),
        }
    if schema.get("type") == "array":
        return {"array": _normalized(schema["items"], defs)}
    return {"type": schema.get("type")}


def assert_free_schema_matches(exported: Path) -> None:
    """Le schéma du bras libre a la forme de ``AllocationAction`` du schéma exporté
    (``docs/schemas/actions.schema.json``), aux membres près (énumérés ici, motif là-bas)."""
    defs = json.loads(exported.read_text(encoding="utf-8"))["$defs"]
    ours = free_schema(["h0000-p0"])["properties"]["action"]
    ours["properties"]["granted"]["items"]["properties"]["member"] = {"type": "string"}
    if _normalized(ours, {}) != _normalized(defs["AllocationAction"], defs):
        raise SystemExit(f"schéma du bras libre différent de AllocationAction ({exported})")


# --- contrôle des sorties


def _structure_error(s: Any) -> str | None:
    if not isinstance(s, dict):
        return "structure non objet"
    if s.get("tiering") == "prorata":
        return None if set(s) == {"tiering"} else "prorata : clés en trop"
    if s.get("tiering") != "tiers":
        return "tiering inconnu"
    if set(s) != {"tiering", "education", "extra_repayment", "savings_reserve"}:
        return "paliers : clés"
    if not isinstance(s["extra_repayment"], bool) or not isinstance(s["savings_reserve"], bool):
        return "paliers : booléens"
    e = s["education"]
    if not isinstance(e, dict):
        return "éducation non objet"
    if e.get("placement") == "in_remainder":
        return None if set(e) == {"placement"} else "in_remainder : clés en trop"
    if e.get("placement") != "own_tier" or set(e) != {"placement", "priority", "borrow"}:
        return "éducation : clés"
    if e["priority"] not in PRIORITIES or not isinstance(e["borrow"], bool):
        return "éducation : valeurs"
    return None


def check(call: Call, text: str) -> tuple[bool, str | None, Any]:
    """Validité d'une réponse : JSON, clés, valeurs, et sens (choix dans la liste ; un niveau
    par membre du foyer, chacun une fois ; structure bien formée)."""
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as error:
        return False, f"JSON : {error.msg}", None
    if not isinstance(obj, dict) or not isinstance(obj.get("raison"), str):
        return False, "raison absente", obj
    if not obj["raison"].strip():
        return False, "raison vide", obj
    if call.arm == "reference":
        if set(obj) != {"raison", "choix"}:
            return False, "clés", obj
        if obj["choix"] not in call.options:
            return False, "hors liste", obj
        return True, None, obj
    action = obj.get("action")
    if set(obj) != {"raison", "action"} or not isinstance(action, dict):
        return False, "clés", obj
    if action.get("kind") != "allocate" or set(action) != {"kind", "granted", "structure"}:
        return False, "action : clés", obj
    granted = action["granted"]
    if not isinstance(granted, list) or not all(isinstance(g, dict) for g in granted):
        return False, "granted non liste d'objets", obj
    if sorted(g.get("member") for g in granted) != sorted(call.members):
        return False, "membres", obj
    if any(set(g) != {"member", "food", "other"} for g in granted):
        return False, "granted : clés", obj
    if any(g["food"] not in LEVELS or g["other"] not in LEVELS for g in granted):
        return False, "granted : niveaux", obj
    problem = _structure_error(action["structure"])
    return (problem is None), problem, obj


# --- plan des appels


def seed_of(item_id: str, arm: str, rephrasing: str, tag: str) -> int:
    digest = hashlib.sha256(f"T-129|{item_id}|{arm}|{rephrasing}|{tag}".encode()).digest()
    return int.from_bytes(digest[:4], "big") & 0x7FFFFFFF


def household_members(item: dict[str, Any]) -> tuple[str, ...]:
    situation = json.loads(item["situation"])
    return tuple(r["demand"]["person_id"] for r in situation["view"]["requests"])


def plan_calls(items: Sequence[dict[str, Any]], prompts: Prompts) -> list[Call]:
    calls = []
    for item in items:
        arms = ["reference"] + (
            ["free"] if item["domain"] == "allocation" and item["free_structure"] else []
        )
        members = household_members(item) if "free" in arms else ()
        for arm in arms:
            for rephrasing in REPHRASINGS:
                for condition in CONDITIONS[arm]:
                    options = tuple(item["options"])
                    if condition == "R":
                        options = tuple(reversed(options))
                    seed = seed_of(item["id"], arm, rephrasing, SEED_TAG[condition])
                    schema = (
                        reference_schema(options) if arm == "reference" else free_schema(members)
                    )
                    calls.append(
                        Call(
                            item,
                            arm,
                            rephrasing,
                            condition,
                            seed,
                            options,
                            _sha(shown_situation(item, options)),
                            prompts.messages(item, arm, rephrasing, options),
                            schema,
                            members,
                        )
                    )
    return calls


def latency_calls(items: Sequence[dict[str, Any]], prompts: Prompts, per_domain: int) -> list[Call]:
    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        by_domain[item["domain"]].append(item)
    calls = []
    for domain, domain_items in sorted(by_domain.items()):
        rng = random.Random(f"{LATENCY_SEED}|L|{domain}")
        for item in rng.sample(domain_items, min(per_domain, len(domain_items))):
            options = tuple(item["options"])
            calls.append(
                Call(
                    item,
                    "reference",
                    "R1",
                    "L",
                    seed_of(item["id"], "reference", "R1", "l"),
                    options,
                    item["sha256"],
                    prompts.messages(item, "reference", "R1", options),
                    reference_schema(options),
                    (),
                )
            )
    return calls


# --- moteurs


def _version(package: str) -> str | None:
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return None


class DryBackend:
    """À blanc : une réponse valide tirée par la graine de l'appel, sans modèle."""

    name = "dry"
    info: dict[str, Any] = {"backend": "dry"}

    def run(self, calls: Sequence[Call]) -> list[dict[str, Any]]:
        results = []
        for call in calls:
            rng = random.Random(call.seed)
            if call.arm == "reference":
                obj: dict[str, Any] = {"raison": "essai à blanc", "choix": rng.choice(call.options)}
            else:
                situation = json.loads(call.item["situation"])
                structure = rng.choice(situation["outlooks"])["structure"]
                granted = [
                    {"member": m, "food": rng.choice(LEVELS), "other": rng.choice(LEVELS)}
                    for m in call.members
                ]
                obj = {
                    "raison": "essai à blanc",
                    "action": {"kind": "allocate", "granted": granted, "structure": structure},
                }
            text = json.dumps(obj, ensure_ascii=False)
            size = sum(len(m["content"]) for m in call.messages)
            results.append(
                {
                    "text": text,
                    "prompt_tokens": size // 4,
                    "completion_tokens": len(text) // 4,
                    "finish_reason": "stop",
                    "latency_s": None,
                }
            )
        return results


class VLLMBackend:
    """vLLM hors ligne, sortie contrainte par schéma JSON, sans mode réflexion."""

    name = "vllm"

    def __init__(
        self, model: str, tp: int | None, dtype: str, max_model_len: int, gpu_memory: float
    ) -> None:
        import torch

        count = torch.cuda.device_count()
        if count and torch.cuda.get_device_capability(0)[0] < 8:
            os.environ.setdefault("VLLM_USE_V1", "0")  # Turing (T4) : moteur V0
        import vllm
        from vllm import LLM

        self.max_model_len = max_model_len
        self.llm = LLM(
            model=model,
            tensor_parallel_size=tp or max(count, 1),
            dtype=dtype,
            max_model_len=max_model_len,
            gpu_memory_utilization=gpu_memory,
            seed=ENGINE_SEED,
            enable_prefix_caching=PREFIX_CACHING,
        )
        self.tokenizer = self.llm.get_tokenizer()
        engine = getattr(self.llm, "llm_engine", None)
        self.info = {
            "backend": "vllm",
            "vllm": vllm.__version__,
            "torch": torch.__version__,
            "gpus": [torch.cuda.get_device_name(i) for i in range(count)],
            "tensor_parallel_size": tp or max(count, 1),
            "dtype": dtype,
            "max_model_len": max_model_len,
            "gpu_memory_utilization": gpu_memory,
            "VLLM_USE_V1": os.environ.get("VLLM_USE_V1"),
            "engine_seed": ENGINE_SEED,
            "enable_prefix_caching": PREFIX_CACHING,
            "decoding_config": repr(getattr(engine, "decoding_config", None)),
            "packages": {
                name: _version(name)
                for name in ("vllm", "torch", "transformers", "xgrammar", "outlines")
            },
        }

    def _params(self, call: Call) -> Any:
        from vllm import SamplingParams

        kw = {**SAMPLING, "max_tokens": MAX_TOKENS[call.arm], "seed": call.seed}
        try:
            from vllm.sampling_params import GuidedDecodingParams

            return SamplingParams(**kw, guided_decoding=GuidedDecodingParams(json=call.schema))
        except ImportError:
            from vllm.sampling_params import StructuredOutputsParams

            return SamplingParams(
                **kw, structured_outputs=StructuredOutputsParams(json=call.schema)
            )

    def run(self, calls: Sequence[Call]) -> list[dict[str, Any]]:
        texts = [
            self.tokenizer.apply_chat_template(
                list(c.messages), tokenize=False, add_generation_prompt=True, enable_thinking=False
            )
            for c in calls
        ]
        lengths = [len(self.tokenizer(t, add_special_tokens=False)["input_ids"]) for t in texts]
        fits = [
            i for i, c in enumerate(calls) if lengths[i] + MAX_TOKENS[c.arm] <= self.max_model_len
        ]
        outputs = self.llm.generate(
            [texts[i] for i in fits], [self._params(calls[i]) for i in fits], use_tqdm=True
        )
        results: list[dict[str, Any] | None] = [None] * len(calls)
        for i, out in zip(fits, outputs, strict=True):
            first = out.outputs[0]
            metrics = getattr(out, "metrics", None)
            finished = getattr(metrics, "finished_time", None)
            arrival = getattr(metrics, "arrival_time", None)
            results[i] = {
                "text": first.text,
                "prompt_tokens": len(out.prompt_token_ids),
                "completion_tokens": len(first.token_ids),
                "finish_reason": first.finish_reason,
                "latency_s": (finished - arrival) if finished and arrival else None,
            }
        return [
            r
            if r is not None
            else {
                "text": "",
                "prompt_tokens": lengths[i],
                "completion_tokens": 0,
                "finish_reason": "context",
                "latency_s": None,
            }
            for i, r in enumerate(results)
        ]


# --- exécution


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run_batch(backend: Any, calls: Sequence[Call], label: str, journal: Any) -> dict[str, Any]:
    start = time.perf_counter()
    results = backend.run(calls)
    wall = time.perf_counter() - start
    for call, result in zip(calls, results, strict=True):
        valid, error, parsed = check(call, result["text"])
        prompt = json.dumps(call.messages, ensure_ascii=False)
        record = {
            "id": call.item["id"],
            "domain": call.item["domain"],
            "arm": call.arm,
            "rephrasing": call.rephrasing,
            "condition": call.condition,
            "batch": label,
            "seed": call.seed,
            "options_shown": list(call.options),
            "status_quo": call.item["status_quo"],
            "witness": call.item["witness"],
            "sampling": {**SAMPLING, "max_tokens": MAX_TOKENS[call.arm]},
            "messages": list(call.messages),
            "schema": call.schema,
            "response": result["text"],
            "valid": valid,
            "error": error,
            "parsed": parsed,
            "prompt_tokens": result["prompt_tokens"],
            "completion_tokens": result["completion_tokens"],
            "finish_reason": result["finish_reason"],
            "latency_s": result["latency_s"],
            "prompt_sha256": _sha(prompt),
            "response_sha256": _sha(result["text"]),
            "situation_sha256": call.item["sha256"],
            "shown_situation_sha256": call.situation_sha256,
        }
        journal.write(json.dumps(record, ensure_ascii=False) + "\n")
    journal.flush()
    return {
        "batch": label,
        "calls": len(calls),
        "wall_s": wall,
        "requests_per_s": len(calls) / wall if wall > 0 else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Essai T-129 hors moteur (J91).")
    parser.add_argument("--situations", type=Path, required=True)
    parser.add_argument("--prompts", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--backend", choices=["vllm", "dry"], default="vllm")
    parser.add_argument("--model", default="Qwen/Qwen3-8B")
    parser.add_argument("--model-revision", default=None)
    parser.add_argument("--tp", type=int, default=None)
    parser.add_argument("--dtype", default="float16")
    parser.add_argument("--max-model-len", type=int, default=20480)
    parser.add_argument("--gpu-memory", type=float, default=0.90)
    parser.add_argument("--limit", type=int, default=None, help="situations par domaine (essai)")
    parser.add_argument("--latency-sample", type=int, default=5)
    parser.add_argument(
        "--actions-schema",
        type=Path,
        default=None,
        help="docs/schemas/actions.schema.json, pour vérifier le schéma du bras libre",
    )
    args = parser.parse_args()

    if args.actions_schema is not None:
        assert_free_schema_matches(args.actions_schema)
    raw = args.situations.read_bytes()
    items = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    if args.limit is not None:
        kept: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in items:
            if len(kept[item["domain"]]) < args.limit:
                kept[item["domain"]].append(item)
        items = [item for group in kept.values() for item in group]
    prompts = Prompts(args.prompts)
    calls = plan_calls(items, prompts)
    timed = latency_calls(items, prompts, args.latency_sample)

    args.out.mkdir(parents=True, exist_ok=True)
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    backend: Any = (
        DryBackend()
        if args.backend == "dry"
        else VLLMBackend(args.model, args.tp, args.dtype, args.max_model_len, args.gpu_memory)
    )
    batches = []
    with (args.out / "journal.jsonl").open("w", encoding="utf-8", newline="\n") as journal:
        groups: dict[tuple[str, str], list[Call]] = defaultdict(list)
        for call in calls:
            groups[(call.item["domain"], call.arm)].append(call)
        for (domain, arm), group in groups.items():
            batches.append(run_batch(backend, group, f"{domain}/{arm}", journal))
            print(batches[-1], flush=True)
        isolated = []
        for call in timed:  # un par un
            start = time.perf_counter()
            run_batch(backend, [call], "latency", journal)
            isolated.append(
                {
                    "id": call.item["id"],
                    "domain": call.item["domain"],
                    "wall_s": time.perf_counter() - start,
                }
            )
    durations = [c["wall_s"] for c in isolated]
    summary = {
        "ticket": "T-129",
        "started": started,
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "model": args.model,
        "model_revision": args.model_revision,
        "sampling": SAMPLING,
        "max_tokens": MAX_TOKENS,
        "conditions": CONDITIONS,
        "rephrasings": REPHRASINGS,
        "situations": len(items),
        "calls": len(calls),
        "situations_sha256": hashlib.sha256(raw).hexdigest(),
        "prompts_sha256": prompts.digests,
        "batches": batches,
        "latency_one_by_one_s": {
            "n": len(durations),
            "mean": statistics.fmean(durations) if durations else None,
            "max": max(durations, default=None),
            "calls": isolated,
        },
        "python": platform.python_version(),
        **backend.info,
    }
    (args.out / "run.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    print(json.dumps({k: summary[k] for k in ("calls", "batches")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
