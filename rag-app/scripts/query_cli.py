from __future__ import annotations

import json

import typer

from pipeline.query_pipeline import run_query_pipeline

app = typer.Typer(help="Query the RAG system.")


@app.callback()
def main() -> None:
    """Group entrypoint."""
    return None


@app.command()
def query(
    question: str = typer.Argument(..., help="Question to ask."),
    top_k: int | None = typer.Option(None, "--top-k"),
    embedding_provider: str | None = typer.Option(None, "--embedding-provider"),
    llm_provider: str | None = typer.Option(None, "--llm-provider"),
) -> None:
    result = run_query_pipeline(
        question,
        top_k=top_k,
        embedding_provider=embedding_provider,
        llm_provider=llm_provider,
    )
    typer.echo(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    app()
