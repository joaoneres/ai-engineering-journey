from application.runtime import configure
from infrastructure.unit_of_work.sqlite_unit_of_work import SqliteUnitOfWork
from interfaces.cli.menu import run


def main():
    configure(SqliteUnitOfWork)
    run()


if __name__ == "__main__":
    main()
