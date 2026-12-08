class OperationalRecord(object):
    table = ""

    def __init__(self, values):
        self.values = values


class Client(OperationalRecord):
    table = "clients"


class Unit(OperationalRecord):
    table = "units"


class Collection(OperationalRecord):
    table = "collections"


class Delivery(OperationalRecord):
    table = "deliveries"


class Occurrence(OperationalRecord):
    table = "occurrences"


_TYPES = {
    Client.table: Client,
    Unit.table: Unit,
    Collection.table: Collection,
    Delivery.table: Delivery,
    Occurrence.table: Occurrence,
}


def build_record(table, values):
    return _TYPES[table](values)
