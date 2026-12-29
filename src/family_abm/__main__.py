"""Commande ``python -m family_abm`` (règle dure 13 ; T-118, J83).

``run`` exécute un run, ou un run par graine d'une plage (``--seeds 1000-1099``), et écrit ses
sorties sous ``output.dir`` ou ``--out`` : tables Parquet, ``config.resolved.yaml`` et
``run.json`` (04 §1–2.1). La console rapporte, pour chaque run, son issue, sa durée et le
compte des consultations par domaine, déclencheurs par type compris, puis le total de la série
et ses délibérations par foyer et par mois.

``--mind llm`` donne ``LLMMind`` aux membres désignés par ``household.stylized.llm_members``,
le témoin aux autres (J101 (1)). Avec ``--journal replay --source <run>``, il rejoue un run
enregistré, sans réseau ni GPU (règle dure 13) : la configuration résolue et la graine du run
source, et les réponses de sa table ``llm_calls``. Avec ``--journal record``, il enregistre un
run sur le serveur compatible OpenAI de ``config/infrastructure.yaml`` (``--server`` en remplace
l'adresse), après avoir attendu qu'il soit prêt ; ``--resume <run coupé>`` reprend un run coupé
depuis ses pas achevés, avec sa configuration et sa graine (ODD v2 SM18 ; T-130, J101).

Codes de sortie : 0 si tous les runs sont complets ; 1 si un run est arrêté par une violation
d'invariant (``failed``), ou si une autre erreur arrête la série, après le ``run.json`` du run
fautif (J34), ou si le serveur n'est pas prêt avant tout run ; 2 pour une commande ou une
configuration invalide (``argparse``), avant tout run.

Exemples ::

    python -m family_abm run --scenario baseline --seed 42 --mind rule
    python -m family_abm run --seeds 1000-1099 --regime on_trigger --out experiments/results
    python -m family_abm run --mind llm --journal record --seed 42
    python -m family_abm run --mind llm --journal record --resume <répertoire du run coupé>
    python -m family_abm run --mind llm --journal replay --source <répertoire du run>
"""

import argparse
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from family_abm.config.infrastructure import InfrastructureSettings
from family_abm.config.loader import INFRASTRUCTURE_FILE, load_infrastructure
from family_abm.core.errors import ConfigError, InferenceError
from family_abm.core.types import DeliberationRegime, JournalMode, MindKind
from family_abm.inference.client import bounded, http_backend, wait_for_server
from family_abm.model.runner import (
    BASELINE,
    DomainSummary,
    Record,
    Replay,
    RunSummary,
    llm_hypotheses,
    read_replay,
    read_resume,
    replay_config,
    run_config,
    run_many,
    with_seed,
)

COUNTS = ("consultations", "deliberations", "plan_applications")
CONFIG_DIR = Path("config")
FIXED = ("config", "seed", "seeds", "regime", "horizon")  # refusées en rejeu et en reprise
LLM_ONLY = ("journal", "source", "resume", "server", "infrastructure")


def _count(text: str, *, least: int, what: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{what} invalide : {text!r}") from None
    if value < least:
        raise argparse.ArgumentTypeError(f"{what} invalide : {text!r} (au moins {least})")
    return value


def _seed(text: str) -> int:
    return _count(text, least=0, what="graine")


def _horizon(text: str) -> int:
    return _count(text, least=1, what="horizon en mois")


def _seeds(text: str) -> range:
    """Plage de graines ``début-fin``, bornes comprises."""
    first, separator, last = text.partition("-")
    if not separator:
        raise argparse.ArgumentTypeError(f"plage début-fin attendue : {text!r}")
    start, end = _seed(first), _seed(last)
    if end < start:
        raise argparse.ArgumentTypeError(f"plage de graines vide : {text!r}")
    return range(start, end + 1)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m family_abm")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="exécuter un run, ou un run par graine")
    run.add_argument("--config", type=Path, help="répertoire config/ (défaut : config)")
    run.add_argument("--scenario", default=BASELINE, help="scénario (seul baseline existe)")
    seeds = run.add_mutually_exclusive_group()
    seeds.add_argument("--seed", type=_seed, help="graine (défaut : celle de la configuration)")
    seeds.add_argument("--seeds", type=_seeds, help="plage de graines incluse, début-fin")
    run.add_argument(
        "--mind",
        dest="mind_kind",
        choices=[kind.value for kind in MindKind],
        default=MindKind.RULE.value,
        help="esprit des membres désignés par llm_members (llm : avec --journal)",
    )
    run.add_argument(
        "--journal",
        choices=[mode.value for mode in JournalMode],
        help="journal des appels de llm : record (serveur) ou replay (run enregistré)",
    )
    run.add_argument("--source", type=Path, help="run enregistré à rejouer (--journal replay)")
    run.add_argument("--resume", type=Path, help="run coupé à reprendre (--journal record)")
    run.add_argument("--server", help="adresse du serveur (--journal record ; défaut : réglages)")
    run.add_argument(
        "--infrastructure",
        type=Path,
        help=f"réglages du transport (--journal record ; défaut : config/{INFRASTRUCTURE_FILE})",
    )
    run.add_argument(
        "--regime",
        choices=[regime.value for regime in DeliberationRegime],
        help="régime de délibération (défaut : deliberation.regime de la configuration)",
    )
    run.add_argument("--horizon", type=_horizon, help="horizon en mois (défaut : configuration)")
    run.add_argument("--out", type=Path, help="répertoire des résultats (défaut : output.dir)")
    return parser


def _domain_line(domain: str, count: Mapping[str, int], triggers: Mapping[str, int]) -> str:
    found = ", ".join(f"{kind} {n}" for kind, n in sorted(triggers.items())) or "aucun"
    return (
        f"  {domain} : {count['consultations']} consultations,"
        f" {count['deliberations']} délibérations,"
        f" {count['plan_applications']} plans appliqués ; déclencheurs : {found}"
    )


def _report(summary: RunSummary) -> None:
    """Issue, durée et compte des consultations d'un run, sur la console."""
    step = summary.step_duration_s
    pace = "" if step is None else f", {step:.4f} s par pas"
    print(
        f"run {summary.run_id} graine {summary.seed} ({summary.regime.value}) :"
        f" {summary.status}, {summary.n_steps} pas en {summary.duration_s:.1f} s{pace}"
    )
    failure = summary.failure
    if failure is not None:
        where = "à la construction" if failure["step"] is None else f"au pas {failure['step']}"
        print(f"  échec {where} : {failure['type']} : {failure['message']}")
        if failure["collector_error"] is not None:
            print(f"  erreur à la fermeture des tables : {failure['collector_error']}")
    for domain, count in summary.deliberation.items():
        print(_domain_line(domain, _counts(count), count["triggers"]))


def _counts(count: DomainSummary) -> dict[str, int]:
    return {
        "consultations": count["consultations"],
        "deliberations": count["deliberations"],
        "plan_applications": count["plan_applications"],
    }


def _report_series(summaries: Sequence[RunSummary]) -> None:
    """Total de la série : runs en échec, durée, consultations et déclencheurs par domaine,
    délibérations par foyer et par mois."""
    failed = sum(summary.status == "failed" for summary in summaries)
    duration = sum(summary.duration_s for summary in summaries)
    print(f"série : {len(summaries)} runs, {failed} en échec, {duration:.1f} s")
    totals: dict[str, Counter[str]] = {}
    triggers: dict[str, Counter[str]] = {}
    for summary in summaries:
        for domain, count in summary.deliberation.items():
            totals.setdefault(domain, Counter()).update(_counts(count))
            triggers.setdefault(domain, Counter()).update(count["triggers"])
    for domain, total in totals.items():
        print(_domain_line(domain, total, triggers[domain]))
    months = sum(summary.n_steps * (summary.n_households or 0) for summary in summaries)
    deliberations = sum(total["deliberations"] for total in totals.values())
    if months:
        print(f"  délibérations par foyer et par mois : {deliberations / months:.2f}")


def _given(args: argparse.Namespace, names: Sequence[str]) -> str:
    """Les options de ``names`` données, en clair (« --seed, --horizon »), ou rien."""
    return ", ".join(f"--{name}" for name in names if getattr(args, name) is not None)


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if MindKind(args.mind_kind) is MindKind.LLM:
        if args.journal is None:
            parser.error("--mind llm : --journal record ou --journal replay --source <run>")
        if JournalMode(args.journal) is JournalMode.REPLAY:
            return _replay(args, parser)
        return _record(args, parser)
    given = _given(args, LLM_ONLY)
    if given:
        parser.error(f"{given} : ne valent que pour --mind llm")
    regime = None if args.regime is None else DeliberationRegime(args.regime)
    try:
        config = run_config(
            CONFIG_DIR if args.config is None else args.config,
            scenario=args.scenario,
            seed=args.seed,
            regime=regime,
            horizon_months=args.horizon,
            out=args.out,
        )
        configs = [config] if args.seeds is None else [with_seed(config, s) for s in args.seeds]
    except ConfigError as error:
        parser.error(str(error))
    results = Path(config.output.dir)
    summaries = run_many(configs, results, scenario=args.scenario, on_run=_report)
    if len(summaries) > 1:
        _report_series(summaries)
    return int(any(summary.status == "failed" for summary in summaries))


def _replay(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Rejeu d'un run enregistré de ``LLMMind`` : sa configuration, sa graine, ses réponses."""
    if args.source is None:
        parser.error("--journal replay : --source <run> requis")
    given = _given(args, ("resume", "server", "infrastructure"))
    if given:
        parser.error(f"{given} : ne valent que pour --journal record")
    given = _given(args, FIXED)
    if given:
        parser.error(f"{given} : un rejeu garde la configuration et la graine du run source")
    try:  # avant tout run : configuration, run source et sa table llm_calls
        config = replay_config(args.source, out=args.out)
        read_replay(args.source, config, args.scenario)
    except ConfigError as error:
        parser.error(str(error))
    summaries = run_many(
        [config],
        Path(config.output.dir),
        scenario=args.scenario,
        mind=MindKind.LLM,
        journal=Replay(args.source),
        on_run=_report,
    )
    return int(any(summary.status == "failed" for summary in summaries))


def _record(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Enregistrement d'un run de ``LLMMind`` sur le serveur, ou reprise d'un run coupé
    (ODD v2 SM18, *Transport*, *Reprise d'un run coupé* ; T-130, J101)."""
    if args.source is not None:
        parser.error("--source : ne vaut que pour --journal replay")
    if args.seeds is not None:
        parser.error("--seeds : un journal ne vaut que pour un run (J99)")
    config_dir = CONFIG_DIR if args.config is None else args.config
    try:  # avant tout run : configuration, hypothèses, run coupé, réglages du transport
        if args.resume is None:
            config = run_config(
                config_dir,
                scenario=args.scenario,
                seed=args.seed,
                regime=None if args.regime is None else DeliberationRegime(args.regime),
                horizon_months=args.horizon,
                out=args.out,
                mind=MindKind.LLM,
            )
        else:
            given = _given(args, FIXED)
            if given:
                parser.error(f"{given} : une reprise garde la configuration et la graine du run")
            config = replay_config(args.resume, out=args.out)
            read_resume(args.resume, config, args.scenario)
        hypotheses = llm_hypotheses(config_dir)
        settings = _infrastructure(args, config_dir)
    except ConfigError as error:
        parser.error(str(error))
    try:
        wait_for_server(settings, config.inference.model)
    except InferenceError as error:
        parser.exit(1, f"{parser.prog} : {error}\n")
    journal = Record(
        bounded(http_backend(settings), settings.max_concurrency),
        resume=args.resume,
        infrastructure=settings.summary(),
        hypotheses=hypotheses,
    )
    try:
        summaries = run_many(
            [config],
            Path(config.output.dir),
            scenario=args.scenario,
            mind=MindKind.LLM,
            journal=journal,
            on_run=_report,
        )
    except InferenceError as error:  # après le run.json du run (J34)
        hint = (  # seule une panne du serveur se reprend (RESUMABLE ; J101 (2))
            "\nun run coupé se reprend par --journal record --resume <répertoire du run>"
            if type(error) is InferenceError
            else ""
        )
        print(f"run arrêté ({type(error).__name__}) : {error}{hint}", file=sys.stderr)
        return 1
    return int(any(summary.status == "failed" for summary in summaries))


def _infrastructure(args: argparse.Namespace, config_dir: Path) -> InfrastructureSettings:
    """Réglages du transport : ``--infrastructure`` ou ``infrastructure.yaml`` du répertoire de
    configuration, adresse remplacée par ``--server``."""
    path = config_dir / INFRASTRUCTURE_FILE if args.infrastructure is None else args.infrastructure
    settings = load_infrastructure(path)
    return settings if args.server is None else settings.with_server(args.server)


def main(argv: Sequence[str] | None = None) -> int:
    """Point d'entrée de ``python -m family_abm`` ; rend le code de sortie (voir le module)."""
    parser = _parser()
    args = parser.parse_args(argv)
    return _run(args, parser)


if __name__ == "__main__":
    sys.exit(main())
