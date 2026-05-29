from core.database import MaterialDatabase
import sqlite3

db = MaterialDatabase()
SQL = """
DELETE FROM materials;
DELETE FROM sqlite_sequence WHERE name='materials';
INSERT INTO materials (name, category, density, elastic_modulus, yield_strength, thermal_conductivity, notes) VALUES
('AlSi10Mg', '金属', 2.67, 70000, 250, 150, '常用铝合金 SLM 打印'),
('Ti6Al4V', '金属', 4.43, 110000, 860, 6.7, '钛合金，医用植入常用'),
('316L', '金属', 7.99, 193000, 290, 16, '奥氏体不锈钢 SLM 常用，耐腐蚀'),
('IN718', '金属', 8.19, 200000, 1035, 11.4, '镍基高温合金，航空航天'),
('CoCrMo', '金属', 8.30, 210000, 900, 13, '钴铬钼合金，医用植入'),
('17-4PH', '金属', 7.78, 197000, 1170, 18, '沉淀硬化不锈钢，高强耐蚀'),
('PA12', '聚合物', 1.01, 1700, 48, 0.23, '尼龙12 SLS 常用'),
('PEEK', '聚合物', 1.30, 3600, 91, 0.25, '高性能工程塑料，耐高温'),
('Al2O3', '陶瓷', 3.95, 370000, NULL, 30, '氧化铝陶瓷增材'),
('ZrO2', '陶瓷', 6.05, 200000, NULL, 2, '氧化锆陶瓷增材');
"""
with sqlite3.connect(db.db_path) as conn:
    conn.executescript(SQL)
print(db.list_materials())