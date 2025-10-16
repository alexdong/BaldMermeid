"""Main CLI application for MagicPlan backup tool."""

import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .backup import BackupManager
from .client import MagicPlanClient
from .config import BackupConfig
from .logger import setup_logging

app = typer.Typer(help="MagicPlan API backup tool - downloads all customer data locally")
console = Console()


@app.command()
def backup(
    data_dir: Optional[Path] = typer.Option(
        None,
        "--data-dir",
        "-d",
        help="Directory to store backup data (default: ./data)"
    ),
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key",
        help="MagicPlan API key (or set MAGICPLAN_API_KEY env var)"
    ),
    customer_id: Optional[str] = typer.Option(
        None,
        "--customer-id",
        help="MagicPlan customer ID (or set MAGICPLAN_CUSTOMER_ID env var)"
    ),
    limit_percent: Optional[float] = typer.Option(
        None,
        "--limit-percent",
        "-l",
        help="Limit backup to percentage of total projects (e.g., 5.0 for 5%)"
    ),
) -> None:
    """Backup all MagicPlan data to local directory."""
    
    console.print(Panel.fit(
        "🏗️  MagicPlan Backup Tool\n"
        "Downloads all customer data through MagicPlan API",
        title="MagicPlan Backup",
        border_style="blue"
    ))

    try:
        # Load configuration
        if api_key and customer_id:
            config = BackupConfig(
                api_key=api_key,
                customer_id=customer_id,
                data_dir=data_dir or Path("./data")
            )
        else:
            config = BackupConfig.from_env(data_dir)

        config.validate_config()
        
        # Setup logging
        log_dir = config.data_dir / "logs"
        logger = setup_logging(log_dir, "INFO")
        
        logger.info("🚀 MagicPlan Backup Tool Started")
        logger.info(f"📍 Customer ID: {config.customer_id[:8]}...")
        logger.info(f"📁 Data directory: {config.data_dir}")
        logger.info(f"🌐 API URL: {config.api_base_url}")

        console.print(f"📍 Customer ID: {config.customer_id}")
        console.print(f"📁 Data directory: {config.data_dir}")
        console.print(f"🌐 API URL: {config.api_base_url}")
        console.print(f"📜 Log files: {log_dir}")

        # Run backup
        logger.info("🔄 Starting backup process")
        asyncio.run(_run_backup(config, limit_percent))
        logger.info("🏁 Backup process completed")

    except ValueError as e:
        console.print(f"❌ Configuration error: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n⏸️  Backup interrupted by user")
        sys.exit(1)
    except Exception as e:
        console.print(f"❌ Unexpected error: {e}")
        sys.exit(1)


@app.command()
def status(
    data_dir: Optional[Path] = typer.Option(
        None,
        "--data-dir", 
        "-d",
        help="Directory containing backup data (default: ./data)"
    )
) -> None:
    """Show backup status and statistics."""
    
    data_path = data_dir or Path("./data")
    
    if not data_path.exists():
        console.print(f"❌ No backup found at: {data_path}")
        return

    # Load metadata
    sync_log_path = data_path / "metadata" / "sync_log.json"
    api_info_path = data_path / "metadata" / "api_info.json"
    projects_index_path = data_path / "projects" / "index.json"

    table = Table(title="Backup Status")
    table.add_column("Item", style="cyan")
    table.add_column("Value", style="green")

    # Basic info
    table.add_row("Data Directory", str(data_path.resolve()))
    
    if api_info_path.exists():
        import json
        with open(api_info_path) as f:
            api_info = json.load(f)
        table.add_row("Customer ID", api_info.get("customer_id", "Unknown"))
        table.add_row("Last Sync", api_info.get("last_sync", "Never"))
        table.add_row("Total Requests", str(api_info.get("total_requests", 0)))

    if projects_index_path.exists():
        import json
        with open(projects_index_path) as f:
            projects_index = json.load(f)
        table.add_row("Total Projects", str(projects_index.get("total_count", 0)))

    # Count files
    total_files = 0
    if (data_path / "projects").exists():
        for project_dir in (data_path / "projects").iterdir():
            if project_dir.is_dir() and project_dir.name != "index.json":
                files_dir = project_dir / "files"
                if files_dir.exists():
                    total_files += len([f for f in files_dir.iterdir() if f.is_file() and f.name != "index.json"])

    table.add_row("Total Files", str(total_files))

    console.print(table)


@app.command()
def test(
    api_key: Optional[str] = typer.Option(
        None,
        "--api-key",
        help="MagicPlan API key (or set MAGICPLAN_API_KEY env var)"
    ),
    customer_id: Optional[str] = typer.Option(
        None,
        "--customer-id", 
        help="MagicPlan customer ID (or set MAGICPLAN_CUSTOMER_ID env var)"
    ),
) -> None:
    """Test API connection and authentication."""
    
    try:
        if api_key and customer_id:
            config = BackupConfig(
                api_key=api_key,
                customer_id=customer_id,
                data_dir=Path("./data")
            )
        else:
            config = BackupConfig.from_env()

        config.validate_config()
        
        console.print("🔍 Testing API connection...")
        asyncio.run(_test_connection(config))

    except ValueError as e:
        console.print(f"❌ Configuration error: {e}")
        sys.exit(1)
    except Exception as e:
        console.print(f"❌ Test failed: {e}")
        sys.exit(1)


async def _run_backup(config: BackupConfig, limit_percent: Optional[float] = None) -> None:
    """Run the backup process."""
    logger = logging.getLogger("magicplan_backup")
    logger.info("🔌 Initializing MagicPlan API client")
    
    async with MagicPlanClient(
        api_key=config.api_key,
        customer_id=config.customer_id,
        base_url=config.api_base_url
    ) as client:
        logger.info("💼 Creating backup manager")
        backup_manager = BackupManager(config.data_dir, client)
        
        logger.info("🚀 Starting full backup process")
        await backup_manager.backup_all(limit_percent=limit_percent)
        logger.info("✅ Backup process completed successfully")


async def _test_connection(config: BackupConfig) -> None:
    """Test API connection."""
    async with MagicPlanClient(
        api_key=config.api_key,
        customer_id=config.customer_id,
        base_url=config.api_base_url
    ) as client:
        success = await client.test_connection()
        if not success:
            raise Exception("Connection test failed")


if __name__ == "__main__":
    app()