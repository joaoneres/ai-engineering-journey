"""Pick a connector by origin name. The caller does not import the four modules."""

from domain.enums import SourceName
from domain.exceptions import FileRefusal
from infrastructure.factories.sources.clients_db import ClientsDbConnector
from infrastructure.factories.sources.collections_api import CollectionsApiConnector
from infrastructure.factories.sources.deliveries_file import DeliveriesFileConnector
from infrastructure.factories.sources.drivers_json import DriversJsonConnector

_CONNECTORS = {
    SourceName.COLLECTIONS_API.value: CollectionsApiConnector,
    SourceName.CLIENTS_DB.value: ClientsDbConnector,
    SourceName.DELIVERIES_FILE.value: DeliveriesFileConnector,
    SourceName.DRIVERS_JSON.value: DriversJsonConnector,
}


def source_connector(name, path=None):
    """Return the connector for that origin."""
    connector = _CONNECTORS.get(name)
    if connector is None:
        raise FileRefusal("source must be {0}".format(SourceName.accepted_label()))
    if path is None:
        return connector()
    return connector(path)
