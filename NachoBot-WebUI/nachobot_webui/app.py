from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .installer.config_manager import ConfigManager
from .installer.deployer import DeploymentManager
from .installer.env_check import check_environment
from .installer.logs import tail_log
from .installer.paths import repo_root
from .models import InstallPlan


def create_app(root: Path | None = None) -> FastAPI:
    resolved_root = (root or repo_root()).resolve()
    static_dir = Path(__file__).resolve().parent / "static"
    config_manager = ConfigManager(resolved_root)
    deployment_manager = DeploymentManager(resolved_root)

    app = FastAPI(title="NachoBot WebUI", version="0.1.0")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "repo_root": str(resolved_root)}

    @app.get("/api/env/check")
    def env_check() -> dict:
        return check_environment(resolved_root)

    @app.get("/api/config/defaults")
    def defaults() -> dict:
        return config_manager.defaults()

    @app.post("/api/config/apply")
    def apply_config(plan: InstallPlan) -> dict:
        return config_manager.apply(plan.model_dump())

    @app.post("/api/deploy/plan")
    def deploy_plan(plan: InstallPlan) -> dict:
        return deployment_manager.plan(plan.model_dump())

    @app.post("/api/deploy/start")
    def deploy_start(plan: InstallPlan) -> dict:
        plan_dict = plan.model_dump()
        config_result = None
        if plan.apply_config:
            config_result = config_manager.apply(plan_dict)
        deploy_result = deployment_manager.start(plan_dict)
        return {"config": config_result, "deploy": deploy_result}

    @app.post("/api/deploy/stop")
    def deploy_stop(plan: InstallPlan | None = None) -> dict:
        return deployment_manager.stop(plan.model_dump() if plan else None)

    @app.post("/api/deploy/restart")
    def deploy_restart(plan: InstallPlan) -> dict:
        return deployment_manager.restart(plan.model_dump())

    @app.get("/api/services/status")
    def service_status() -> dict:
        return {"services": deployment_manager.status()}

    @app.get("/api/logs/{service}")
    def logs(service: str, lines: int = 200) -> dict:
        return tail_log(resolved_root, service, lines=lines)

    @app.get("/assets/nachobot.png")
    def nachobot_art() -> FileResponse:
        art_path = resolved_root / "NachoBot" / "docs" / "Nachobot.png"
        if not art_path.exists():
            raise HTTPException(status_code=404, detail="NachoBot artwork was not found.")
        return FileResponse(art_path)

    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    return app


app = create_app()
