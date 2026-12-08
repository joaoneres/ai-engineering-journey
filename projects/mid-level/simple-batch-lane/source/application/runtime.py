_factory = None


def configure(unit_of_work_factory):
    global _factory
    _factory = unit_of_work_factory


def open_unit_of_work(database_path):
    if _factory is None:
        from infrastructure.unit_of_work.sqlite_unit_of_work import SqliteUnitOfWork
        return SqliteUnitOfWork(database_path)
    return _factory(database_path)
