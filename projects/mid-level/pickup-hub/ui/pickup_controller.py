"""Terminal menu. It builds DTOs from input and calls the service."""

from __future__ import annotations

from domain.pickup import Pickup
from domain.pickup_dto import PickupDTO
from services.pickup_service import PickupService, PickupSummary
from domain.values import PickupScope, PickupStatus, StrategyName

_HEADERS = (
    "ID",
    "Origin",
    "Destination",
    "Cargo",
    "Urgency",
    "City",
    "Country",
    "Scope",
    "Status",
    "Priority",
    "Created",
)


class PickupController:
    """Reads the terminal and prints results. It does not build dependencies."""

    def __init__(self, service: PickupService) -> None:
        self._service = service

    def run(self) -> None:
        """Loop until the user quits."""
        while True:
            print("\n===== PickupHub =====")
            print("1. Create pickup")
            print("2. List pickups")
            print("3. Filter pickups")
            print("4. Update status")
            print("5. Delete pickup")
            print("6. Operational summary")
            print("0. Quit")
            option = input("Choose an option: ").strip()

            if option == "1":
                self.create_pickup()
            elif option == "2":
                self.list_pickups()
            elif option == "3":
                self.filter_pickups()
            elif option == "4":
                self.update_status()
            elif option == "5":
                self.delete_pickup()
            elif option == "6":
                self.show_summary()
            elif option == "0":
                print("Goodbye.")
                break
            else:
                print("Invalid option.")

    def create_pickup(self) -> None:
        """Read fields, build a DTO, and store a pickup."""
        scope = self._choose_scope()
        if scope is None:
            return
        country = input("Country: ") if scope is PickupScope.INTERNATIONAL else ""
        dto = PickupDTO(
            origin=input("Origin: "),
            destination=input("Destination: "),
            cargo_type=input("Cargo type: "),
            urgency=input("Urgency (low, medium, high): "),
            city=input("City: "),
            country=country,
            scope=scope,
        )
        strategy_name = self._choose_strategy(scope)
        if strategy_name is None:
            return
        try:
            pickup = self._service.create(dto, strategy_name)
        except ValueError as error:
            print(f"Error: {error}")
            return
        print(f"Pickup {pickup.id} created with priority {pickup.priority}.")

    def list_pickups(self) -> None:
        """Print every pickup."""
        pickups = self._service.list_all()
        if not pickups:
            print("No pickups stored.")
            return
        self._print_table(pickups)

    def filter_pickups(self) -> None:
        """Filter by status, city, urgency, or cargo type."""
        print("Filter by:")
        print("  1. Status")
        print("  2. City")
        print("  3. Urgency")
        print("  4. Cargo type")
        choice = input("Choose an option: ").strip()
        fields = {"1": "status", "2": "city", "3": "urgency", "4": "cargo_type"}
        field = fields.get(choice)
        if field is None:
            print("Invalid option.")
            return
        if field == "status":
            value = self._choose_status()
            if value is None:
                return
        else:
            value = input(f"{field}: ")
        try:
            pickups = self._service.filter_by(field, value)
        except ValueError as error:
            print(f"Error: {error}")
            return
        if not pickups:
            print("No pickups matched that filter.")
            return
        self._print_table(pickups)

    def update_status(self) -> None:
        """Change the status of one pickup."""
        pickup_id = self._read_id()
        if pickup_id is None:
            return
        new_status = self._choose_status()
        if new_status is None:
            return
        try:
            pickup = self._service.update_status(pickup_id, new_status)
        except (ValueError, LookupError) as error:
            print(f"Error: {error}")
            return
        print(f"Pickup {pickup.id} is now {pickup.status.value}.")

    def delete_pickup(self) -> None:
        """Delete one pickup after confirmation."""
        pickup_id = self._read_id()
        if pickup_id is None:
            return
        answer = input("Delete this pickup? (y/n): ").strip().lower()
        if answer != "y":
            print("Cancelled.")
            return
        try:
            self._service.delete(pickup_id)
        except LookupError as error:
            print(f"Error: {error}")
            return
        print(f"Pickup {pickup_id} deleted.")

    def show_summary(self) -> None:
        """Print the operational summary."""
        summary = self._service.summary()
        self._print_summary(summary)

    def _choose_scope(self) -> PickupScope | None:
        scopes = tuple(PickupScope)
        print("Pickup scope:")
        for index, scope in enumerate(scopes, start=1):
            print(f"  {index}. {scope.value}")
        choice = input("Choose an option: ").strip()
        if not choice.isdecimal() or not 1 <= int(choice) <= len(scopes):
            print("Invalid option.")
            return None
        return scopes[int(choice) - 1]

    def _choose_strategy(self, scope: PickupScope) -> StrategyName | None:
        names = self._service.strategy_names(scope)
        print("Prioritize by:")
        for index, name in enumerate(names, start=1):
            print(f"  {index}. {name.value}")
        choice = input("Choose an option: ").strip()
        if not choice.isdecimal() or not 1 <= int(choice) <= len(names):
            print("Invalid option.")
            return None
        return names[int(choice) - 1]

    def _choose_status(self) -> PickupStatus | None:
        statuses = tuple(PickupStatus)
        print("Status:")
        for index, status in enumerate(statuses, start=1):
            print(f"  {index}. {status.value}")
        choice = input("Choose an option: ").strip()
        if not choice.isdecimal() or not 1 <= int(choice) <= len(statuses):
            print("Invalid option.")
            return None
        return statuses[int(choice) - 1]

    def _read_id(self) -> int | None:
        try:
            return int(input("Pickup id: ").strip())
        except ValueError:
            print("Invalid id.")
            return None

    def _print_table(self, pickups: list[Pickup]) -> None:
        rows = [
            (
                str(pickup.id),
                pickup.origin,
                pickup.destination,
                pickup.cargo_type,
                pickup.urgency.value,
                pickup.city,
                pickup.country,
                pickup.scope.value,
                pickup.status.value,
                str(pickup.priority),
                pickup.created_at.strftime("%Y-%m-%d %H:%M"),
            )
            for pickup in pickups
        ]
        widths = [max(len(cell) for cell in column) for column in zip(_HEADERS, *rows)]

        def format_row(row: tuple[str, ...]) -> str:
            return " | ".join(cell.ljust(width) for cell, width in zip(row, widths))

        print()
        print(format_row(_HEADERS))
        print("-+-".join("-" * width for width in widths))
        for row in rows:
            print(format_row(row))

    def _print_summary(self, summary: PickupSummary) -> None:
        print(f"Total pickups: {summary.total}")
        print(f"Notifiers wired: {self._service.notifier_count()}")
        for status, count in summary.by_status.items():
            print(f"  {status.value}: {count}")
