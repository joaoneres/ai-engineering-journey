from application.use_cases.customer.get_customer import GetCustomerUseCase
from interfaces.cli.records import choose_id
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import customer_table


def run(unit_of_work):
    section("Get customer")
    customer_id = choose_id(
        unit_of_work,
        "Customer",
        lambda current: current.customers.list_all(),
        lambda row: "{id} {name}".format(id=row.id, name=row.full_name),
    )
    customer = GetCustomerUseCase(unit_of_work).execute(customer_id)
    console.print(customer_table(customer))
