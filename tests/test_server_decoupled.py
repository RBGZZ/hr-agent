"""Task 2: Server 不依赖 Agent 运行时 —— 验证解耦"""
import sys
from pathlib import Path

src_dir = str(Path(__file__).parent.parent / "src")
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)


def test_server_no_agent_import():
    """server.py 不应导入 runtime.agent 或 graph.provider"""
    import ast
    server_path = Path(__file__).parent.parent / "src" / "web" / "server.py"
    source = server_path.read_text(encoding="utf-8")
    tree = ast.parse(source)

    banned = {
        "runtime.agent": False,
        "graph.provider": False,
    }

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                for key in banned:
                    if alias.name.startswith(key):
                        banned[key] = True
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for key in banned:
                if module.startswith(key):
                    banned[key] = True

    for module_name, found in banned.items():
        assert not found, f"server.py should not import {module_name}"


def test_server_no_get_agent_function():
    """server.py 不应定义 _get_agent 函数"""
    server_path = Path(__file__).parent.parent / "src" / "web" / "server.py"
    source = server_path.read_text(encoding="utf-8")
    import ast
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            assert node.name != "_get_agent", "server.py should not have _get_agent()"
            assert node.name != "_get_provider", "server.py should not have _get_provider()"


def test_server_app_starts_without_llm():
    """app 应可导入而不触发 LLM Provider 初始化"""
    # 清理可能已缓存的模块
    for mod in list(sys.modules.keys()):
        if "graph.provider" in mod or "runtime.agent" in mod:
            del sys.modules[mod]

    from web.server import app
    assert app is not None
    assert app.title is not None


def test_runtime_agent_does_not_import_candidate_store():
    import ast
    from pathlib import Path

    agent_path = Path(__file__).parent.parent / "src" / "runtime" / "agent.py"
    tree = ast.parse(agent_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "tools.datastore"
        if isinstance(node, ast.Import):
            assert all(alias.name != "tools.datastore" for alias in node.names)


def test_agent_client_does_not_import_candidate_store():
    import ast
    from pathlib import Path

    main_path = Path(__file__).parent.parent / "src" / "agent_client" / "main.py"
    tree = ast.parse(main_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "tools.datastore"
        if isinstance(node, ast.Import):
            assert all(alias.name != "tools.datastore" for alias in node.names)


def test_agent_client_does_not_import_local_tools_package():
    import ast
    from pathlib import Path

    main_path = Path(__file__).parent.parent / "src" / "agent_client" / "main.py"
    tree = ast.parse(main_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("tools")
        if isinstance(node, ast.Import):
            assert all(not alias.name.startswith("tools") for alias in node.names)


def test_http_tool_path_does_not_import_local_tools_package():
    import ast
    from pathlib import Path

    loop_path = Path(__file__).parent.parent / "src" / "runtime" / "agent_loop.py"
    tree = ast.parse(loop_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "tools.base"


def test_deepseek_tool_use_does_not_import_tools_package_for_schemas():
    import ast
    from pathlib import Path

    deepseek_path = Path(__file__).parent.parent / "src" / "llm" / "deepseek.py"
    tree = ast.parse(deepseek_path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("tools")
        if isinstance(node, ast.Import):
            assert all(not alias.name.startswith("tools") for alias in node.names)


def test_mcp_server_reuses_neutral_tool_schemas():
    import ast
    from pathlib import Path

    mcp_path = Path(__file__).parent.parent / "src" / "mcp_server" / "server.py"
    tree = ast.parse(mcp_path.read_text(encoding="utf-8"))

    imports_tool_schemas = False
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "tool_schemas":
            imports_tool_schemas = True
        if isinstance(node, ast.Assign):
            for target in node.targets:
                assert not (
                    isinstance(target, ast.Name) and target.id == "TOOL_SCHEMA_MAP"
                )

    assert imports_tool_schemas


def test_schedule_interview_schema_matches_tool_signature():
    from tool_schemas import TOOL_SCHEMA_MAP

    assert TOOL_SCHEMA_MAP["schedule_interview"] == {
        "candidate_id": "string",
        "time_slot": "string",
        "interview_type": "string",
    }
