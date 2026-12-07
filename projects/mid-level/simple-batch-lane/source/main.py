from infrastructure.databases.sqlite import ConnectionManager


def main():
    print("FilaFacil simple-batch-lane")
    print("Database connection: {0}".format(ConnectionManager.__name__))
    print("Next: read data/raw/collections.csv")


if __name__ == "__main__":
    main()
