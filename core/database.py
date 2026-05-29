import sqlite3
import os
from dataclasses import field
from typing import Dict, List,Optional

from sympy.strategies.branch import condition

#路径设置
OUTPUT_PATH = os.path.join(os.path.dirname(__file__),"..","output")
os.makedirs(OUTPUT_PATH, exist_ok=True)
DB_PATH = os.path.join(OUTPUT_PATH,"lattice_materials.db")

class MaterialDatabase:
    def __init__(self,db_path:str = DB_PATH):
        self.db_path = db_path
        self._init_database()

    def _init_database(self):
        """创建所有表"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            conn.execute("PRAGMA foreign_keys = ON")

            #材料表
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS `materials` (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            category TEXT,
            density REAL,
            elastic_modulus REAL,
            yield_strength REAL,
            thermal_conductivity REAL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """)

            #点阵表
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS `lattice_types` (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            equation TEXT,
            mechanical_characteristics TEXT,
            notes TEXT)
            """)

            #工艺参数
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS `process_params` (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            material_id INTEGER,
            process_type TEXT NOT NULL,
            layer_thickness REAL,
            laser_power REAL,
            scan_speed REAL,
            hatch_spacing REAL,
            notes TEXT,
            FOREIGN KEY (material_id) REFERENCES materials(id)
            )
            """)

            # 设计历史表
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS `design_history` (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                design_name TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                material TEXT NOT NULL,
                lattice_type TEXT NOT NULL,
                relative_density REAL NOT NULL,
                load_type TEXT,
                load_magnitude REAL,
                load_unit TEXT,
                load_direction TEXT,
                constraint_type TEXT,
                calculate_result TEXT,
                stl_path TEXT,
                cell_size REAL,
                n_cells TEXT,
                thickness_param REAL,
                session_id TEXT,
                ai_filled_fields TEXT,
                design_status TEXT DEFAULT 'completed'
            )
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dh_material ON design_history(material)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dh_lattice ON design_history(lattice_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dh_timestamp ON design_history(timestamp DESC)")
            conn.commit()

    def get_material (self,material_id:int) -> Optional[Dict]:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row  # 让结果可以按列名访问
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT * FROM materials WHERE id = ?",
                    (material_id,)
                )
                row = cursor.fetchone()

                if row:
                    return dict(row)
                return None

    def add_material(self,name:str,**kwargs):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            #接受参数
            field = ['name']
            zhanwei = ['?']
            value = [name]
            allowed_field = [
                'category', 'density', 'elastic_modulus',
                'yield_strength', 'thermal_conductivity', 'notes'
            ]

            for k,v in kwargs.items():
                if k in allowed_field:
                    field.append(k)
                    zhanwei.append('?')
                    value.append(v)

            sql = f"INSERT INTO materials({', '.join(field)}) VALUES({', '.join(zhanwei)})"
            cursor.execute(sql, value)
            conn.commit()
            return cursor.lastrowid

    def list_materials(self)->List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM materials"
            )
            rows = cursor.fetchall()
            return [dict(row)for row in rows]

    def search_materials(self,name_keyword:str = None,category:str = None)->List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            conditions = []
            values = []

            if category:
                conditions.append("category = ?")
                values.append(category)

            if name_keyword:
                conditions.append("name LIKE ?")
                values.append(f"%{name_keyword}%")

            if conditions:
                SQL = f"SELECT * FROM materials WHERE {' AND '.join(conditions)}"
            else:
                SQL = f"SELECT * FROM materials"

            cursor.execute(SQL, values)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def update_materials(self,material_id:int,**kwargs):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            fields = []
            values = []

            allowed_field = [
                'category', 'density', 'elastic_modulus',
                'yield_strength', 'thermal_conductivity', 'notes'
            ]
            for k,v in kwargs.items():
                if k in allowed_field:
                    fields.append(f"{k} = ?")
                    values.append(v)

            if not fields :
                return False

            values.append(material_id)  # WHERE id = ? 的参数放最后
            SQL = f"UPDATE materials SET {', '.join(fields)} WHERE id = ?"
            cursor.execute(SQL, values)
            conn.commit()

            return cursor.rowcount > 0

    def delete_material(self, material_id: int) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM materials WHERE id = ?", (material_id,))
            conn.commit()
            return cursor.rowcount > 0

db = MaterialDatabase()
print(db.search_materials("Ti6Al4V"))