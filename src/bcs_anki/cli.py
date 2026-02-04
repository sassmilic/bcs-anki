"""Command-line interface for BCS-Anki flashcard generator."""

import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from . import __version__
from .config import Settings, create_default_config, load_config
from .csv_generator import count_cards, validate_csv
from .logging_config import setup_logging
from .processor import copy_images_to_anki, process_words
from .progress import ProgressTracker, get_progress_file_path, read_words_file

console = Console()


def print_banner() -> None:
    """Print the application banner."""
    banner = """
╔══════════════════════════════════════════╗
║     BCS-Anki Flashcard Generator         ║
║     Bosnian/Croatian/Serbian → Anki      ║
╚══════════════════════════════════════════╝
    """
    console.print(banner, style="bold cyan")


@click.group()
@click.version_option(version=__version__, prog_name="bcs-anki")
def main() -> None:
    """BCS-to-Anki Flashcard Generator CLI Tool.

    Generate Anki flashcards with definitions, example sentences,
    and images for Bosnian/Croatian/Serbian vocabulary.
    """
    pass


@main.command()
@click.argument("input_file", type=click.Path(exists=True))
@click.option(
    "-o",
    "--output",
    "output_file",
    type=click.Path(),
    help="Output CSV file path",
)
@click.option(
    "-c",
    "--config",
    "config_file",
    type=click.Path(exists=True),
    help="Path to config file",
)
@click.option(
    "--anki-media",
    type=click.Path(),
    help="Path to Anki media folder (overrides config)",
)
@click.option(
    "-r",
    "--resume",
    is_flag=True,
    help="Resume from checkpoint if available",
)
@click.option(
    "--fresh",
    is_flag=True,
    help="Ignore checkpoint and start fresh",
)
@click.option(
    "-v",
    "--verbose",
    is_flag=True,
    help="Verbose output",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Show what would be processed without making API calls",
)
def generate(
    input_file: str,
    output_file: str | None,
    config_file: str | None,
    anki_media: str | None,
    resume: bool,
    fresh: bool,
    verbose: bool,
    dry_run: bool,
) -> None:
    """Generate Anki flashcards from a word list.

    INPUT_FILE is a text file with one word or phrase per line.
    """
    print_banner()

    # Load configuration
    try:
        settings = load_config(config_file)
    except Exception as e:
        console.print(f"[red]Error loading config: {e}[/red]")
        sys.exit(1)

    # Override settings from CLI
    if anki_media:
        settings.anki_media_folder = anki_media

    # Check for API key
    if not settings.openai_api_key and not dry_run:
        console.print(
            "[red]Error: OpenAI API key not configured.[/red]\n"
            "Set OPENAI_API_KEY environment variable or add to config file."
        )
        sys.exit(1)

    # Set up logging
    setup_logging(settings.log_file, verbose)

    # Determine output file
    if not output_file:
        input_path = Path(input_file)
        output_file = str(Path(settings.output_folder) / f"{input_path.stem}_anki.csv")

    # Read words
    try:
        words = read_words_file(input_file)
    except FileNotFoundError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)

    if not words:
        console.print("[yellow]No words found in input file.[/yellow]")
        sys.exit(0)

    console.print(f"Found [bold]{len(words)}[/bold] words to process")
    console.print(f"Output file: [cyan]{output_file}[/cyan]")

    # Set up progress tracking
    progress_tracker = ProgressTracker(input_file, words)

    # Check for existing progress
    existing_progress = progress_tracker.load_progress()

    if existing_progress and not fresh:
        remaining = len(progress_tracker.get_remaining_words())
        completed = len(existing_progress.completed_words)

        if remaining == 0:
            console.print("[green]All words already processed![/green]")
            if not resume:
                console.print(
                    "Use [cyan]--fresh[/cyan] to start over, or "
                    "[cyan]bcs-anki status[/cyan] to view progress."
                )
            sys.exit(0)

        if resume:
            console.print(
                f"[yellow]Resuming:[/yellow] {completed} completed, "
                f"{remaining} remaining"
            )
        else:
            console.print(
                f"\n[yellow]Found existing progress:[/yellow] "
                f"{completed}/{len(words)} words completed."
            )
            if not click.confirm("Resume from checkpoint?", default=True):
                if click.confirm("Start fresh? (This will clear progress)", default=False):
                    progress_tracker.clear()
                    progress_tracker.init_fresh()
                else:
                    console.print("Aborted.")
                    sys.exit(0)
    else:
        if fresh and existing_progress:
            progress_tracker.clear()
        progress_tracker.init_fresh()

    # Process words
    if dry_run:
        console.print("\n[yellow]DRY RUN MODE - No API calls will be made[/yellow]\n")

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Processing words...", total=None)

            successful, failed, failed_words = process_words(
                words=words,
                settings=settings,
                output_path=output_file,
                progress_tracker=progress_tracker,
                dry_run=dry_run,
            )

            progress.update(task, completed=True)

    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted! Progress has been saved.[/yellow]")
        console.print(f"Run with [cyan]--resume[/cyan] to continue.")
        sys.exit(130)

    # Print summary
    console.print("\n" + "=" * 50)
    console.print("[bold]Processing Complete![/bold]\n")

    summary = Table(show_header=False, box=None)
    summary.add_column("Label", style="bold")
    summary.add_column("Value")

    summary.add_row("Successful:", f"[green]{successful}[/green]")
    summary.add_row("Failed:", f"[red]{failed}[/red]" if failed else "0")
    summary.add_row("Output:", f"[cyan]{output_file}[/cyan]")
    summary.add_row("Images:", f"[cyan]{settings.temp_image_folder}[/cyan]")

    console.print(summary)

    if failed_words:
        console.print(f"\n[red]Failed words:[/red] {', '.join(failed_words)}")

    # Remind about copying images
    if settings.anki_media_folder and not dry_run:
        console.print(
            f"\n[yellow]Remember to copy images to Anki:[/yellow]\n"
            f"  bcs-anki copy-media --from {settings.temp_image_folder} "
            f"--to {settings.anki_media_folder}"
        )


@main.command("copy-media")
@click.option(
    "--from",
    "from_folder",
    type=click.Path(exists=True),
    required=True,
    help="Source folder with images",
)
@click.option(
    "--to",
    "to_folder",
    type=click.Path(),
    required=True,
    help="Destination Anki media folder",
)
def copy_media(from_folder: str, to_folder: str) -> None:
    """Copy generated images to Anki media folder."""
    print_banner()

    to_path = Path(to_folder)
    if not to_path.exists():
        console.print(f"[red]Error: Destination folder does not exist: {to_folder}[/red]")
        sys.exit(1)

    console.print(f"Copying images from [cyan]{from_folder}[/cyan]")
    console.print(f"                  to [cyan]{to_folder}[/cyan]\n")

    copied, failed = copy_images_to_anki(from_folder, to_folder)

    console.print(f"\n[green]Copied:[/green] {copied} images")
    if failed:
        console.print(f"[red]Failed:[/red] {failed} images")


@main.command()
@click.argument("input_file", type=click.Path(exists=True))
def status(input_file: str) -> None:
    """Show processing progress for an input file."""
    print_banner()

    # Read words to get total
    try:
        words = read_words_file(input_file)
    except FileNotFoundError as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)

    progress_tracker = ProgressTracker(input_file, words)
    existing = progress_tracker.load_progress()

    if not existing:
        console.print(f"[yellow]No progress found for {input_file}[/yellow]")
        console.print(f"Total words: {len(words)}")
        return

    summary = progress_tracker.get_summary()

    table = Table(title=f"Progress for {input_file}")
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")

    table.add_row("Status", summary["status"])
    table.add_row("Total words", str(summary["total"]))
    table.add_row("Completed", f"[green]{summary['completed']}[/green]")
    table.add_row("Failed", f"[red]{summary['failed']}[/red]" if summary["failed"] else "0")
    table.add_row("Remaining", str(summary["remaining"]))
    table.add_row("Last updated", summary.get("last_updated", "N/A"))

    console.print(table)

    # Show progress bar
    if summary["total"] > 0:
        pct = (summary["completed"] / summary["total"]) * 100
        console.print(f"\nProgress: [bold]{pct:.1f}%[/bold]")

    # Show failed words
    if existing.failed_words:
        console.print(f"\n[red]Failed words:[/red]")
        for word in existing.failed_words:
            console.print(f"  - {word}")


@main.command()
@click.argument("csv_file", type=click.Path(exists=True))
def validate(csv_file: str) -> None:
    """Validate an Anki CSV file for correct format."""
    print_banner()

    console.print(f"Validating: [cyan]{csv_file}[/cyan]\n")

    is_valid, errors = validate_csv(csv_file)
    counts = count_cards(csv_file)

    # Show card counts
    table = Table(title="Card Counts")
    table.add_column("Type", style="bold")
    table.add_column("Count", justify="right")

    table.add_row("Total cards", str(counts["total"]))
    table.add_row("Cloze cards", str(counts["cloze"]))
    table.add_row("Basic (reversed)", str(counts["basic_reversed"]))

    console.print(table)

    if is_valid:
        console.print("\n[green]✓ CSV file is valid for Anki import![/green]")
    else:
        console.print(f"\n[red]✗ Found {len(errors)} error(s):[/red]")
        for error in errors[:10]:  # Show first 10 errors
            console.print(f"  - {error}")
        if len(errors) > 10:
            console.print(f"  ... and {len(errors) - 10} more")
        sys.exit(1)


@main.command("init-config")
@click.option(
    "-o",
    "--output",
    default="config.yaml",
    help="Output path for config file",
)
def init_config(output: str) -> None:
    """Create a default configuration file."""
    print_banner()

    if Path(output).exists():
        if not click.confirm(f"{output} already exists. Overwrite?"):
            console.print("Aborted.")
            return

    create_default_config(output)
    console.print(f"[green]Created config file:[/green] {output}")
    console.print("\nEdit this file to add your API keys and customize settings.")


if __name__ == "__main__":
    main()
