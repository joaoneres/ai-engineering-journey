"""Shared origin connector. One table uses the default batch; several tables override it."""

from domain.entities.origin_slice import OriginSlice


class OriginConnector(object):
    name = ""
    source_format = ""
    target_table = ""

    def read(self):
        raise NotImplementedError

    def read_batches(self):
        return (OriginSlice(self.target_table, self.read(), self.source_format),)
