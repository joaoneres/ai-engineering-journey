from application.use_cases.summary.cached_summary import CachedSummaryUseCase
from interfaces.cli.style import console
from interfaces.cli.style import money
from interfaces.cli.style import section
from interfaces.cli.style import success
from interfaces.cli.style import table


def run(unit_of_work):
    section("Resumo em cache")
    summary, from_cache = CachedSummaryUseCase(unit_of_work).execute()
    console.print(_summary_table(summary))
    if from_cache:
        success("Carregado do cache.")
        return
    success("Calculado e guardado por 30 minutos.")


def _summary_table(summary):
    grid = table("Resumo")
    grid.add_column("métrica")
    grid.add_column("valor", justify="right")
    grid.add_row("Entregas", str(summary["deliveries"]))
    grid.add_row("Pagamentos", str(summary["payments"]))
    grid.add_row("Valor pago", money("BRL", summary["paid_amount_cents"]))
    grid.add_row("Reembolsos", str(summary["refunds"]))
    by_status = summary["payments_by_status"]
    grid.add_row("Pagos", str(by_status["paid"]))
    grid.add_row("Pendentes", str(by_status["pending"]))
    grid.add_row("Reembolsados", str(by_status["refunded"]))
    return grid
