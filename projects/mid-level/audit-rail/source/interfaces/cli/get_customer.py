from application.use_cases.customer.get_customer import GetCustomerUseCase
from interfaces.cli.fields import positive_int
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import customer_table


def run(unit_of_work):
    section("Consultar cliente")
    customer_id = positive_int("Id do cliente")
    customer = GetCustomerUseCase(unit_of_work).execute(customer_id)
    console.print(customer_table(customer))
