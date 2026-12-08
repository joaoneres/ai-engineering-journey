from domain.services.catalog import SPEC


def unseen_records(records, target_table, known_codes):
    """Keep rows whose business code is new. The same code in one load stays once."""
    known = set(known_codes)
    field = SPEC[target_table]["code"]
    selected = []
    for record in records:
        code = record.get(field)
        if isinstance(code, str) and code in known:
            continue
        selected.append(record)
        if isinstance(code, str) and code:
            known.add(code)
    return selected
