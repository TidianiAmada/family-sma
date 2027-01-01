"""Noyau Kaggle (T-130, phase 3 ; feuille de route v3, §6 ; J101) : installe, lance, exporte.

Lit, dans ``/kaggle/input``, le jeu de données privé du code (``family-sma.tar.gz.b64``, archive
git d'un commit encodée en base64, que Kaggle ne décompresse pas, et ``COMMIT``, faits par
``kaggle/bundle.py`` ; J103) et, pour une reprise, la sortie
d'une session précédente : un run coupé, ``runs/run_id=<ULID>/`` avec sa configuration résolue
et son journal. Écrit dans ``/kaggle/working/out`` les sorties du run, ``environment.json``
(versions, révision et configuration de génération du modèle, commit du code) et le journal du
serveur vLLM.

Le noyau ne porte aucune logique du modèle (CLAUDE.md) :

1. il vérifie l'accès à internet et aux GPU ;
2. il installe vLLM 0.8.5.post1 dans un environnement Python 3.12 aux dépendances de sa date de
   sortie, comme l'essai T-129 (vLLM refuse le Python 3.13 de l'image), et le moteur dans un
   autre, par ``uv.lock`` ;
3. il télécharge Qwen3-8B à la révision de ``config/inference.yaml`` et démarre le serveur
   (``start_vllm.sh``) ; la révision ne se vérifie pas par l'API (⚑ J101 (c)) ;
4. il copie ``config/`` en bras A de M2, seul bras de ``LLMMind`` tant que l'auteur n'a pas
   choisi le bras principal (J99 (2), ⚑ J92 (b), ⚑ J101 (b)) ; les membres sur ``LLMMind``
   sont ceux que la configuration désigne : le père seul en phase 3, les six depuis T-135 ;
5. il lance ``python -m family_abm run --mind llm --journal record`` dans un sous-processus
   (le modèle refuse un pas depuis une boucle d'événements en cours, J96 (4)), et l'interrompt
   (SIGINT) avant la fin de la session : les pas achevés restent dans le journal du run, d'où la
   session suivante reprend (``--resume``, J101 (2)). La commande attend elle-même le serveur.
   S'il reste trop peu de temps avant la marge d'export, le run n'est pas lancé.

Le serveur écoute l'adresse de ``config/infrastructure.yaml``, celle où la commande l'appelle.

Le noyau date ses étapes (installation, poids, serveur, run) dans ``session.json``, écrit à la
fin : le coût d'une session sur Kaggle dépasse la durée du run (J102).

Paramètres : ``kaggle/simulation.json`` du code (graine, régime, horizon : ``null`` garde la
configuration ; durée d'une session et marge). Procédure : ``kaggle/README.md``.
"""

import base64
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

VLLM = "vllm==0.8.5.post1"
PYTHON = "3.12"  # vLLM 0.8.5.post1 : Python >= 3.9, < 3.13 ; le moteur : 3.12
EXCLUDE_NEWER = "2025-05-03T00:00:00Z"  # lendemain de la sortie de vLLM 0.8.5.post1, comme T-129
HOSTS = ("pypi.org", "files.pythonhosted.org", "github.com", "huggingface.co")
INPUTS = Path("/kaggle/input")
OUT = Path("/kaggle/working/out")
WORK = Path("/tmp/t130")  # hors de /kaggle/working : non exporté
CODE = WORK / "code"
WEIGHTS = WORK / "weights"
VLLM_ENV = WORK / "venv-vllm"
ARCHIVE = "family-sma.tar.gz"
ENCODED = ARCHIVE + ".b64"  # Kaggle décompresse une archive téléversée (J103)
COMMIT = "COMMIT"
FREE, REFERENCE = "choice_set: free", "choice_set: reference"
TIMED_OUT = 124  # code de sortie de timeout(1) quand la durée est atteinte
MIN_RUN_S = 600  # en deçà, pas de run : timeout(1) lirait une durée nulle comme « sans limite »
KILL_AFTER_S = 600  # SIGKILL après le SIGINT, si le run ne s'est pas arrêté
RESUMABLE = ("InferenceError", "KeyboardInterrupt")  # RESUMABLE de model/runner.py (J101 (2))


def sh(*args: str, cwd: Path | None = None) -> None:
    print("+", " ".join(args), flush=True)
    subprocess.run(args, check=True, cwd=cwd)


def output(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(args, capture_output=True, text=True, check=True, cwd=cwd).stdout.strip()


def preflight() -> None:
    """Arrête le noyau en quelques secondes s'il n'a pas internet ou pas de GPU."""
    unreachable = []
    for host in HOSTS:
        try:
            socket.create_connection((host, 443), timeout=10).close()
        except OSError as error:
            unreachable.append(f"{host} ({error})")
    if unreachable:
        raise SystemExit("pas d'accès à internet : " + " ; ".join(unreachable))
    if shutil.which("nvidia-smi") is None or subprocess.run(["nvidia-smi"]).returncode != 0:
        raise SystemExit("pas de GPU")


def code_archive(inputs: Path, into: Path) -> tuple[Path, str]:
    """L'archive du code, décodée dans ``into``, et son commit, lus dans un seul jeu de données
    d'entrée."""
    encoded = sorted(inputs.rglob(ENCODED))
    if len(encoded) != 1:
        raise SystemExit(f"une archive {ENCODED} attendue dans {inputs}, et non {len(encoded)}")
    commit = (encoded[0].parent / COMMIT).read_text(encoding="utf-8").strip()
    archive = into / ARCHIVE
    archive.write_bytes(base64.b64decode(encoded[0].read_bytes(), validate=True))
    return archive, commit


def _resumable(run: Path) -> bool:
    """Vrai pour un run coupé que la commande reprend : sans ``run.json`` (arrêt brutal), ou
    arrêté par une panne du serveur ou une interruption ; faux pour un run complet. Un run
    arrêté par une autre erreur arrête le noyau avant toute installation : la commande le
    refuserait (règle de ``read_resume``, J101 (2))."""
    meta_path = run / "run.json"
    if not meta_path.is_file():
        return True
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("status") == "completed":
        return False
    failure = meta.get("failure")
    kind = failure.get("type") if isinstance(failure, dict) else None
    if kind not in RESUMABLE:
        raise SystemExit(f"{run} : run arrêté par {kind}, qui ne se reprend pas ; à retirer")
    return True


def resume_source(inputs: Path) -> Path | None:
    """Le run coupé à reprendre : le seul ``runs/run_id=<ULID>/`` des entrées qui a un journal
    et se reprend (``_resumable``) ; None s'il n'y en a aucun."""
    found = []
    for journal in sorted(inputs.rglob("journal")):
        run = journal.parent
        placed = run.name.startswith("run_id=") and run.parent.name == "runs"
        if journal.is_dir() and placed and _resumable(run):
            found.append(run)
    if len(found) > 1:
        raise SystemExit(f"plusieurs runs coupés dans les entrées : {[str(r) for r in found]}")
    return found[0] if found else None


def arm_a(config: Path, into: Path) -> Path:
    """Copie de ``config`` en bras A de M2 (``choice_set: reference``)."""
    shutil.copytree(config, into)
    household = into / "household.yaml"
    text = household.read_text(encoding="utf-8")
    if text.count(FREE) != 1:
        raise SystemExit(f"{household} : « {FREE} » attendu une fois")
    household.write_text(text.replace(FREE, REFERENCE), encoding="utf-8", newline="\n")
    return into


def run_command(
    python: Path, config: Path, out: Path, params: dict[str, Any], resume: Path | None
) -> list[str]:
    """Commande du run : un enregistrement neuf, ou la reprise d'un run coupé, qui garde sa
    configuration et sa graine (J101 (2), (8))."""
    command = [str(python), "-m", "family_abm", "run", "--mind", "llm", "--journal", "record"]
    command += ["--out", str(out), "--infrastructure", str(config / "infrastructure.yaml")]
    if resume is not None:
        return [*command, "--resume", str(resume)]
    command += ["--config", str(config)]
    for option in ("seed", "regime", "horizon"):
        if params.get(option) is not None:
            command += [f"--{option}", str(params[option])]
    return command


def server_of(config: Path) -> tuple[str, str]:
    """Hôte et port du serveur, lus dans ``infrastructure.yaml`` : là où la commande l'appelle."""
    import yaml  # image de Kaggle

    settings = yaml.safe_load((config / "infrastructure.yaml").read_text(encoding="utf-8"))
    url = urlsplit(settings["server_url"])
    if url.hostname is None or url.port is None:
        raise SystemExit(f"infrastructure.yaml : hôte et port attendus ({url.geturl()})")
    return url.hostname, str(url.port)


def timed(command: list[str], seconds: int) -> list[str]:
    """La commande sous ``timeout`` : SIGINT après ``seconds``, SIGKILL ``KILL_AFTER_S`` plus
    tard. Refuse une durée sous ``MIN_RUN_S`` : le run ne serait pas borné (durée nulle) ou
    n'aurait pas le temps d'un pas."""
    if seconds < MIN_RUN_S:
        raise SystemExit(f"{seconds} s avant la marge d'export : run non lancé")
    return ["timeout", "--signal=INT", f"--kill-after={KILL_AFTER_S}", f"{seconds}s", *command]


def time_left(start: float, params: dict[str, Any], now: float) -> int:
    """Secondes laissées au run : la durée de la session moins la marge d'export, depuis
    ``start``."""
    end = start + params["session_hours"] * 3600 - params["margin_minutes"] * 60
    return max(int(end - now), 0)


def _hub() -> Any:
    """``huggingface_hub``, de l'image de Kaggle (absent du moteur)."""
    import huggingface_hub  # type: ignore[import-not-found]

    return huggingface_hub


def model_of(code: Path) -> tuple[str, str]:
    """Modèle et révision de ``config/inference.yaml``."""
    import yaml  # image de Kaggle

    settings = yaml.safe_load((code / "config" / "inference.yaml").read_text(encoding="utf-8"))
    return settings["model"], settings["revision"]


def install(code: Path) -> tuple[Path, Path]:
    """Python de l'environnement vLLM et Python du moteur (``uv sync`` sur ``uv.lock``)."""
    sh(sys.executable, "-m", "pip", "install", "--quiet", "uv")
    uv = (sys.executable, "-m", "uv")
    sh(*uv, "venv", str(VLLM_ENV), "--python", PYTHON)
    vllm = VLLM_ENV / "bin" / "python"
    sh(*uv, "pip", "install", "--python", str(vllm), "--exclude-newer", EXCLUDE_NEWER, VLLM)
    sh(*uv, "sync", "--frozen", "--no-dev", "--python", PYTHON, cwd=code)
    return vllm, code / ".venv" / "bin" / "python"


def environment(
    vllm: Path, engine: Path, model: str, revision: str, commit: str, resume: Path | None
) -> dict[str, Any]:
    """Versions, révision et configuration de génération du modèle, réglages du serveur
    (⚑ J101 (a), (c))."""
    keep = ("vllm", "torch", "transformers", "xgrammar", "outlines", "xformers")
    freeze = output(sys.executable, "-m", "uv", "pip", "freeze", "--python", str(vllm))
    generation = WEIGHTS / "generation_config.json"
    return {
        "code_commit": commit,
        "model": model,
        "revision": revision,
        "latest_revision_at_launch": _hub().HfApi().model_info(model).sha,
        "generation_config": json.loads(generation.read_text("utf-8"))
        if generation.is_file()
        else None,
        "vllm_spec": VLLM,
        "start_vllm_sh": (CODE / "kaggle" / "start_vllm.sh").read_text(encoding="utf-8"),
        "exclude_newer": EXCLUDE_NEWER,
        "python_image": platform.python_version(),
        "python_engine": output(
            str(engine), "-c", "import platform; print(platform.python_version())"
        ),
        "packages_vllm": [line for line in freeze.splitlines() if line.lower().startswith(keep)],
        "arm": "A (choice_set: reference ; J99 (2), J101 (b))",
        "resumed_from": None if resume is None else resume.name,
        "gpus": output("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"),
    }


def session_record(marks: dict[str, float], run_exit: int) -> dict[str, Any]:
    """``session.json`` : début et fin de la session (UTC), durée de chaque étape depuis la
    précédente, dans l'ordre de ``marks`` (secondes), durée totale et code de sortie du run."""
    names = list(marks)
    if not names or names[0] != "start":
        raise ValueError("marks : « start » attendu en premier")
    pairs = zip(names[:-1], names[1:], strict=True)
    stages = {name: round(marks[name] - marks[prev], 1) for prev, name in pairs}
    return {
        "started_at": datetime.fromtimestamp(marks["start"], UTC).isoformat(),
        "ended_at": datetime.fromtimestamp(marks[names[-1]], UTC).isoformat(),
        "stages_s": stages,
        "total_s": round(marks[names[-1]] - marks["start"], 1),
        "run_exit": run_exit,
    }


def main() -> None:
    start = time.time()
    marks = {"start": start}
    CODE.mkdir(parents=True, exist_ok=True)
    archive, commit = code_archive(INPUTS, WORK)
    resume = resume_source(INPUTS)
    preflight()
    with tarfile.open(archive) as bundle:
        bundle.extractall(CODE, filter="data")
    params = json.loads((CODE / "kaggle" / "simulation.json").read_text(encoding="utf-8"))
    model, revision = model_of(CODE)
    config = arm_a(CODE / "config", WORK / "config")
    host, port = server_of(config)
    vllm, engine = install(CODE)
    marks["install"] = time.time()
    _hub().snapshot_download(model, revision=revision, local_dir=str(WEIGHTS))
    marks["weights"] = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    server_log = OUT / "vllm.log"
    script = str(CODE / "kaggle" / "start_vllm.sh")
    pid = output("bash", script, str(vllm), str(WEIGHTS), model, str(server_log), host, port)
    print(f"serveur vLLM : processus {pid}", flush=True)
    meta = environment(vllm, engine, model, revision, commit, resume)
    (OUT / "environment.json").write_text(json.dumps(meta, indent=1), "utf-8", newline="\n")
    marks["server_started"] = time.time()
    run = run_command(engine, config, OUT, params, resume)
    command = timed(run, time_left(start, params, time.time()))
    print("+", " ".join(command), flush=True)
    code = subprocess.run(command, cwd=CODE, env=os.environ | {"PYTHONIOENCODING": "utf-8"})
    marks["run"] = time.time()  # attente du serveur comprise (commande)
    session = json.dumps(session_record(marks, code.returncode), indent=1)
    (OUT / "session.json").write_text(session, "utf-8", newline="\n")
    if code.returncode == TIMED_OUT:
        print("run interrompu avant la fin de la session : à reprendre (--resume)", flush=True)
    elif code.returncode != 0:
        print(f"run arrêté, code {code.returncode} : voir run.json et vllm.log", flush=True)


if __name__ == "__main__":
    main()
