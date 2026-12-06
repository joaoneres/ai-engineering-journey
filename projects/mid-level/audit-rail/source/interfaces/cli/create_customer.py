from application.use_cases.customer.create_customer import CreateCustomerUseCase
from interfaces.cli.fields import required_text
from interfaces.cli.fields import whole_number
from interfaces.cli.style import console
from interfaces.cli.style import section
from interfaces.cli.tables import customer_table


def run(unit_of_work):
    section("Criar cliente")
    full_name = required_text("Nome")
    email = required_text("E-mail")
    phone = required_text("Telefone")
    age = whole_number("Idade")
    document = required_text("Documento")
    customer = CreateCustomerUseCase(unit_of_work).execute(
        full_name,
        email,
        phone,
        age,
        document,
    )
    console.print(customer_table(customer, "Cliente criado"))
