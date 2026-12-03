"""Inferensi Mamdani: operator MIN untuk antecedent, MAX untuk agregasi."""


def infer(fuzzy, rules):
    fired = []
    aggregated = {}

    for rule in rules:
        mus = [
            fuzzy.get(kode, {}).get(label, 0.0)
            for kode, label in rule["antecedent"].items()
        ]
        alpha = min(mus) if mus else 0.0
        if alpha <= 0:
            continue

        consequent = rule["consequent"]
        aggregated[consequent] = max(aggregated.get(consequent, 0.0), alpha)
        fired.append(
            {
                "kode": rule.get("kode"),
                "antecedent": rule["antecedent"],
                "consequent": consequent,
                "alpha": alpha,
            }
        )

    fired.sort(key=lambda item: item["alpha"], reverse=True)
    return fired, aggregated
