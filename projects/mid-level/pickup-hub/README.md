# PickupHub

PickupHub is a terminal pickup system for the FilaFácil Logística intermediate design case. It keeps the six operations (create, list, filter, update status, delete, and operational summary) and moves prioritization, creation, and notification behind contracts.

The code, names, and comments are English. Persistence is a local SQLite file. There is no web UI, no microservice, and no real email or SMS.

## Layout

```
projects/mid-level/pickup-hub/
├── main.py                 # composition root; the only file that builds concrete classes
├── domain/                 # pickup model, DTO, value objects, and contracts
├── services/               # use cases: create, list, filter, update, delete, summary
├── ui/                     # terminal menu
├── storage/                # SQLite repository
├── strategies/             # UrgencyStrategy, CityStrategy, and CountryStrategy
├── factory/                # PickupFactory.for_scope returns the national or international factory
├── observers/              # EmailObserver and SmsObserver
└── tests/                  # unit tests with a fake repository, plus one temporary SQLite file
```

Light DDD is in the structure. `Pickup` is the aggregate root. It opens in `PickupStatus.PENDING`, and `change_status` is the only way to move it: `PENDING` to `IN_TRANSIT` or `CANCELED`, then `IN_TRANSIT` to `COLLECTED` or `CANCELED`. There is no public status setter. `PickupFactory.for_scope` returns the concrete factory. National uses urgency and city, and the caller picks the strategy. International uses urgency and country, and high urgency always selects urgency. `Urgency` is `LOW`, `MEDIUM`, or `HIGH`. Opening a pickup records `PickupCreated`. A legal status change records `PickupStatusChanged`. The service publishes those events to the observers after the repository returns. The aggregate does not call the observers.

`domain/contracts.py` defines `PickupRepository`. `services/` and `ui/` depend on that port. Only `main.py` constructs `SqlitePickupRepository`. The SQLite class stores rows. It does not choose a status and it does not publish events. Loading a row uses `Pickup.reconstitute`, which does not emit a new created event.

## How the pieces connect

`main.py` builds the leaves first: `UrgencyStrategy`, `CityStrategy`, `CountryStrategy`, `EmailObserver`, and `SmsObserver`. It then builds one `PickupFactory` with those strategies. The service holds that `PickupFactory`. On create it calls `for_scope` with the DTO scope. `for_scope` returns a `PickupFactoryContract`. The controller receives only the service. The menu asks for the scope, and for an international pickup it also asks for the country. The service never constructs a strategy, a factory, or an observer.

The controller reads the terminal and builds a `PickupDTO` (`id`, `origin`, `destination`, `cargo_type`, `urgency`, `city`, `country`, `scope`, `status`). The chosen factory receives that DTO, not the raw input, and passes it to `prioritize` on the chosen `StrategyName`. The strategy returns a number. The factory sets the initial status to `PickupStatus.PENDING` and the creation time.

`UrgencyStrategy` maps high, medium, and low to 3, 2, and 1. `CityStrategy` maps Sao Paulo to 3 and every other city to 1. `CountryStrategy` maps United States to 3 and every other country to 1. On an international pickup, high urgency ignores the caller's strategy and uses `UrgencyStrategy`.

After a successful insert, the service pulls `PickupCreated` and publishes it. After `change_status`, it pulls `PickupStatusChanged` and publishes that. `EmailObserver` and `SmsObserver` print a notice. They are not imported by the aggregate.

## Run

From this folder, with Python 3.11 or newer. Python 3.8 also runs this project. The standard library is enough.

```bash
cd projects/mid-level/pickup-hub
python3 main.py
```

The database file is `pickups.db`, created next to `main.py` on the first run.

## Tests

```bash
cd projects/mid-level/pickup-hub
python3 -m unittest discover -s tests
```

Service tests use an in-memory fake repository. One test uses a temporary SQLite file and deletes it with the temp folder.
