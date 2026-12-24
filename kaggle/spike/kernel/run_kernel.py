"""Noyau Kaggle de T-129 (J91) : installe vLLM, télécharge Qwen3-8B, lance l'essai et l'analyse.

Lit le jeu de données privé qui porte ``spike.py``, ``analyze.py``, ``prompts/`` et ``data/``
(``situations_T129.jsonl``, ``deliberations_T129.json``, ``actions.schema.json``) ; écrit dans
``/kaggle/working/out`` le journal des appels, ``run.json``, les mesures et l'échantillon de
relecture, et ``environment.json`` (versions et révision du modèle). Le modèle vient de Hugging
Face, à la révision fixée par le protocole (celle avec laquelle les prompts ont été mesurés) ; la
dernière révision au lancement est relevée aussi.

vLLM 0.8.5.post1 demande Python < 3.13, et l'image de Kaggle est passée à 3.13 : il est installé
dans un environnement Python 3.12 créé par ``uv``, avec ses dépendances résolues comme au
lendemain de sa sortie (``--exclude-newer``). Le noyau s'arrête d'emblée s'il n'a ni internet ni
GPU. Correction d'une panne technique, après le gel (protocole, §8 et §9).
"""

import json
import os
import platform
import shutil
import socket
import subprocess
import sys
from pathlib import Path

VLLM = "vllm==0.8.5.post1"
PYTHON = "3.12"  # vLLM 0.8.5.post1 : Python >= 3.9, < 3.13
EXCLUDE_NEWER = "2025-05-03T00:00:00Z"  # lendemain de la sortie de vLLM 0.8.5.post1 (2025-05-02)
HOSTS = ("pypi.org", "files.pythonhosted.org", "github.com", "huggingface.co")
MODEL = "Qwen/Qwen3-8B"
REVISION = "b968826d9c46dd6066d109eabc6255188de91218"  # celle des prompts mesurés (protocole, §4)
WEIGHTS = Path("/tmp/qwen3-8b")  # hors de /kaggle/working : non exporté
VENV = Path("/tmp/venv-vllm")
OUT = Path("/kaggle/working/out")
WORK = Path("/tmp/t129")  # copie du jeu de données, hors de /kaggle/input (lecture seule)
LIMIT = os.environ.get("SPIKE_LIMIT")  # situations par domaine pour un essai réduit ; None : toutes


def sh(*args: str) -> None:
    print("+", " ".join(args), flush=True)
    subprocess.run(args, check=True)


def output(*args: str) -> str:
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()


def bundle(inputs: Path = Path("/kaggle/input"), work: Path = WORK) -> Path:
    """Copie le jeu de données de l'essai hors de ``inputs`` ; les dossiers téléversés en
    archives (``--dir-mode zip``) y sont décompressés, si Kaggle ne l'a pas fait."""
    source = next(inputs.rglob("spike.py")).parent
    shutil.copytree(source, work, dirs_exist_ok=True)
    for archive in sorted(work.glob("*.zip")):
        target = work / archive.stem
        if not target.exists():
            shutil.unpack_archive(archive, target)
    return work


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


def install() -> Path:
    """Environnement Python 3.12 avec vLLM, indépendant du Python de l'image."""
    sh(sys.executable, "-m", "pip", "install", "--quiet", "uv")
    sh(sys.executable, "-m", "uv", "venv", str(VENV), "--python", PYTHON)
    python = VENV / "bin" / "python"
    sh(
        sys.executable,
        "-m",
        "uv",
        "pip",
        "install",
        "--python",
        str(python),
        "--exclude-newer",
        EXCLUDE_NEWER,
        VLLM,
    )
    return python


def main() -> None:
    data = bundle()
    preflight()
    python = install()
    from huggingface_hub import HfApi, snapshot_download

    latest = HfApi().model_info(MODEL).sha
    revision = REVISION
    snapshot_download(MODEL, revision=revision, local_dir=str(WEIGHTS))
    OUT.mkdir(parents=True, exist_ok=True)
    freeze = output(sys.executable, "-m", "uv", "pip", "freeze", "--python", str(python))
    keep = ("vllm", "torch", "transformers", "xgrammar", "outlines", "xformers", "huggingface")
    environment = {
        "model": MODEL,
        "revision": revision,
        "latest_revision_at_launch": latest,
        "vllm_spec": VLLM,
        "exclude_newer": EXCLUDE_NEWER,
        "python_image": platform.python_version(),
        "python_venv": output(
            str(python), "-c", "import platform; print(platform.python_version())"
        ),
        "uv": output(sys.executable, "-m", "uv", "--version"),
        "limit": LIMIT,
        "packages": [line for line in freeze.splitlines() if line.lower().startswith(keep)],
    }
    (OUT / "environment.json").write_text(
        json.dumps(environment, indent=1), encoding="utf-8", newline="\n"
    )
    command = [
        str(python),
        str(data / "spike.py"),
        "--situations",
        str(data / "data" / "situations_T129.jsonl"),
        "--prompts",
        str(data / "prompts"),
        "--out",
        str(OUT),
        "--model",
        str(WEIGHTS),
        "--model-revision",
        f"{MODEL}@{revision}",
    ]
    if LIMIT:
        command += ["--limit", LIMIT]
    exported = data / "data" / "actions.schema.json"
    if exported.exists():
        command += ["--actions-schema", str(exported)]
    sh(*command)
    analysis = [str(python), str(data / "analyze.py"), str(OUT)]
    counts = data / "data" / "deliberations_T129.json"
    if counts.exists():
        analysis += ["--deliberations", str(counts)]
    sh(*analysis)


if __name__ == "__main__":
    main()
