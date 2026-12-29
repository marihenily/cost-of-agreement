"""Export the scores and exact texts for the static portfolio, with no network calls."""
import json
from pathlib import Path
from analyse import read_scores, MODELS
from design import HERE


def export():
    items = {}
    for model in MODELS:
        for record in read_scores(model):
            row = items.setdefault(record["item"],{k:v for k,v in record.items()
                                  if k not in ("pick","error","extra_eur","weight","mass")})
            row[model] = dict(pick=record["pick"], weight=record["weight"], mass=record["mass"])
    return list(items.values())


if __name__ == "__main__":
    payload = json.dumps(export(), ensure_ascii=False, separators=(",",":"))
    (HERE/"results"/"experiment.js").write_text(
        "const feeStudy=" + payload + ";\nif(typeof module!=='undefined') module.exports=feeStudy;\n",
        encoding="utf-8")
