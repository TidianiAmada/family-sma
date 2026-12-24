"""Noyau Kaggle de T-129 (J91) : installe vLLM, télécharge Qwen3-8B, lance l'essai et l'analyse.

Lit le jeu de données privé qui porte ``spike.py``, ``analyze.py``, ``prompts/`` et ``data/``
(``situations_T129.jsonl``, ``deliberations_T129.json``, ``actions.schema.json``) ; écrit dans
``/kaggle/working/out`` le journal des appels, ``run.json``, les mesures et l'échantillon de
relecture, puis ``environment.json`` (versions et révision du modèle). N'installe que vLLM ; le
modèle vient de Hugging Face, à la révision fixée par le protocole (celle avec laquelle les prompts
ont été mesurés) ; la dernière révision au lancement est relevée aussi.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

VLLM = "vllm==0.8.5.post1"
MODEL = "Qwen/Qwen3-8B"
REVISION = "b968826d9c46dd6066d109eabc6255188de91218"  # celle des prompts mesurés (protocole, §4)
WEIGHTS = Path("/tmp/qwen3-8b")  # hors de /kaggle/working : non exporté
OUT = Path("/kaggle/working/out")
WORK = Path("/tmp/t129")  # copie du jeu de données, hors de /kaggle/input (lecture seule)
LIMIT = os.environ.get("SPIKE_LIMIT")  # situations par domaine pour un essai réduit ; None : toutes


def sh(*args: str) -> None:
    print("+", " ".join(args), flush=True)
    subprocess.run(args, check=True)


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


def main() -> None:
    data = bundle()
    sh(sys.executable, "-m", "pip", "install", "--quiet", VLLM)
    sh("nvidia-smi")
    from huggingface_hub import HfApi, snapshot_download

    latest = HfApi().model_info(MODEL).sha
    revision = REVISION
    snapshot_download(MODEL, revision=revision, local_dir=str(WEIGHTS))
    OUT.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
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
    analysis = [sys.executable, str(data / "analyze.py"), str(OUT)]
    counts = data / "data" / "deliberations_T129.json"
    if counts.exists():
        analysis += ["--deliberations", str(counts)]
    sh(*analysis)
    freeze = subprocess.run(
        [sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    keep = ("vllm", "torch", "transformers", "xgrammar", "outlines", "huggingface")
    environment = {
        "model": MODEL,
        "revision": revision,
        "latest_revision_at_launch": latest,
        "vllm_spec": VLLM,
        "limit": LIMIT,
        "packages": [line for line in freeze if line.lower().startswith(keep)],
    }
    (OUT / "environment.json").write_text(
        json.dumps(environment, indent=1), encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
