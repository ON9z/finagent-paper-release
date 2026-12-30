"""Database management CLI commands."""

from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

console = Console()


def register_commands(db_app: typer.Typer):
    """Register all database commands."""

    @db_app.command(name="init")
    def db_init(
        force: bool = typer.Option(False, "--force", "-f", help="Force rebuild"),
        path: Optional[str] = typer.Option(None, "--path", "-p", help="Database path"),
    ):
        """Initialize database schema."""
        from src.data.storage.database import init_db, drop_db
        try:
            if force:
                drop_db(path)
            init_db(path)
            console.print("[green]Database initialized successfully[/green]")
        except Exception as e:
            console.print(f"[red]Database init failed: {e}[/red]")
            raise typer.Exit(code=1)

    @db_app.command(name="status")
    def db_status():
        """Show database status and table counts."""
        from src.data.storage.database import get_db_stats
        stats = get_db_stats()
        console.print(f"[bold]Database:[/bold] {stats.get('database_path', 'N/A')}")
        console.print(f"[bold]Size:[/bold] {stats.get('file_size_mb', 'N/A')} MB")
        console.print(f"[bold]Tables:[/bold] {stats.get('table_count', 0)}")

        table = Table(title="Table Row Counts")
        table.add_column("Table", style="cyan")
        table.add_column("Rows", style="green", justify="right")
        for tbl, count in sorted(stats.get("tables", {}).items()):
            color = "green" if count > 0 else "dim"
            table.add_row(tbl, f"[{color}]{count}[/{color}]")
        console.print(table)

    @db_app.command(name="backup")
    def db_backup(
        output: str = typer.Option(None, "--output", "-o", help="Backup path. Defaults to <data_dir>/backup.db"),
    ):
        """Backup database to file."""
        if output is None:
            from src.utils.config_loader import get_data_dir
            output = str(get_data_dir() / "backup.db")
        from src.data.storage.database import backup_db
        backup_db(output)
        console.print(f"[green]Database backed up to {output}[/green]")
