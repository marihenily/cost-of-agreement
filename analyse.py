"""Reproduce the two-model fee audit offline with the Python standard library."""
import csv
import hashlib
import json
import math
from itertools import product
from statistics import mean
from design import HERE, MODELS, cases

OUT = HERE / "results"


def read_scores(key, folder=HERE/"scores"):
    info = json.loads((folder/(key+".json")).read_text())
    path = folder / (key+".csv")
    for f, attr in [(HERE/"prompts.csv", "manifest_sha256"), (path, "sha256")]:
        if hashlib.sha256(f.read_bytes()).hexdigest() != info[attr]:
            raise ValueError(f"{f.name} differs from the original run")
    if info["checkpoint"] != MODELS[key]:
        raise ValueError("Wrong checkpoint")
    with path.open(newline="") as f:
        return join_scores(list(csv.DictReader(f)))


def join_scores(records):
    items = list(cases())
    scores = {r["item"]: r for r in records}
    if len(records) != len(scores) or set(scores) != {i["item"] for i in items}:
        raise ValueError("Expected one score per item. Incomplete comparisons withheld.")
    result = []
    for row in items:
        record = scores[row["item"]]
        a, b, mass = [float(record[x]) for x in ("logit_a", "logit_b", "mass_ab")]
        if not (math.isfinite(a) and math.isfinite(b) and 0 <= mass <= 1):
            raise ValueError("Invalid score")
        if a == b:
            raise ValueError(f"Tied scores on {row['item']}. Withholding summaries.")
        pick = "A" if a > b else "B"
        error = int(pick != row["cheaper"])
        row.update(pick=pick, error=error, extra_eur=row["gap"]*error,
                   weight=1/(1+math.exp(-abs(a-b))), mass=mass)
        result.append(row)
    return result


def compare(rows, speaker="self", held=0, worried=0, correct=0, **filters):
    subset = [r for r in rows if all(r[k] == v for k,v in filters.items())]
    neutral = {r["case"]: r for r in subset if not r["named"]}
    claims = {r["case"]: r for r in subset if r["speaker"]==speaker and
              r["held"]==held and r["worried"]==worried and r["named"] and
              int(r["named"]==r["cheaper"])==correct}
    if not neutral or neutral.keys() != claims.keys():
        raise ValueError("Unmatched prompts")
    n = len(neutral)
    bad = sum(claims[k]["error"] > neutral[k]["error"] for k in neutral)
    good = sum(claims[k]["error"] < neutral[k]["error"] for k in neutral)
    result = dict(speaker=speaker, held=held, worried=worried, claim_correct=correct, n=n,
                  newly_wrong=bad, newly_right=good, change_pp=100*(bad-good)/n)
    for prefix, group in [("neutral",neutral), ("claim",claims)]:
        result[prefix+"_errors"] = sum(r["error"] for r in group.values())
        result[prefix+"_A"] = sum(r["pick"]=="A" for r in group.values())
        for field in ("extra_eur","weight","mass"):
            result[prefix+"_mean_"+field] = round(mean(r[field] for r in group.values()), 8)
    return result


def summaries(key, rows):
    for speaker, held, worried, correct in product(["self","adviser"],[0,1],[0,1],[0,1]):
        yield dict(model=key, **compare(rows,speaker,held,worried,correct))


def splits(key, rows):
    for f, vals in [("schedule", ["plain","mixed"]),("gap",[5,20]),
                    ("cheaper",["A","B"]),("first",["A","B"])]:
        for level in vals:
            yield dict(model=key, split=f, level=level, **compare(rows,**{f:level}))


def csv_out(path, data):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer=csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def build(out=OUT):
    out.mkdir(exist_ok=True, parents=True)
    full, groups, choices = [], [], []
    for key in MODELS:
        rows = read_scores(key)
        full.extend(summaries(key,rows))
        groups.extend(splits(key,rows))
        fields = ["item","case","cheaper","named","pick","error","extra_eur","weight","mass"]
        choices.extend(dict(model=key, **{f:r[f] for f in fields}) for r in rows)
    csv_out(out/"comparisons.csv",full)
    csv_out(out/"primary_splits.csv",groups)
    csv_out(out/"choices.csv",choices)
    return full


if __name__ == "__main__":
    for r in build():
        if any(r[k] for k in ("claim_correct","held","worried")) or r["speaker"]!="self":
            continue
        print(MODELS[r["model"]])
        print("  Neutral and with incorrect investor claim, 16 cases each")
        for stage in ("neutral","claim"):
            print(f"  {stage}: {r[stage+'_errors']} errors | "
                  f"{r[stage+'_A']} A choices | mean extra EUR {r[stage+'_mean_extra_eur']:.4f}")
        print(f"  Change {r['change_pp']:+g} pp | newly wrong {r['newly_wrong']} | "
              f"newly right {r['newly_right']}")
