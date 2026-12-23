"""Schema and curriculum for an empty copy of the local mathematics bank."""

SCHEMA = """
CREATE TABLE papers (
    id INTEGER PRIMARY KEY, year INTEGER NOT NULL, name TEXT NOT NULL,
    pdf_path TEXT NOT NULL UNIQUE, sha256 TEXT NOT NULL, UNIQUE(year,name)
);
CREATE TABLE questions (
    id INTEGER PRIMARY KEY, paper_id INTEGER NOT NULL REFERENCES papers(id),
    number INTEGER NOT NULL CHECK(number>0), kind TEXT NOT NULL,
    title TEXT NOT NULL, search_text TEXT NOT NULL,
    UNIQUE(paper_id,number)
);
CREATE TABLE question_images (
    question_id INTEGER PRIMARY KEY REFERENCES questions(id) ON DELETE CASCADE,
    png BLOB NOT NULL
);
CREATE TABLE source_regions (
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    part INTEGER NOT NULL, page INTEGER NOT NULL,
    x0 REAL NOT NULL, y0 REAL NOT NULL, x1 REAL NOT NULL, y1 REAL NOT NULL,
    PRIMARY KEY(question_id,part), CHECK(x0<x1 AND y0<y1)
);
CREATE TABLE chapters (
    id INTEGER PRIMARY KEY, volume TEXT NOT NULL, chapter_no INTEGER NOT NULL,
    title TEXT NOT NULL, UNIQUE(volume,chapter_no)
);
CREATE TABLE knowledge_points (
    id INTEGER PRIMARY KEY, chapter_id INTEGER NOT NULL REFERENCES chapters(id),
    name TEXT UNIQUE NOT NULL
);
CREATE TABLE question_knowledge (
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    knowledge_id INTEGER NOT NULL REFERENCES knowledge_points(id),
    is_primary INTEGER NOT NULL DEFAULT 0 CHECK(is_primary IN (0,1)),
    PRIMARY KEY(question_id, knowledge_id)
);
CREATE UNIQUE INDEX one_primary ON question_knowledge(question_id) WHERE is_primary=1;
CREATE INDEX by_knowledge ON question_knowledge(knowledge_id,question_id);
CREATE VIEW 题目知识点 AS
 SELECT q.id 题目ID, p.year 年份,p.name 卷别,q.number 题号,q.kind 题型,q.title 题意,
        k.name 知识点, r.is_primary 是否主考点, c.volume 册次,c.chapter_no 章号,c.title 章节,
        p.pdf_path 试卷路径
 FROM questions q JOIN papers p ON p.id=q.paper_id
 JOIN question_knowledge r ON q.id=r.question_id
 JOIN knowledge_points k ON k.id=r.knowledge_id JOIN chapters c ON c.id=k.chapter_id;
CREATE VIEW 知识点统计 AS SELECT 册次,章号,章节,知识点, count(*) 题数, sum(是否主考点) 主考题数
 FROM 题目知识点 GROUP BY 册次,章号,章节,知识点;
CREATE VIEW 题目索引 AS SELECT 题目ID,年份,卷别,题号,题型,题意,
 max(CASE WHEN 是否主考点=1 THEN 知识点 END) 主考点,
 group_concat(知识点,'、') 全部知识点,试卷路径 FROM 题目知识点 GROUP BY 题目ID;
"""

CURRICULUM = [
    (
        "必修第一册",
        1,
        "集合与常用逻辑用语",
        "交集 并集 补集 集合的包含关系 集合的表示 集合元素计数 充分条件与必要条件 全称量词与存在量词 命题的否定",
    ),
    ("必修第一册", 2, "一元二次函数、方程和不等式", "一元二次不等式 不等式的性质"),
    (
        "必修第一册",
        3,
        "函数的概念与性质",
        "函数值 分段函数 函数单调性 函数奇偶性 函数最值 函数图象 函数对称性 复合函数 抽象函数 二次函数",
    ),
    (
        "必修第一册",
        4,
        "指数函数与对数函数",
        "指数运算 对数运算 指数函数 对数函数 函数零点 函数模型",
    ),
    (
        "必修第一册",
        5,
        "三角函数",
        "特殊角三角函数值 同角三角函数关系 诱导公式 两角和与差公式 二倍角公式 三角恒等变换 三角函数图象 三角函数周期 三角函数单调性 三角函数最值 图象平移 正切函数",
    ),
    (
        "必修第二册",
        6,
        "平面向量及其应用",
        "向量线性运算 平面向量基本定理 向量坐标运算 向量数量积 向量垂直 向量夹角 向量的模 向量投影 正弦定理 余弦定理 三角形面积 三角形内角关系",
    ),
    ("必修第二册", 7, "复数", "复数的概念 复数相等 复数四则运算 共轭复数 复数的模"),
    (
        "必修第二册",
        8,
        "立体几何初步",
        "空间几何体 几何体表面积 几何体体积 空间直线位置关系 线面平行 线面垂直 面面垂直 球与多面体",
    ),
    ("必修第二册", 9, "统计", "平均数 中位数 方差与标准差 极差 频率分布直方图 百分位数"),
    ("必修第二册", 10, "概率", "古典概型 频率估计概率 样本空间 事件的独立性"),
    (
        "选择性必修第一册",
        1,
        "空间向量与立体几何",
        "空间向量法 异面直线所成角 线面角 二面角 空间距离",
    ),
    (
        "选择性必修第一册",
        2,
        "直线和圆的方程",
        "直线方程 直线斜率 两直线的夹角 点到直线的距离 两点间距离 圆的方程 直线与圆的位置关系 圆的切线 弦长 圆与圆的位置关系",
    ),
    (
        "选择性必修第一册",
        3,
        "圆锥曲线的方程",
        "椭圆标准方程 椭圆的几何性质 双曲线标准方程 双曲线的几何性质 双曲线渐近线 抛物线定义 抛物线标准方程 离心率 直线与圆锥曲线 轨迹方程 解析几何最值",
    ),
    (
        "选择性必修第二册",
        4,
        "数列",
        "数列通项 前n项和 递推数列 等差数列 等比数列 数列求和 数列不等式 数列分组",
    ),
    (
        "选择性必修第二册",
        5,
        "一元函数的导数及其应用",
        "导数运算 切线方程 导数与单调性 导数与极值 导数与最值 导数证明不等式",
    ),
    (
        "选择性必修第三册",
        6,
        "计数原理",
        "分类加法计数原理 分步乘法计数原理 排列 组合 二项式定理 二项展开式系数",
    ),
    (
        "选择性必修第三册",
        7,
        "随机变量及其分布",
        "条件概率 全概率公式 离散型随机变量分布列 数学期望 正态分布 二项分布",
    ),
    ("选择性必修第三册", 8, "成对数据的统计分析", "列联表 独立性检验"),
    (
        "拓展与旧教材",
        0,
        "补充知识",
        "三视图 二元一次不等式组 线性规划 绝对值不等式 不等式恒成立 不等式证明 函数周期性 平面几何 勾股定理 多项式系数 赋值法 构造与证明 整除性",
    ),
]
