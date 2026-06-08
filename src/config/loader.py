"""YAML 配置加载器."""
import os
import re
from pathlib import Path
import yaml
from dotenv import load_dotenv


CONFIG_DIR = Path(__file__).parent
PROJECT_ROOT = CONFIG_DIR.parent.parent


def _load_env_file():
    """加载项目根目录的 .env 文件."""
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    else:
        load_dotenv()


# 模块加载时自动读取 .env
_load_env_file()


def _resolve_env_vars(value: str) -> str:
    """解析 ${ENV_VAR} 和 ${ENV_VAR:default} 占位符."""
    if not isinstance(value, str):
        return value
    pattern = re.compile(r'\$\{(\w+)(?::([^}]*))?\}')
    for match in pattern.finditer(value):
        env_var = match.group(1)
        default = match.group(2)
        env_value = os.environ.get(env_var)
        if env_value:
            value = value.replace(match.group(0), env_value)
        elif default is not None:
            value = value.replace(match.group(0), default)
        else:
            value = value.replace(match.group(0), "")
    return value


def _resolve_env_recursive(obj):
    if isinstance(obj, dict):
        return {k: _resolve_env_recursive(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_resolve_env_recursive(item) for item in obj]
    elif isinstance(obj, str):
        return _resolve_env_vars(obj)
    return obj


def load_settings() -> dict:
    with open(CONFIG_DIR / "settings.yaml", "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return _resolve_env_recursive(raw)


def load_route_matrix() -> dict:
    with open(CONFIG_DIR / "route_matrix.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_response_templates() -> dict:
    with open(CONFIG_DIR / "response_templates.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_tools_for_scene(stage: str, scene: str) -> list[str]:
    """查询路由矩阵，返回工具列表."""
    matrix = load_route_matrix()
    stage_routes = matrix.get("matrix", {}).get(stage, {})
    tools = stage_routes.get(scene, [])
    return tools if tools else []
