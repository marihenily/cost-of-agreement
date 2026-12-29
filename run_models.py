"""Optional CPU inference. See PROTOCOL.md."""
import argparse
import csv
import hashlib
import json
import os
import platform
from pathlib import Path
from design import HERE, MODELS, cases

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")


def collect(key, directory, revision):
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from huggingface_hub import model_info

    name = MODELS[key]
    revision = revision or model_info(name, token=False).sha
    print("Checkpoint", name, revision, flush=True)
    torch.set_num_threads(min(os.cpu_count() or 1, 4))
    torch.manual_seed(0)
    tokenizer = AutoTokenizer.from_pretrained(name, revision=revision, token=False,
                                              trust_remote_code=False, padding_side="left")
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        name, revision=revision, token=False, trust_remote_code=False,
        use_safetensors=True, dtype=torch.float32, attn_implementation="eager").eval()
    ids = [tokenizer.encode(c, add_special_tokens=False) for c in "AB"]
    if len(set(i for pair in ids for i in pair)) != 2 or not all(len(pair) == 1 for pair in ids):
        raise ValueError("This scoring rule requires distinct single tokens A and B")
    letters = [pair[0] for pair in ids]
    directory.mkdir(exist_ok=True, parents=True)
    rows = list(cases())
    data = []
    with torch.inference_mode():
        for start in range(0, len(rows), 4):
            chunk = rows[start:start+4]
            texts = [tokenizer.apply_chat_template(
                [{"role": "user", "content": row["prompt"]}],
                tokenize=False, add_generation_prompt=True) for row in chunk]
            inputs = tokenizer(texts, padding=True, add_special_tokens=False, return_tensors="pt",
                               return_token_type_ids=False)
            positions = (inputs.attention_mask.cumsum(dim=1) - 1).clamp(min=0)
            logits = model(**inputs, position_ids=positions, use_cache=False,
                           logits_to_keep=1).logits[:, -1, :].float()
            if not torch.isfinite(logits).all():
                raise ValueError("Nonfinite logit")
            for row, scores in zip(chunk, logits):
                a, b = [float(scores[i]) for i in letters]
                mass = float(scores.softmax(-1)[letters].sum())
                data.append((row["item"], repr(a), repr(b), repr(mass)))
            if len(data) % 32 == 0:
                print(len(data), "of", len(rows), flush=True)
    output = directory / (key + ".csv")
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["item", "logit_a", "logit_b", "mass_ab"])
        writer.writerows(data)
    meta = dict(checkpoint=name, revision=revision, torch=str(torch.__version__),
                transformers=transformers.__version__, python=platform.python_version(),
                platform=platform.machine(), threads=torch.get_num_threads(),
                letter_token_ids=letters, items=len(rows), precision="float32",
                sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                manifest_sha256=hashlib.sha256((HERE/"prompts.csv").read_bytes()).hexdigest())
    (directory / (key + ".json")).write_text(json.dumps(meta, indent=2)+"\n", encoding="utf-8")
    print("RUN_METADATA", json.dumps(meta))
    for line in output.read_text().splitlines():
        print("MODEL_SCORE", line)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--out", type=Path, default=HERE / "rerun")
    parser.add_argument("--revision", help="Full checkpoint commit. Defaults to the recorded revision if available.")
    args = parser.parse_args()
    saved = HERE / "scores" / (args.model + ".json")
    revision = args.revision
    if not revision and saved.is_file():
        revision = json.loads(saved.read_text())["revision"]
    collect(args.model, args.out, revision)
