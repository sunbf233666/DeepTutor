"""Intermediate quantities for original transfer problems, keyed like their repairs.

The label applies to each variant in its repair. Keep the numeric keys private and
in exactly the order of tutor_repairs_reviewed.py and tutor_repairs_focus.py.
"""

WORKINGS: dict[int | str, tuple[str, tuple[str, ...]]] = {
    # Reviewed papers use the stable image identifier, never a local row number.
    "22b5dcb1e1410668750039356bc3ee9eed30e846bff50907121cbdc7cb85464e": (
        "从前到后的总变化量（后面的数减前面的数，保留正负号）",
        ("-12", "25"),
    ),
    "e2e2256a562cf640a34e1b4c53cd58e1e074175c593b36e8f47fcfcfeffe1eb1": (
        "把第一条求和条件按首项和公差 d 展开，左边合并后 d 的系数",
        ("5", "3"),
    ),
    "085db95206400de3fbebfb829927bffd08c501948c47e55ad1849276ff52a867": (
        "整组等差数的算术平均数",
        ("20", "32"),
    ),
    "0219c4f9e3a726ca8efcb65f66eaea82dac7238bb67d45fd626e0fda45c9087e": (
        "只对带系数的对数项求导，在指定点代入后的值（保留正负号）",
        ("-5", "6"),
    ),
    "f89b039e13c5f3bef54cecb3d561e2102b6fa47c3b0ddbd74bc5eb76f78e86d7": (
        "把抛物线写成 x²＝ky 或 y²＝kx，求右侧的系数 k",
        ("-6", "18"),
    ),
    "07fbc6de828c91cc72623a498c0609b3e732f17d6cc1c8f32d715ceb98ddf267": (
        "在取得最大值的那一点，分母对自变量的导数值是多少",
        ("1", "3"),
    ),
    "5f901e22e31379e6ab18728f53a25018fdb9b50bd9855f97313191c765998dca": (
        "移除前，被删去的那一对坐标本身的得分",
        ("-5", "9"),
    ),
    "048a0cfcd4d56501e03535a072a98750a7173100570f9415d89d00074340c8aa": (
        "由顶点坐标确定的实半轴长的平方 a²",
        ("4", "9"),
    ),
    "2562c75ad7624759c75f327d00b5f2c74853b77d083b94545a32a805139139bb": (
        "原方程中 y² 所在分式的分母开正平方根后是多少",
        ("14", "8"),
    ),
    "dece3dad89e4b527d6e2fa49c726a78ce4fdab60521bbea6afcff92756fa4e11": (
        "要得到指定幂次，从各括号中一共选几次根式项",
        ("6", "3"),
    ),
    "70e9fdd070f85a70d6acb3403310547e13aae81d1984d2dd62fa2f4566a585f1": (
        "保持原直线方程的符号，代入圆心后分子绝对值内的常数项",
        ("-3", "7"),
    ),
    "dffba592525c396bc1b5af325f151874ba11ea0d73347bd8446a1df37639f6d3": (
        "除去已固定的两个和必须分开的那一对，还剩多少个普通候选对象",
        ("6", "8"),
    ),
    "411839bb00f50df8eb3fcea94be651349a12ea6cb17467f740905f2a38b0c937": (
        "虚轴长除以实轴长，再把这个比值平方",
        ("11", "16/9"),
    ),
    "4da593515994ee57f772ae40ef54b4daef56546d90436380d9950c776e376caa": (
        "弦的一个端点到这条弦所经过的焦点的距离",
        ("8", "7"),
    ),
    # The other focus problems already have workings alongside their repairs.
    -2: ("从前一个时刻或排号到后一个，共跨过几个单位间隔", ("6", "7")),
    -4: ("从题中给出的起点先连续变化两次，所得量是起始量的几倍", ("9", "4")),
    -6: ("用已知的较后项除以已知的较前项，所得的比值", ("-64", "1/27")),
    -7: ("由两分母求得的半焦距的平方 c²", ("144", "225")),
    -8: ("两焦点间距离的一半，也就是半焦距 c", ("8", "7")),
    -9: ("求纵坐标时填两端点纵坐标之和，求横坐标时填两端点横坐标之和", ("0", "0")),
    -12: ("两段距离之和（只给比例时，直接把题中比的两个数相加）", ("22", "10")),
    -503: ("把原式与倒序式上下对齐后，共有多少列", ("7", "12")),
    -504: ("首项有理化后，减号后面那个根式的数值", ("2", "3")),
    -506: (
        "设半长轴为 a，两焦半径为 u、v。张角取题给下限时，把焦距平方写成 4a²−k·uv，求 k",
        ("2", "3"),
    ),
}
