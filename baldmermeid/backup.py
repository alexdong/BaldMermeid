"""Backup manager for MagicPlan data."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from .client import MagicPlanClient
from .models import (
    APIInfo,
    FilesIndex,
    PageInfo,
    Plan,
    Project,
    ProjectsIndex,
    Room,
    RoomsIndex,
    SyncLog,
    SyncMetadata,
)
from .logger import (
    log_function_entry, log_function_exit, log_variable_state, 
    log_file_operation, log_progress, log_exception
)

console = Console()
logger = logging.getLogger("magicplan_backup")


class BackupManager:
    """Manages local backup of MagicPlan data."""

    def __init__(self, data_dir: Path, client: MagicPlanClient) -> None:
        log_function_entry(logger, "BackupManager.__init__", data_dir=str(data_dir))
        
        self.data_dir = data_dir
        self.client = client
        self.sync_metadata = SyncMetadata()
        
        log_variable_state(logger, {
            "data_dir": str(data_dir),
            "client_type": type(client).__name__,
            "sync_metadata_logs": len(self.sync_metadata.logs)
        }, "BackupManager.__init__")
        
        logger.info(f"💼 Backup manager initialized for directory: {data_dir}")
        log_function_exit(logger, "BackupManager.__init__")

    def setup_directories(self) -> None:
        """Create local directory structure."""
        log_function_entry(logger, "setup_directories")
        
        directories = [
            self.data_dir / "metadata",
            self.data_dir / "projects",
        ]
        
        logger.info(f"📁 Setting up directory structure in: {self.data_dir}")
        
        for directory in directories:
            logger.debug(f"📁 Creating directory: {directory}")
            directory.mkdir(parents=True, exist_ok=True)
            log_file_operation(logger, "Directory created", directory, True)
        
        logger.info(f"✅ Directory structure setup complete in: {self.data_dir}")
        log_function_exit(logger, "setup_directories")

    def _log_operation(
        self,
        operation: str,
        status: str,
        project_id: Optional[str] = None,
        message: Optional[str] = None,
        error_details: Optional[str] = None,
    ) -> None:
        """Log sync operation."""
        log_entry = SyncLog(
            operation=operation,
            status=status,
            project_id=project_id,
            message=message,
            error_details=error_details,
        )
        self.sync_metadata.logs.append(log_entry)

    def _save_json(self, data: Any, file_path: Path) -> None:
        """Save data as JSON file."""
        logger.debug(f"💾 Saving JSON data to: {file_path}")
        
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            if hasattr(data, 'model_dump'):
                json_data = data.model_dump(mode='json')
                logger.debug(f"💾 Converted Pydantic model to dict")
            else:
                json_data = data
                logger.debug(f"💾 Using data as-is: {type(data).__name__}")
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, indent=2, ensure_ascii=False, default=str)
            
            file_size = file_path.stat().st_size
            logger.debug(f"💾 Saved {file_size} bytes to {file_path.name}")
            log_file_operation(logger, "JSON saved", file_path, True)
            
        except Exception as e:
            logger.error(f"💾 Failed to save JSON to {file_path}: {e}")
            log_file_operation(logger, "JSON save failed", file_path, False)
            log_exception(logger, "_save_json", e)
            raise

    def _load_json(self, file_path: Path, model_class: Any = None) -> Any:
        """Load JSON file with optional model validation."""
        if not file_path.exists():
            return None

        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        if model_class:
            return model_class.model_validate(data)

        return data

    def _extract_rooms_from_plan(self, plan: Plan) -> List[Room]:
        """Extract room data from plan."""
        rooms = []
        if plan.plan_data and plan.plan_data.floors:
            for floor_data in plan.plan_data.floors:
                # Floor data from API is raw dict format, need to handle accordingly
                if isinstance(floor_data, dict) and 'objects' in floor_data:
                    # Extract room-like objects from floor objects
                    for obj in floor_data.get('objects', []):
                        if obj.get('type') == 'room' or 'room' in obj.get('uid', '').lower():
                            try:
                                room = Room(
                                    id=obj.get('uid', obj.get('id', '')),
                                    name=obj.get('name', 'Unnamed Room'),
                                    area=obj.get('area'),
                                    dimensions=obj.get('dimensions'),
                                    properties=obj.get('properties', {})
                                )
                                rooms.append(room)
                            except Exception as e:
                                logger.debug(f"⚠️ Could not parse room object: {e}")
                                continue
        return rooms

    async def _download_plan_images(self, plan: Plan, project_dir: Path) -> None:
        """Download SVG images and other images from plan data."""
        if not plan.plan_data or not plan.plan_data.floors:
            return

        images_dir = project_dir / "images"
        images_dir.mkdir(exist_ok=True)
        
        image_urls = []
        
        for floor_data in plan.plan_data.floors:
            if isinstance(floor_data, dict):
                # Floor-level image
                if 'image' in floor_data and floor_data['image']:
                    image_url = floor_data['image']
                    floor_name = floor_data.get('name', 'floor').replace(' ', '_').lower()
                    image_urls.append((image_url, f"{floor_name}.svg"))
                
                # Room-level images  
                if 'rooms' in floor_data:
                    for room_data in floor_data['rooms']:
                        if isinstance(room_data, dict) and 'image' in room_data and room_data['image']:
                            image_url = room_data['image']
                            room_name = room_data.get('name', 'room').replace(' ', '_').lower()
                            room_uid = room_data.get('uid', 'unknown')
                            image_urls.append((image_url, f"room_{room_name}_{room_uid}.svg"))

        if image_urls:
            logger.info(f"📸 Downloading {len(image_urls)} plan images (SVGs)")
            
            for image_url, filename in image_urls:
                if not image_url:
                    continue
                    
                file_path = images_dir / filename
                logger.info(f"📸 Downloading {filename}...")

                success = await self.client.download_file(
                    image_url, file_path, None, None
                )

                if success:
                    logger.info(f"✅ Downloaded SVG: {filename}")
                else:
                    logger.warning(f"⚠️ Failed to download SVG: {filename}")

    async def backup_projects_index(self) -> List[str]:
        """Backup projects index and return all project IDs with pagination."""
        log_function_entry(logger, "backup_projects_index")
        
        try:
            logger.info("📋 Starting paginated projects index backup")
            
            all_projects = []
            page = 1
            page_size = 100  # Larger page size for efficiency
            total_discovered = 0
            
            while True:
                logger.info(f"📄 Fetching projects page {page} (size: {page_size})")
                
                projects, page_info = await self.client.get_projects(page=page, page_size=page_size)
                
                if not projects:
                    logger.warning(f"⚠️ No projects found on page {page}")
                    break
                
                all_projects.extend(projects)
                
                if page_info:
                    total_discovered = page_info.total_count
                    logger.info(f"📊 Page {page}/{page_info.total_pages}: Added {len(projects)} projects, total so far: {len(all_projects)}/{total_discovered}")
                    
                    log_variable_state(logger, {
                        "current_page": page_info.current_page,
                        "total_pages": page_info.total_pages,
                        "page_projects": len(projects),
                        "total_projects_so_far": len(all_projects),
                        "expected_total": page_info.total_count
                    }, f"backup_projects_index page {page}")
                    
                    # Check if we have more pages
                    if page_info.next_page is None or page >= page_info.total_pages:
                        logger.info(f"🏁 Reached last page ({page_info.total_pages})")
                        break
                    
                    page = page_info.next_page
                else:
                    logger.warning("⚠️ No pagination info received, assuming last page")
                    break
            
            logger.info(f"🏆 DISCOVERY COMPLETE: Found {len(all_projects)} total projects")
            
            if total_discovered > 0 and len(all_projects) != total_discovered:
                logger.warning(f"⚠️ Mismatch: Expected {total_discovered} projects, got {len(all_projects)}")
            
            projects_index = ProjectsIndex(
                projects=all_projects,
                total_count=len(all_projects)
            )
            logger.debug(f"📊 Created projects index with {len(all_projects)} entries")

            index_path = self.data_dir / "projects" / "index.json"
            logger.info(f"💾 Saving complete projects index to: {index_path}")
            self._save_json(projects_index, index_path)

            project_ids = [p.id for p in all_projects]
            logger.info(f"🎩 Extracted {len(project_ids)} project IDs")
            
            self._log_operation(
                operation="backup_projects_index",
                status="success",
                message=f"Backed up {len(all_projects)} projects across {page-1} pages"
            )
            
            logger.info(f"✅ Projects index backup completed successfully - {len(all_projects)} projects")
            log_function_exit(logger, "backup_projects_index", project_ids)
            return project_ids

        except Exception as e:
            logger.error(f"❌ Projects index backup failed: {e}")
            self._log_operation(
                operation="backup_projects_index",
                status="error",
                error_details=str(e)
            )
            log_exception(logger, "backup_projects_index", e)
            raise

    async def backup_project_data(self, project_id: str) -> None:
        """Backup all data for a specific project."""
        project_dir = self.data_dir / "projects" / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Backup project details
            project = await self.client.get_project(project_id)
            project_path = project_dir / "project.json"
            self._save_json(project, project_path)

            # Backup project plan
            plan = await self.client.get_project_plan(project_id)
            if plan:
                plan_path = project_dir / "plan.json"
                self._save_json(plan, plan_path)

                # Download SVG images from plan data
                await self._download_plan_images(plan, project_dir)

                # Extract and backup rooms
                rooms = self._extract_rooms_from_plan(plan)
                if rooms:
                    rooms_dir = project_dir / "rooms"
                    rooms_dir.mkdir(exist_ok=True)

                    rooms_index = RoomsIndex(
                        rooms=rooms,
                        total_count=len(rooms),
                        project_id=project_id
                    )
                    rooms_index_path = rooms_dir / "index.json"
                    self._save_json(rooms_index, rooms_index_path)

                    # Save individual room files
                    for room in rooms:
                        room_path = rooms_dir / f"{room.id}.json"
                        self._save_json(room, room_path)

            # Backup project files
            files = await self.client.get_project_files(project_id)
            if files:
                files_dir = project_dir / "files"
                files_dir.mkdir(exist_ok=True)

                files_index = FilesIndex(
                    files=files,
                    total_count=len(files),
                    project_id=project_id
                )
                files_index_path = files_dir / "index.json"
                self._save_json(files_index, files_index_path)

                # Download actual files
                await self._download_project_files(files, files_dir)

            self._log_operation(
                operation="backup_project_data",
                status="success",
                project_id=project_id,
                message=f"Backed up project with {len(files) if files else 0} files"
            )

        except Exception as e:
            self._log_operation(
                operation="backup_project_data",
                status="error",
                project_id=project_id,
                error_details=str(e)
            )
            console.print(f"❌ Failed to backup project {project_id}: {e}")
            raise

    async def _download_project_files(self, files: List, files_dir: Path) -> None:
        """Download all files for a project."""
        if not files:
            return

        logger.info(f"🔄 Starting download of {len(files)} files")

        for file_info in files:
            # Access the correct URL from the nested file object
            file_url = None
            if hasattr(file_info, 'file') and hasattr(file_info.file, 'url'):
                file_url = file_info.file.url
            elif hasattr(file_info, 'url'):
                file_url = file_info.url
            
            if not file_url:
                logger.warning(f"⚠️ No URL found for file {file_info.id}")
                continue

            # Determine file extension from filename or filetype
            ext = ""
            filename = getattr(file_info, 'filename', None) or getattr(file_info, 'name', None)
            if filename and "." in filename:
                ext = Path(filename).suffix
            elif hasattr(file_info, 'filetype'):
                ext_map = {
                    "image/jpeg": ".jpg",
                    "image/png": ".png", 
                    "image/gif": ".gif",
                    "image/svg+xml": ".svg",
                    "application/pdf": ".pdf",
                    "text/plain": ".txt",
                }
                ext = ext_map.get(file_info.filetype, "")

            # Use original filename if available, otherwise use ID with extension
            if filename:
                file_path = files_dir / filename
            else:
                file_path = files_dir / f"{file_info.id}{ext}"
            
            logger.info(f"📁 Downloading {filename or file_info.id}...")

            success = await self.client.download_file(
                file_url, file_path, None, None
            )

            if success:
                logger.info(f"✅ Downloaded: {filename or file_info.id}")
            else:
                logger.warning(f"❌ Failed to download: {filename or file_info.id}")

    async def backup_all(self, limit_percent: Optional[float] = None) -> None:
        """Perform complete backup of all MagicPlan data."""
        log_function_entry(logger, "backup_all")
        
        logger.info("🚀 Starting complete MagicPlan data backup")
        
        # Setup directory structure
        logger.info("📁 Setting up local directory structure")
        self.setup_directories()

        # Test API connection
        logger.info("🔍 Testing API connectivity before backup")
        if not await self.client.test_connection():
            error_msg = "API connection test failed - cannot proceed with backup"
            logger.error(f"❌ {error_msg}")
            raise Exception(error_msg)
        logger.info("✅ API connection verified")

        # Backup projects index
        logger.info("📋 Starting projects index backup")
        all_project_ids = await self.backup_projects_index()
        logger.info(f"📊 Found {len(all_project_ids)} total projects")
        
        # Apply limit if specified
        if limit_percent is not None:
            limit_count = max(1, int(len(all_project_ids) * limit_percent / 100))
            project_ids = all_project_ids[:limit_count]
            logger.info(f"🎯 Limiting backup to {limit_percent}% = {limit_count} projects")
        else:
            project_ids = all_project_ids
            logger.info(f"📊 Backing up all {len(project_ids)} projects")
        
        log_variable_state(logger, {
            "total_discovered": len(all_project_ids),
            "projects_to_backup": len(project_ids),
            "limit_percent": limit_percent,
            "first_few_ids": project_ids[:3] if len(project_ids) > 0 else [],
            "data_dir": str(self.data_dir)
        }, "backup_all before project loop")

        # Backup each project
        failed_projects = []
        
        logger.info("🔄 Starting individual project backups")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            
            main_task = progress.add_task(
                "Backing up projects...", 
                total=len(project_ids)
            )

            for i, project_id in enumerate(project_ids, 1):
                logger.info(f"💼 Processing project {i}/{len(project_ids)}: {project_id}")
                
                progress.update(
                    main_task, 
                    completed=i-1,
                    description=f"Backing up project {i}/{len(project_ids)}: {project_id}"
                )
                
                log_progress(logger, i-1, len(project_ids), "projects")

                try:
                    await self.backup_project_data(project_id)
                    logger.info(f"✅ Successfully backed up project {project_id}")
                except Exception as e:
                    logger.error(f"❌ Failed to backup project {project_id}: {e}")
                    failed_projects.append((project_id, str(e)))
                    log_exception(logger, f"backup_all.project_{project_id}", e)

            progress.update(main_task, completed=len(project_ids))
            logger.info("🏁 Completed all project backups")

        # Update sync metadata
        logger.info("📊 Updating sync metadata")
        self.sync_metadata.last_full_sync = datetime.now()
        self.sync_metadata.total_projects = len(project_ids)
        
        log_variable_state(logger, {
            "last_full_sync": self.sync_metadata.last_full_sync,
            "total_projects": self.sync_metadata.total_projects,
            "total_logs": len(self.sync_metadata.logs),
            "failed_count": len(failed_projects)
        }, "backup_all sync metadata")

        # Save metadata
        logger.info("💾 Saving backup metadata")
        await self._save_metadata()

        # Summary
        successful = len(project_ids) - len(failed_projects)
        
        logger.info(f"🏆 BACKUP SUMMARY:")
        logger.info(f"   ✅ {successful} projects backed up successfully")
        logger.info(f"   ❌ {len(failed_projects)} projects failed")
        logger.info(f"   🔢 Total API requests: {self.client.request_count}")
        logger.info(f"   📁 Data saved to: {self.data_dir}")
        
        if failed_projects:
            logger.warning(f"⚠️ Failed projects details:")
            for project_id, error in failed_projects:
                logger.warning(f"   - {project_id}: {error}")
        
        logger.info("✅ Full backup process completed")
        log_function_exit(logger, "backup_all")

    async def _save_metadata(self) -> None:
        """Save sync metadata and API info."""
        log_function_entry(logger, "_save_metadata")
        
        # Save sync metadata
        sync_path = self.data_dir / "metadata" / "sync_log.json"
        logger.info(f"💾 Saving sync metadata to: {sync_path}")
        logger.debug(f"📊 Sync log contains {len(self.sync_metadata.logs)} entries")
        self._save_json(self.sync_metadata, sync_path)

        # Save API info
        api_info = APIInfo(
            customer_id=self.client.customer_id,
            last_sync=datetime.now(),
            total_requests=self.client.request_count,
            total_projects_discovered=self.sync_metadata.total_projects,
            total_pages_processed=getattr(self, '_pages_processed', 0)
        )
        
        log_variable_state(logger, {
            "customer_id": api_info.customer_id[:8] + "...",
            "total_requests": api_info.total_requests,
            "last_sync": str(api_info.last_sync)
        }, "_save_metadata api_info")
        
        api_path = self.data_dir / "metadata" / "api_info.json"
        logger.info(f"💾 Saving API info to: {api_path}")
        self._save_json(api_info, api_path)
        
        logger.info("✅ Metadata saved successfully")
        log_function_exit(logger, "_save_metadata")