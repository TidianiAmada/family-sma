"""T-129 : longueur des prompts de l'essai, comptée avec le tokenizer du modèle (J91).

Construit les prompts comme ``spike.py``, avec le gabarit de conversation du modèle et sans mode
réflexion, puis compte leurs jetons. La mesure sert à fixer ``max_model_len`` avant le gel du
protocole (``docs/essais/essai_llm_T129.md``, §4). Il ne faut que le tokenizer : ``transformers``
suffit, sans PyTorch.

Usage ::

    python kaggle/spike/tokens.py --tokenizer <dossier des fichiers du tokenizer> \\
        [--situations ...] [--prompts ...] [--out tokens.json]
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from spike import MAX_TOKENS, Prompts, latency_calls, plan_calls
from transformers import AutoTokenizer

HERE = Path(__file__).parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--situations", type=Path, default=HERE / "data" / "situations_T129.jsonl")
    parser.add_argument("--prompts", type=Path, default=HERE / "prompts")
    parser.add_argument("--latency-sample", type=int, default=5)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(str(args.tokenizer))
    lines = args.situations.read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines if line.strip()]
    prompts = Prompts(args.prompts)
    calls = plan_calls(items, prompts) + latency_calls(items, prompts, args.latency_sample)
    lengths: dict[str, list[int]] = defaultdict(list)
    longest: dict[str, Any] = {"tokens": 0}
    for call in calls:
        text = tokenizer.apply_chat_template(
            list(call.messages), tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
        size = len(tokenizer(text, add_special_tokens=False)["input_ids"])
        lengths[f"{call.item['domain']}/{call.arm}"].append(size)
        if size + MAX_TOKENS[call.arm] > longest["tokens"]:
            longest = {
                "tokens": size + MAX_TOKENS[call.arm],
                "prompt": size,
                "id": call.item["id"],
                "arm": call.arm,
                "condition": call.condition,
            }
    result = {
        "calls": len(calls),
        "by_batch": {
            key: {"n": len(v), "mean": sum(v) / len(v), "max": max(v)}
            for key, v in sorted(lengths.items())
        },
        "longest_prompt_plus_max_tokens": longest,
    }
    text = json.dumps(result, ensure_ascii=False, indent=1)
    if args.out is not None:
        args.out.write_bytes((text + "\n").encode("utf-8"))
    print(text)


if __name__ == "__main__":
    main()
