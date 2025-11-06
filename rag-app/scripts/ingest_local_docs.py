from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from pipeline.ingest_pipeline import run_delta_ingest_pipeline, run_ingest_pipeline

app = typer.Typer(help="Ingest local documents into Qdrant.")
console = Console()


@app.callback()
def main() -> None:
    """Group entrypoint."""
    return None


@app.command()
def ingest(
    paths: list[str] = typer.Argument(..., help="Glob patterns for documents."),
    embedding_provider: str | None = typer.Option(None, "--embedding-provider"),
    chunk_size: int | None = typer.Option(None, "--chunk-size"),
    chunk_overlap: int | None = typer.Option(None, "--chunk-overlap"),
    delta: bool = typer.Option(False, "--delta", help="Enable delta-aware ingestion"),
    force: bool = typer.Option(False, "--force", help="Force re-embed all chunks (delta mode only)"),
) -> None:
    """Ingest documents into Qdrant vector store."""
    if delta:
        # Delta-aware ingestion
        console.print(f"[cyan]Running delta-aware ingestion (force={force})...[/cyan]")
        summaries = run_delta_ingest_pipeline(
            paths,
            embedding_provider=embedding_provider,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            force_reembed=force,
        )

        # Create summary table
        table = Table(title="Delta Ingestion Summary")
        table.add_column("File", style="cyan", no_wrap=True)
        table.add_column("Doc ID", style="dim", overflow="fold")
        table.add_column("Added", justify="right", style="green")
        table.add_column("Updated", justify="right", style="yellow")
        table.add_column("Deleted", justify="right", style="red")
        table.add_column("Unchanged", justify="right", style="dim")
        table.add_column("Error", style="red")

        for summary in summaries:
            table.add_row(
                summary.file_name,
                summary.doc_id[:16] + "...",
                str(summary.added),
                str(summary.updated),
                str(summary.deleted),
                str(summary.unchanged),
                summary.error or "",
            )

        console.print(table)

        # Print totals
        total_added = sum(s.added for s in summaries)
        total_updated = sum(s.updated for s in summaries)
        total_deleted = sum(s.deleted for s in summaries)
        total_unchanged = sum(s.unchanged for s in summaries)
        total_errors = sum(1 for s in summaries if s.error)

        console.print(
            f"\n[bold]Total:[/bold] "
            f"[green]+{total_added}[/green] "
            f"[yellow]~{total_updated}[/yellow] "
            f"[red]-{total_deleted}[/red] "
            f"[dim]={total_unchanged}[/dim] chunks"
        )

        if total_errors > 0:
            console.print(f"[red]Errors: {total_errors}[/red]")
    else:
        # Regular ingestion (backward compatible)
        summary = run_ingest_pipeline(
            paths,
            embedding_provider=embedding_provider,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        typer.echo(
            f"Ingested {summary.added} chunks into collection '{summary.collection}' "
            f"(dim={summary.vector_dim}) in {summary.duration_ms}ms."
        )


if __name__ == "__main__":
    app()
