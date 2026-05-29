"""
tools/stl_generator.py - TPMS点阵结构STL生成工具

基于TPMS隐式方程 + Marching Cubes算法
生成参数化点阵结构的STL文件
支持 Gyroid / Diamond / Primitive / IWP 四种曲面
"""

import numpy as np
from skimage.measure import marching_cubes
from stl import mesh as stl_mesh
import os
from langchain_core.tools import tool


# ============ TPMS隐式方程 ============

def _gyroid(x, y, z):
    """Gyroid: 拉伸主导，各向同性，高疲劳寿命，最常用"""
    return np.sin(x) * np.cos(y) + np.sin(y) * np.cos(z) + np.sin(z) * np.cos(x)


def _diamond(x, y, z):
    """Diamond: 拉伸主导，高连通性，适合流体渗透"""
    return (np.sin(x) * np.sin(y) * np.sin(z)
            + np.sin(x) * np.cos(y) * np.cos(z)
            + np.cos(x) * np.sin(y) * np.cos(z)
            + np.cos(x) * np.cos(y) * np.sin(z))


def _primitive(x, y, z):
    """Schwarz P: 弯曲主导，简单几何，适合隔振"""
    return np.cos(x) + np.cos(y) + np.cos(z)


def _iwp(x, y, z):
    """IWP: 拉伸主导，高刚度，适合梯度设计"""
    return (np.cos(x) * np.cos(y)
            + np.cos(y) * np.cos(z)
            + np.cos(z) * np.cos(x)
            - 0.5 * (np.cos(2 * x) + np.cos(2 * y) + np.cos(2 * z)))


TPMS_FUNCTIONS = {
    "gyroid": _gyroid,
    "diamond": _diamond,
    "primitive": _primitive,
    "iwp": _iwp,
}

TPMS_CHARACTERISTICS = {
    "gyroid": "拉伸主导，各向同性，高疲劳寿命，适合承重和骨植入",
    "diamond": "拉伸主导，高连通性，适合流体渗透和散热",
    "primitive": "弯曲主导，简单几何，适合轻承载隔振",
    "iwp": "拉伸主导，高刚度，适合梯度密度设计",
}


import datetime




# ============ LangChain Tool ============

@tool
def generate_lattice_stl(
    lattice_type: str,
    cell_size: float = 5.0,
    n_cells_x: int = 3,
    n_cells_y: int = 3,
    n_cells_z: int = 3,
    thickness_param: float = 0.3,
    resolution: int = 30,
    output_path: str = "./output",
) -> str:
    """
    根据TPMS类型和参数生成点阵结构STL文件。
    当用户需要生成3D点阵模型、导出STL文件时使用此工具。

    参数:
    - lattice_type: 点阵类型 "gyroid"/"diamond"/"primitive"/"iwp"
    - cell_size: 胞元尺寸(mm)，常见1-10
    - n_cells_x/y/z: 各方向胞元数量
    - thickness_param: 壁厚参数(0.1-0.8)，越大壁越厚密度越高
    - resolution: 网格精度(20-50)，越高越精细
    - output_path: STL保存路径
    """
    if lattice_type not in TPMS_FUNCTIONS:
        available = ", ".join(TPMS_FUNCTIONS.keys())
        return f"错误：不支持的类型 '{lattice_type}'，可选：{available}"

    # # 自动生成不重复的文件名
    # if not output_path:
    #     timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    #     output_path = f"./output/{lattice_type}_{n_cells_x}x{n_cells_y}x{n_cells_z}_c{cell_size}mm_t{thickness_param}_{timestamp}.stl"

    try:
        tpms_func = TPMS_FUNCTIONS[lattice_type]
        nx, ny, nz = n_cells_x, n_cells_y, n_cells_z

        # 1. 采样网格（每个胞元 = 2π周期）
        total_x = nx * 2 * np.pi
        total_y = ny * 2 * np.pi
        total_z = nz * 2 * np.pi

        n_pts_x = nx * resolution + 1
        n_pts_y = ny * resolution + 1
        n_pts_z = nz * resolution + 1

        x = np.linspace(0, total_x, n_pts_x)
        y = np.linspace(0, total_y, n_pts_y)
        z = np.linspace(0, total_z, n_pts_z)

        X, Y, Z = np.meshgrid(x, y, z, indexing='ij')

        # 2. 计算TPMS隐式场
        field = tpms_func(X, Y, Z)

        # 3. 壁厚场：|f| < thickness_param 为实体
        #    对 |field| - thickness_param 取等值面 level=0
        thickness_field = np.abs(field) - thickness_param

        # 4. 物理坐标间距(mm)
        dx = (cell_size * nx) / (n_pts_x - 1)
        dy = (cell_size * ny) / (n_pts_y - 1)
        dz = (cell_size * nz) / (n_pts_z - 1)

        # 5. Marching Cubes
        verts, faces, normals, _ = marching_cubes(
            thickness_field, level=0, spacing=(dx, dy, dz)
        )

        if len(verts) == 0:
            return f"错误：thickness_param={thickness_param} 无法生成有效网格，建议0.1-0.8"

        # 6. 构建STL mesh
        lattice_mesh = stl_mesh.Mesh(np.zeros(faces.shape[0], dtype=stl_mesh.Mesh.dtype))
        for i, f in enumerate(faces):
            for j in range(3):
                lattice_mesh.vectors[i][j] = verts[f[j]]

        # 7. 保存
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        lattice_mesh.save(output_path)




        # 8. 返回信息
        model_size = (cell_size * nx, cell_size * ny, cell_size * nz)
        n_faces = len(faces)
        n_vertices = len(verts)
        est_density = min(thickness_param * 2, 1.0)

        return (
            f"STL生成成功！\n"
            f"路径: {output_path}\n"
            f"类型: {lattice_type} ({TPMS_CHARACTERISTICS[lattice_type]})\n"
            f"尺寸: 胞元{cell_size}mm × {nx}×{ny}×{nz} = "
            f"整体{model_size[0]:.1f}×{model_size[1]:.1f}×{model_size[2]:.1f}mm\n"
            f"壁厚参数: {thickness_param} (估算相对密度≈{est_density:.0%})\n"
            f"网格: {n_vertices}顶点, {n_faces}面片"
        )

    except Exception as e:
        return f"STL生成失败: {str(e)}"