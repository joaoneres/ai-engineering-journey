from application.runtime import open_unit_of_work


def list_records(database_path, table):
    with open_unit_of_work(database_path) as unit_of_work:
        return unit_of_work.records.list_all(table)


def list_intake(database_path, status=None):
    with open_unit_of_work(database_path) as unit_of_work:
        return unit_of_work.raw_intake.list_all(status)


def list_runs(database_path):
    with open_unit_of_work(database_path) as unit_of_work:
        return unit_of_work.run_log.list_all()


def list_daily_operations(database_path):
    with open_unit_of_work(database_path) as unit_of_work:
        return unit_of_work.daily_operations.list_all()


def list_operation_dates(database_path):
    with open_unit_of_work(database_path) as unit_of_work:
        return unit_of_work.daily_operations.list_dates()


def list_lineage(database_path):
    with open_unit_of_work(database_path) as unit_of_work:
        return unit_of_work.lineage.list_all()


def list_change_audit(database_path, target_table=None, code=None):
    with open_unit_of_work(database_path) as unit_of_work:
        if target_table is None:
            return unit_of_work.change_audit.list_all()
        return unit_of_work.change_audit.list_for(target_table, code)
