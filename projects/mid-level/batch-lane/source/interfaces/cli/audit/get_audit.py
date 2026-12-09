from application.queries.browse import list_change_audit
from interfaces.cli.records import choose
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.style import warning
from interfaces.cli.tables import grid

COLUMNS = (
    "field",
    "before_value",
    "after_value",
    "change",
    "source_name",
    "execution_version",
    "recorded_at",
)


def run(database_path):
    section("Get change audit")
    found = list_change_audit(database_path)
    keys = _keys(found)
    if not keys:
        warning("No change audit rows found.")
        return
    chosen = choose(
        "Record",
        keys,
        lambda row: "{table} {code}".format(
            table=row["target_table"],
            code=row["code"],
        ),
    )
    history = list_change_audit(
        database_path,
        chosen["target_table"],
        chosen["code"],
    )
    console.print(grid("Change audit", history, COLUMNS))


def _keys(rows):
    unique = []
    seen = set()
    for row in rows:
        key = (row["target_table"], row["code"])
        if key in seen:
            continue
        seen.add(key)
        unique.append({"target_table": row["target_table"], "code": row["code"]})
    return unique
