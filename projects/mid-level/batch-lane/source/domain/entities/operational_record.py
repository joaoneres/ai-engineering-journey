class OperationalRecord(object):
    table = ""

    def __init__(self, values):
        self.values = values


class Client(OperationalRecord):
    table = "clients"


class Unit(OperationalRecord):
    table = "units"


class Driver(OperationalRecord):
    table = "drivers"


class Collection(OperationalRecord):
    table = "collections"


class Ticket(OperationalRecord):
    table = "tickets"


class Delivery(OperationalRecord):
    table = "deliveries"


class Route(OperationalRecord):
    table = "routes"


class Occurrence(OperationalRecord):
    table = "occurrences"


_TYPES = {
    Client.table: Client,
    Unit.table: Unit,
    Driver.table: Driver,
    Collection.table: Collection,
    Ticket.table: Ticket,
    Delivery.table: Delivery,
    Route.table: Route,
    Occurrence.table: Occurrence,
}


def build_record(table, values):
    return _TYPES[table](values)
