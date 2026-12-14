"""
IDONT PANEL CLI Package

A modern, type-safe CLI built with Typer for managing IDONT PANEL instances.
"""

from typing import TYPE_CHECKING

from pydantic import ValidationError
from rich.console import Console
from rich.table import Table

if TYPE_CHECKING:  # heavy imports are deferred so simple commands start fast
    from app.operation.admin import AdminOperation

# Initialize console for rich output
console = Console()


def get_admin_operation() -> "AdminOperation":
    """Get admin operation instance."""
    from app.operation import OperatorType
    from app.operation.admin import AdminOperation

    return AdminOperation(OperatorType.CLI)


class BaseCLI:
    """Base class for CLI operations."""

    def __init__(self):
        self.console = console

    def create_table(self, title: str, columns: list) -> Table:
        """Create a rich table with given columns."""
        table = Table(title=title)
        for column in columns:
            table.add_column(column["name"], style=column.get("style", "white"))
        return table

    def format_cli_validation_error(self, errors: ValidationError):
        for error in errors.errors():
            for err in error["msg"].split(";"):
                self.console.print(f"[red]Error: {err}[/red]")
