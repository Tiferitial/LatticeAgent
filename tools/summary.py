import sqlite3
from langchain_core.tools import tool
from core.database import DB_PATH


def _get_next_version(design_name: str) -> int:
    """查询同名设计的最大版本号，返回版本号+1"""
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT MAX(version) FROM design_history WHERE design_name = ?",
            (design_name,)
        ).fetchone()
        return (row[0] or 0) + 1


@tool
def design_summary(
    design_name: str,
    material: str,
    lattice_type: str,
    relative_density: float,
    load_type: str = None,
    load_magnitude: float = None,
    load_unit: str = None,
    load_direction: str = None,
    constraint_type: str = None,
    calculate_result: str = None,
    cell_size: float = None,
    n_cells: str = None,
    thickness_param: float = None,
    session_id: str = None,
    ai_filled_fields: str = None,
) -> str:
    """设计完成后记录摘要到数据库，维护版本信息。
    当一次设计计算完成并生成STL后，必须调用此工具记录设计摘要。
    参数：
    :param design_name: Agent根据对话总结的设计名称
    :param material: 材料名称，如 Ti6Al4V
    :param lattice_type: 点阵类型，如 Gyroid/BCC/Diamond
    :param relative_density: 相对密度(0.05~0.6)
    :param load_type: 载荷类型，如 压缩/拉伸/剪切
    :param load_magnitude: 载荷大小
    :param load_unit: 载荷单位，如 MPa/N
    :param load_direction: 载荷方向，如 轴向/径向
    :param constraint_type: 边界约束，如 两端固定/悬臂
    :param calculate_result: 计算结果JSON字符串，如 '{"E_1": 5025.65, "Y_1": 30.77}'
    :param cell_size: 胞元尺寸(mm)
    :param n_cells: 胞元数量JSON字符串，如 '[3,3,3]'
    :param thickness_param: 壁厚参数
    :param session_id: 当前会话ID，用于跨对话续接
    :param ai_filled_fields: AI补填字段JSON字符串，如 '["load_magnitude","constraint"]'
    :return: 包含名称和版本号的字符串
    """
    version = _get_next_version(design_name)
    stl_path = f"./output/{design_name}_v{version}.stl"

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO design_history (
                design_name, version, material, lattice_type, relative_density,
                load_type, load_magnitude, load_unit, load_direction, constraint_type,
                calculate_result, stl_path, cell_size, n_cells, thickness_param,
                session_id, ai_filled_fields
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            design_name, version, material, lattice_type, relative_density,
            load_type, load_magnitude, load_unit, load_direction, constraint_type,
            calculate_result, stl_path, cell_size, n_cells, thickness_param,
            session_id, ai_filled_fields
        ))
        conn.commit()

    return f"设计摘要已记录：{design_name} v{version}"


def get_design_summary(max_lines: int = 5, level: str = "L1") -> str:
    """查询最近的设计记录，按级别返回，用于注入prompt。
    L1: 摘要行（轻量注入，design意图）
    L2: 参数概要+计算结果（参考历史时注入，design+history意图）
    L3 不注入prompt，用 search_design_history 工具按需查询
    """
    with sqlite3.connect(DB_PATH) as conn:
        if level == "L1":
            rows = conn.execute(
                "SELECT material, lattice_type, relative_density, version, timestamp "
                "FROM design_history ORDER BY timestamp DESC LIMIT ?",
                (max_lines,)
            ).fetchall()

            if not rows:
                return ""

            lines = ["历史设计记录："]
            for i, row in enumerate(rows, 1):
                material, lattice_type, rd, version, ts = row
                date = ts[:5] if ts else ""
                lines.append(f"  {i}. {material}-{lattice_type}-rd{rd} v{version} ({date})")
            return "\n".join(lines)

        else:  # L2
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM design_history ORDER BY timestamp DESC LIMIT ?",
                (max_lines,)
            ).fetchall()

            if not rows:
                return ""

            lines = ["历史设计记录（含结果）："]
            for i, row in enumerate(rows, 1):
                calc = row['calculate_result'] or ''
                ai_filled = row['ai_filled_fields'] or ''
                lines.append(
                    f"  {i}. {row['material']}-{row['lattice_type']}-rd{row['relative_density']} v{row['version']}\n"
                    f"     载荷: {row['load_type'] or ''} {row['load_magnitude'] or ''}{row['load_unit'] or ''} "
                    f"{row['load_direction'] or ''} {row['constraint_type'] or ''}\n"
                    f"     结果: {calc}\n"
                    f"     AI补填: {ai_filled}"
                )
            return "\n".join(lines)