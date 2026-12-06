from application.use_cases.customer.create_customer import CreateCustomerUseCase
from interfaces.cli.fields import required_text
from interfaces.cli.fields import whole_number
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import customer_table


def run(unit_of_work):
    section("Create customer")
    full_name = required_text("Name")
    email = required_text("Email")
    phone = required_text("Phone")
    age = whole_number("Age")
    document = required_text("Document")
    customer = CreateCustomerUseCase(unit_of_work).execute(
        full_name,
        email,
        phone,
        age,
        document,
    )
    console.print(customer_table(customer, "Customer created"))
