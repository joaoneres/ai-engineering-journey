from infrastructure.databases.sqlite import ConnectionManager


def rows(database_path, statement, parameters=None):
    manager = ConnectionManager(database_path)
    try:
        return manager.query(statement, parameters)
    finally:
        manager.close()
