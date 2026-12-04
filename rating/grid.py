"""域×自治度网格：12 能力域 × 5 档，逐格评定。
聚合口径（内部定版）：整系统等级取各域最低档（木桶口径）；
弱域如实填报，不以加权抬高整体等级。"""
import json
import os

DEFAULT_MANIFEST = os.path.join(os.path.dirname(__file__), "..", "domains", "manifest.json")


def load_manifest(path: str = None) -> dict:
    path = path or DEFAULT_MANIFEST
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def overall_level(manifest: dict) -> int:
    """木桶口径：各域最低档。"""
    return min(d["level"] for d in manifest["domains"])


def weakest_domains(manifest: dict) -> list:
    floor = overall_level(manifest)
    return [d["id"] for d in manifest["domains"] if d["level"] == floor]


def render_grid(manifest: dict) -> str:
    lines = []
    for d in manifest["domains"]:
        lv = d["level"]
        info = LEVEL_INFO(lv)
        lines.append(f"{d['zh']:<6} {info['code']} {info['name']}  |  {d['evidence']}")
    return "\n".join(lines)


def LEVEL_INFO(level: int) -> dict:
    from rating.levels import level_info
    return level_info(level)
