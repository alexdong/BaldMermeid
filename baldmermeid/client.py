"""MagicPlan API client."""

import asyncio
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from rich.console import Console
from rich.progress import Progress, TaskID

from .models import FileInfo, Plan, Project, ProjectSummary, PageInfo
from .logger import log_api_request, log_function_entry, log_function_exit, log_variable_state, log_exception

console = Console()
logger = logging.getLogger("magicplan_backup")


class MagicPlanAPIError(Exception):
    """MagicPlan API error."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class MagicPlanClient:
    """MagicPlan API client with authentication and rate limiting."""

    def __init__(
        self,
        api_key: str,
        customer_id: str,
        base_url: str = "https://cloud.magicplan.app/api/v2",
    ) -> None:
        log_function_entry(logger, "MagicPlanClient.__init__", 
                          customer_id=customer_id[:8] + "...", base_url=base_url)
        
        self.api_key = api_key
        self.customer_id = customer_id
        self.base_url = base_url
        self.session: Optional[httpx.AsyncClient] = None
        self.request_count = 0
        
        log_variable_state(logger, {
            "customer_id": customer_id[:8] + "...",
            "base_url": base_url,
            "request_count": self.request_count
        }, "MagicPlanClient.__init__")
        
        logger.info(f"🔧 MagicPlan client initialized for customer {customer_id[:8]}...")

    async def __aenter__(self) -> "MagicPlanClient":
        """Async context manager entry."""
        log_function_entry(logger, "MagicPlanClient.__aenter__")
        
        logger.info("🔌 Setting up HTTP session with authentication headers")
        
        self.session = httpx.AsyncClient(
            headers={
                "customer": self.customer_id,
                "key": self.api_key,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )
        
        logger.info("✅ HTTP session established")
        log_function_exit(logger, "MagicPlanClient.__aenter__", "MagicPlanClient")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        log_function_entry(logger, "MagicPlanClient.__aexit__")
        
        if self.session:
            logger.info("🔌 Closing HTTP session")
            await self.session.aclose()
            logger.info("✅ HTTP session closed")
        
        logger.info(f"📊 Total API requests made: {self.request_count}")
        log_function_exit(logger, "MagicPlanClient.__aexit__")

    async def _request(
        self, method: str, endpoint: str, **kwargs: Any
    ) -> httpx.Response:
        """Make authenticated request with error handling."""
        if not self.session:
            error_msg = "Client not initialized. Use async context manager."
            logger.error(f"❌ {error_msg}")
            raise MagicPlanAPIError(error_msg)

        url = f"{self.base_url}{endpoint}"
        self.request_count += 1
        
        log_api_request(logger, method, url)
        logger.debug(f"🔢 Request count: {self.request_count}")

        try:
            response = await self.session.request(method, url, **kwargs)
            log_api_request(logger, method, url, response.status_code)
            
            response.raise_for_status()
            
            logger.debug(f"📦 Response size: {len(response.content)} bytes")
            return response
            
        except httpx.HTTPStatusError as e:
            error_msg = f"HTTP {e.response.status_code}: {e.response.text}"
            logger.error(f"🌐 API Error: {error_msg}")
            raise MagicPlanAPIError(
                error_msg,
                status_code=e.response.status_code,
            ) from e
        except httpx.RequestError as e:
            error_msg = f"Request error: {str(e)}"
            logger.error(f"🌐 Request Error: {error_msg}")
            raise MagicPlanAPIError(error_msg) from e

    async def get_projects(self, page: int = 1, page_size: int = 50) -> tuple[List[ProjectSummary], Optional[PageInfo]]:
        """Get list of projects with pagination support."""
        log_function_entry(logger, "get_projects", page=page, page_size=page_size)
        
        logger.info(f"🔍 Fetching projects page {page} (size: {page_size}) from API")
        response = await self._request("GET", f"/projects?page={page}&limit={page_size}")
        data = response.json()
        
        log_variable_state(logger, {
            "response_type": type(data).__name__,
            "response_keys": list(data.keys()) if isinstance(data, dict) else "not_dict",
            "has_data": "data" in data if isinstance(data, dict) else False,
            "has_page_info": "page_info" in data if isinstance(data, dict) else False
        }, "get_projects response")

        # Extract projects data from response
        if isinstance(data, dict) and "data" in data:
            projects_data = data["data"]
            logger.debug(f"📋 Found {len(projects_data)} projects in 'data' key")
        else:
            logger.error(f"🚫 Unexpected response format: {data}")
            projects_data = []

        # Extract pagination info
        page_info = None
        if isinstance(data, dict) and "page_info" in data:
            try:
                page_info = PageInfo.model_validate(data["page_info"])
                logger.info(f"📊 Pagination: page {page_info.current_page}/{page_info.total_pages}, total: {page_info.total_count}")
            except Exception as e:
                logger.warning(f"⚠️ Could not parse page_info: {e}")

        logger.info(f"📊 Processing {len(projects_data)} raw project entries")
        
        projects = []
        for i, project_data in enumerate(projects_data):
            try:
                project = ProjectSummary.model_validate(project_data)
                projects.append(project)
                logger.debug(f"✅ Parsed project {i+1}: {project.id} - {project.name}")
            except Exception as e:
                logger.warning(f"⚠️ Could not parse project {i+1}: {e}")
                log_exception(logger, "get_projects.parse_project", e)
                continue

        logger.info(f"✅ Successfully parsed {len(projects)} projects")
        log_function_exit(logger, "get_projects", f"{len(projects)} projects, page_info: {page_info is not None}")
        return projects, page_info

    async def get_project(self, project_id: str) -> Project:
        """Get detailed project information."""
        log_function_entry(logger, "get_project", project_id=project_id)
        
        logger.info(f"📋 Fetching detailed information for project: {project_id}")
        response = await self._request("GET", f"/projects/{project_id}")
        raw_data = response.json()
        
        # Extract project data from response wrapper
        if isinstance(raw_data, dict) and "data" in raw_data:
            data = raw_data["data"]
            logger.debug("📋 Extracted project data from 'data' wrapper")
        else:
            data = raw_data
            logger.debug("📋 Using response data directly")
        
        log_variable_state(logger, {
            "project_id": project_id,
            "response_keys": list(data.keys()) if isinstance(data, dict) else "not_dict",
            "project_name": data.get("name", "unknown") if isinstance(data, dict) else "unknown",
            "has_wrapper": "data" in raw_data if isinstance(raw_data, dict) else False
        }, "get_project response")

        try:
            project = Project.model_validate(data)
            logger.info(f"✅ Successfully parsed project: {project.name}")
            log_function_exit(logger, "get_project", project)
            return project
        except Exception as e:
            logger.warning(f"⚠️ Could not parse project {project_id}: {e}")
            log_exception(logger, "get_project.parse", e)
            
            # Return minimal project data
            fallback_project = Project(
                id=project_id,
                name=data.get("name", f"Project {project_id}"),
                external_reference_id=data.get("external_reference_id"),
                thumbnail_url=data.get("thumbnail_url"),
                assignee=data.get("assignee"),
                user_created=data.get("user_created"),
                user_modified=data.get("user_modified"),
                archived_at=data.get("archived_at")
            )
            logger.info(f"🔄 Created fallback project object: {fallback_project.name}")
            log_function_exit(logger, "get_project", fallback_project)
            return fallback_project

    async def get_project_plan(self, project_id: str) -> Optional[Plan]:
        """Get project plan with spatial data."""
        log_function_entry(logger, "get_project_plan", project_id=project_id)
        
        logger.info(f"🗺️  Fetching plan for project: {project_id}")
        try:
            response = await self._request("GET", f"/projects/{project_id}/plan")
            raw_data = response.json()

            # Extract plan data from response wrapper
            if isinstance(raw_data, dict) and "data" in raw_data:
                data = raw_data["data"]
                logger.debug("🗺️  Extracted plan data from 'data' wrapper")
            else:
                data = raw_data
                logger.debug("🗺️  Using response data directly")

            log_variable_state(logger, {
                "project_id": project_id,
                "plan_id": data.get("id", "unknown") if isinstance(data, dict) else "unknown",
                "plan_name": data.get("name", "unknown") if isinstance(data, dict) else "unknown",
                "has_plan_data": "plan_data" in data if isinstance(data, dict) else False,
                "room_count": data.get("plan_data", {}).get("room_count", 0) if isinstance(data, dict) else 0
            }, "get_project_plan response")

            plan = Plan.model_validate(data)
            logger.info(f"✅ Successfully parsed plan: {plan.name} ({plan.plan_data.room_count if plan.plan_data else 0} rooms)")
            log_function_exit(logger, "get_project_plan", plan)
            return plan
            
        except MagicPlanAPIError as e:
            if e.status_code == 404:
                logger.info(f"ℹ️  No plan found for project {project_id}")
                log_function_exit(logger, "get_project_plan", None)
                return None
            raise
        except Exception as e:
            logger.warning(f"⚠️  Could not parse plan for {project_id}: {e}")
            log_exception(logger, "get_project_plan.parse", e)
            log_function_exit(logger, "get_project_plan", None)
            return None

    async def get_project_files(self, project_id: str) -> List[FileInfo]:
        """Get list of project files with pagination support."""
        log_function_entry(logger, "get_project_files", project_id=project_id)
        
        logger.info(f"📁 Fetching files for project: {project_id}")
        try:
            all_files = []
            page = 1
            
            while True:
                logger.debug(f"📄 Fetching files page {page} for project {project_id}")
                response = await self._request("GET", f"/projects/{project_id}/files?page={page}")
                raw_data = response.json()

                # Extract files data from response wrapper  
                if isinstance(raw_data, dict) and "data" in raw_data:
                    files_data = raw_data["data"]
                    logger.debug(f"📁 Extracted {len(files_data)} files from 'data' wrapper")
                else:
                    files_data = raw_data if isinstance(raw_data, list) else []
                    logger.debug(f"📁 Using response data directly: {len(files_data)} files")

                if not files_data:
                    logger.debug(f"📁 No files found on page {page}, stopping pagination")
                    break

                # Check pagination info
                page_info = None
                if isinstance(raw_data, dict) and "page_info" in raw_data:
                    page_info = raw_data["page_info"]
                    logger.debug(f"📊 Files page {page}/{page_info.get('total_pages', '?')}")

                # Parse files from this page
                page_files = []
                for i, file_data in enumerate(files_data):
                    try:
                        file_info = FileInfo.model_validate(file_data)
                        page_files.append(file_info)
                        logger.debug(f"✅ Parsed file {i+1}: {file_info.filename} ({file_info.file.size} bytes)")
                    except Exception as e:
                        logger.warning(f"⚠️  Could not parse file {i+1}: {e}")
                        log_exception(logger, "get_project_files.parse_file", e)
                        continue

                all_files.extend(page_files)
                
                # Check if we need to fetch more pages
                if page_info and page_info.get("next_page"):
                    page = page_info["next_page"]
                else:
                    break

            log_variable_state(logger, {
                "project_id": project_id,
                "total_files": len(all_files),
                "pages_fetched": page,
                "first_file": all_files[0].filename if all_files else "none"
            }, "get_project_files complete")

            logger.info(f"✅ Successfully parsed {len(all_files)} files across {page} pages")
            log_function_exit(logger, "get_project_files", all_files)
            return all_files

        except MagicPlanAPIError as e:
            if e.status_code == 404:
                logger.info(f"ℹ️  No files found for project {project_id}")
                log_function_exit(logger, "get_project_files", [])
                return []
            raise

    async def download_file(
        self, file_url: str, local_path: Path, progress: Optional[Progress] = None, task_id: Optional[TaskID] = None
    ) -> bool:
        """Download a file to local path."""
        if not self.session:
            raise MagicPlanAPIError("Client not initialized")

        try:
            async with self.session.stream("GET", file_url) as response:
                response.raise_for_status()
                
                total_size = int(response.headers.get("content-length", 0))
                if progress and task_id:
                    progress.update(task_id, total=total_size)

                local_path.parent.mkdir(parents=True, exist_ok=True)
                
                with open(local_path, "wb") as f:
                    downloaded = 0
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        f.write(chunk)
                        downloaded += len(chunk)
                        if progress and task_id:
                            progress.update(task_id, completed=downloaded)

            return True

        except Exception as e:
            console.print(f"❌ Failed to download file: {e}")
            return False

    async def test_connection(self) -> bool:
        """Test API connection and authentication."""
        log_function_entry(logger, "test_connection")
        
        try:
            logger.info("🔍 Testing API connection using /workspace endpoint")
            # Use /workspace endpoint for connectivity test as recommended by docs
            response = await self._request("GET", "/workspace")
            
            logger.info("✅ API connection and authentication successful")
            log_function_exit(logger, "test_connection", True)
            return True
        except Exception as e:
            logger.error(f"❌ API connection test failed: {e}")
            log_exception(logger, "test_connection", e)
            log_function_exit(logger, "test_connection", False)
            return False