# SPDX-License-Identifier: AGPL-3.0-only
"""Đáp án cho các hàm hay dùng trong văn phòng, kế toán, cửa hàng. Giá trị đúng được tính riêng bằng Python, không lấy từ chương trình bảng tính nào.

Mọi giá trị ghi sẵn trong tệp đều cố ý sai: chương trình nào không tự tính lại thì lộ ra ngay.
"""
import datetime
import math
import statistics as st

from papers.sheets import DAY, WHOLE, Book, E, F, at, col, serial

D = datetime.date
N, DIV, VALUE, NUM, REF, NAME, NULL = (E(x) for x in ("#N/A", "#DIV/0!", "#VALUE!", "#NUM!", "#REF!", "#NAME?", "#NULL!"))
TOP = dict(b=1, fill="0B5A4C", color="FFFFFF")

ROWS = [("0012", "Cà phê sữa", 12, 35000, D(2026, 1, 5), "Đồ uống", "bán chạy"), ("0013", "Trà đào", 8, 42000, D(2026, 1, 20), "Đồ uống", None),
        ("0107", "Bánh mì", 25, 20000, D(2026, 2, 11), "Đồ ăn", "sáng"), ("0108", "Phở bò", 14, 65000, D(2026, 2, 28), "Đồ ăn", None), ("0201", "Khăn giấy", 3, 15000, D(2026, 3, 31), "Khác", None),
        ("0202", "Nước suối", 40, 10000, D(2026, 4, 1), "Đồ uống", "chai"), ("0109", "Bún chả", 17, 60000, D(2026, 4, 15), "Đồ ăn", None), ("0014", "Sinh tố bơ", 9, 55000, D(2026, 12, 31), "Đồ uống", "theo mùa"),
        ("0015", "Trả hàng", -2, 35000, D(2024, 2, 29), "Đồ uống", None)]
CODE, GOODS, Q, P, DAYS, GROUP, NOTE = (list(c) for c in zip(*ROWS))
MARKS = [(0, "D"), (50, "C"), (65, "B"), (80, "A")]
CASH = [(-10000, D(2008, 1, 1)), (2750, D(2008, 3, 1)), (4250, D(2008, 10, 30)), (3250, D(2009, 2, 15)), (2750, D(2009, 4, 1))]


def day(y, m, d):
    return int(serial(D(y, m, d)))


def away(x, digits=0):
    """Làm tròn nửa ra xa số không, trên chữ số thập phân của chính số đó như người tính tay."""
    from decimal import ROUND_HALF_UP, Decimal
    v = Decimal(repr(x)).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    return int(v) if digits <= 0 else float(v)


def root(f, low, high):
    """Nghiệm của f trong khoảng [low, high] bằng chia đôi."""
    a = f(low)
    for _ in range(200):
        mid = (low + high) / 2
        if (f(mid) > 0) == (a > 0):
            low = mid
        else:
            high = mid
    return (low + high) / 2


def quantile(values, k, exclusive=False):
    v = sorted(values)
    at_ = k * (len(v) + 1) - 1 if exclusive else k * (len(v) - 1)
    i = int(at_)
    return v[i] if i + 1 >= len(v) else v[i] + (at_ - i) * (v[i + 1] - v[i])


def pick(test, values=Q):
    return [v for v, *r in zip(values, *(CODE, GOODS, Q, P, DAYS, GROUP)) if test(*r)]


def counting():
    n, mq, mp = len(Q), st.mean(Q), st.mean(P)
    sxy, sxx = sum((x - mp) * (y - mq) for x, y in zip(P, Q)), sum((x - mp) ** 2 for x in P)
    syy, slope = sum((y - mq) ** 2 for y in Q), sxy / sxx
    drink, food = [q for q, g in zip(Q, GROUP) if g == "Đồ uống"], [(q, p) for q, p, g in zip(Q, P, GROUP) if g == "Đồ ăn"]
    m = lambda k: sum((x - mq) ** k for x in Q)  # noqa: E731
    s = st.stdev(Q)
    trimmed = sorted(Q)[1:-1]
    cdf = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))  # noqa: E731
    return [
        ("SUM(C2:C10)", sum(Q)), ('SUMIF(F2:F10,"Đồ uống",C2:C10)', sum(drink)), ('SUMIF(C2:C10,">10")', sum(q for q in Q if q > 10)), ('SUMIF(B2:B10,"*TRÀ*",C2:C10)', 8), ('SUMIF(B2:B10,"?ún*",C2:C10)', 17),
        ('SUMIFS(C2:C10,F2:F10,"Đồ ăn",D2:D10,">=60000")', 31), ('SUMIFS(D2:D10,E2:E10,">="&DATE(2026,2,1),E2:E10,"<"&DATE(2026,4,1))', 100000), ("COUNT(A2:G10)", 27), ("COUNTA(G2:G10)", 4), ("COUNTBLANK(G2:G10)", 5),
        ('COUNTIF(A2:A10,"0012")', 1), ('COUNTIF(F2:F10,"<>Đồ uống")', 4), ('COUNTIFS(F2:F10,"Đồ uống",C2:C10,">8")', 3), ("AVERAGE(C2:C10)", mq), ('AVERAGEIF(F2:F10,"Đồ ăn",D2:D10)', st.mean(p for _, p in food)),
        ('AVERAGEIFS(C2:C10,F2:F10,"Đồ uống",C2:C10,">0")', st.mean(q for q in drink if q > 0)), ('AVERAGEIF(F2:F10,"không có",D2:D10)', DIV), ("MAX(C2:C10)", 40), ("MIN(C2:C10)", -2), ("MAX(E2:E10)", day(2026, 12, 31)),
        ('_xlfn.MAXIFS(D2:D10,F2:F10,"Đồ uống")', 55000), ('_xlfn.MINIFS(D2:D10,F2:F10,"Đồ uống",C2:C10,">0")', 10000), ("SUMPRODUCT(C2:C10,D2:D10)", sum(a * b for a, b in zip(Q, P))),
        ('SUMPRODUCT((F2:F10="Đồ ăn")*C2:C10*D2:D10)', sum(a * b for a, b in food)), ("SUMPRODUCT(--(MONTH(E2:E10)=2),C2:C10)", 25 + 14 - 2), ("SUBTOTAL(9,C2:C10)", sum(Q)), ("SUBTOTAL(103,A2:A10)", 9), ("SUBTOTAL(1,D2:D10)", mp),
        ("AGGREGATE(9,6,H2:H10)", sum(2 * q for q in Q if q >= 0)), ("AGGREGATE(14,6,H2:H10,2)", 50), ('AGGREGATE(14,6,D2:D10/(F2:F10="Đồ ăn"),1)', 65000), ('AGGREGATE(15,6,D2:D10/(F2:F10="Đồ ăn"),1)', 20000), ("SUM(H2:H10)", N), ("LARGE(C2:C10,2)", 25), ("SMALL(C2:C10,3)", 8), ("LARGE(C2:C10,10)", NUM), ("RANK(C4,C2:C10)", 2),
        ("RANK(C4,C2:C10,1)", 8), ("_xlfn.RANK.AVG(D2,D2:D10)", 5.5), ("_xlfn.RANK.EQ(D2,D2:D10)", 5), ("MEDIAN(C2:C10)", 12), ("MODE(D2:D10)", 35000), ("_xlfn.MODE.SNGL(D2:D10)", 35000), ("MODE(C2:C10)", N),
        ("STDEV(C2:C10)", s), ("_xlfn.STDEV.S(C2:C10)", s), ("_xlfn.STDEV.P(C2:C10)", st.pstdev(Q)), ("VAR(C2:C10)", st.variance(Q)), ("_xlfn.VAR.P(C2:C10)", st.pvariance(Q)),
        ("PERCENTILE(C2:C10,0.9)", quantile(Q, 0.9)), ("_xlfn.PERCENTILE.EXC(C2:C10,0.9)", quantile(Q, 0.9, True)), ("QUARTILE(C2:C10,1)", quantile(Q, 0.25)), ("_xlfn.QUARTILE.EXC(C2:C10,3)", quantile(Q, 0.75, True)),
        ("PERCENTRANK(C2:C10,12)", 0.5), ("CORREL(C2:C10,D2:D10)", sxy / math.sqrt(sxx * syy)), ("PEARSON(C2:C10,D2:D10)", sxy / math.sqrt(sxx * syy)), ("COVAR(C2:C10,D2:D10)", sxy / n), ('DSUM(A1:G10,"Số lượng",F1:F2)', sum(drink)), ('DCOUNT(A1:G10,"Số lượng",F1:F2)', len(drink)), ('DGET(A1:G10,"Tên hàng",A1:A2)', "Cà phê sữa"), ("RSQ(C2:C10,D2:D10)", sxy ** 2 / sxx / syy), ("SLOPE(C2:C10,D2:D10)", slope), ("INTERCEPT(C2:C10,D2:D10)", mq - slope * mp),
        ("FORECAST(50000,C2:C10,D2:D10)", mq + slope * (50000 - mp)), ("STEYX(C2:C10,D2:D10)", math.sqrt((syy - sxy ** 2 / sxx) / (n - 2))), ("_xlfn.COVARIANCE.P(C2:C10,D2:D10)", sxy / n), ("_xlfn.COVARIANCE.S(C2:C10,D2:D10)", sxy / (n - 1)),
        ("GEOMEAN(D2:D10)", math.exp(st.mean(math.log(x) for x in P))), ("HARMEAN(D2:D10)", n / sum(1 / x for x in P)), ("AVEDEV(C2:C10)", st.mean(abs(x - mq) for x in Q)), ("DEVSQ(C2:C10)", syy), ("SUMSQ(C2:C10)", sum(x * x for x in Q)),
        ("TRIMMEAN(C2:C10,0.3)", st.mean(trimmed)), ("PRODUCT(C2:C4)", 2400), ("SUMX2MY2(C2:C4,C5:C7)", 144 + 64 + 625 - 196 - 9 - 1600), ("SUMX2PY2(C2:C4,C5:C7)", 144 + 64 + 625 + 196 + 9 + 1600), ("SUMXMY2(C2:C4,C5:C7)", 4 + 25 + 225),
        ("SKEW(C2:C10)", n / (n - 1) / (n - 2) * m(3) / s ** 3), ("KURT(C2:C10)", n * (n + 1) / (n - 1) / (n - 2) / (n - 3) * m(4) / s ** 4 - 3 * (n - 1) ** 2 / (n - 2) / (n - 3)), ("STANDARDIZE(12,10,4)", 0.5),
        ("ROUND(_xlfn.NORM.DIST(12,10,3,TRUE),9)", round(cdf(2 / 3), 9)), ("ROUND(_xlfn.NORM.S.DIST(1,TRUE),9)", round(cdf(1), 9)), ("ROUND(_xlfn.NORM.INV(0.9,10,3),6)", round(root(lambda x: cdf((x - 10) / 3) - 0.9, 0, 30), 6)),
        ("_xlfn.BINOM.DIST(3,10,0.5,FALSE)", math.comb(10, 3) / 1024), ("_xlfn.POISSON.DIST(2,3,TRUE)", math.exp(-3) * (1 + 3 + 4.5)), ("ROUND(_xlfn.CONFIDENCE.NORM(0.05,3,50),7)", round(root(lambda x: cdf(x) - 0.975, 0, 5) * 3 / math.sqrt(50), 7)),
    ]


def numbers():
    return [
        ("ROUND(2.5,0)", 3), ("ROUND(-2.5,0)", -3), ("ROUND(1.005,2)", 1.01), ("ROUND(2.675,2)", 2.68), ("ROUND(1234567,-3)", 1235000), ("ROUND(35000*3*1.08,0)", 113400), ("ROUND(0.285*100,0)", 29), ("ROUND(1.15,1)", 1.2), ("ROUND(-1.15,1)", -1.2),
        ("ROUNDUP(1.21,1)", 1.3), ("ROUNDUP(-1.21,1)", -1.3), ("ROUNDUP(5,0)", 5), ("ROUNDUP(1234,-2)", 1300), ("ROUNDDOWN(1.29,1)", 1.2), ("ROUNDDOWN(-1.29,1)", -1.2), ("ROUNDDOWN(1299,-2)", 1200), ("MROUND(1234,500)", 1000), ("MROUND(1250,500)", 1500), ("MROUND(-7,5)", NUM), ("MROUND(3500000400,1000)", 3500000000), ("MROUND(3500000000.4,1)", 3500000000), ("MROUND(6.05,0.1)", 6.1),
        ("CEILING(1234,500)", 1500), ("CEILING(-2.5,-2)", -4), ("CEILING(-2.5,2)", -2), ("CEILING(-4,2)", -4), ("CEILING(1.1,0.1)", 1.1), ("CEILING(4.35,0.05)", 4.35), ("_xlfn.CEILING.MATH(-5.5,2)", -4), ("_xlfn.CEILING.MATH(-5.5,2,-1)", -6), ("FLOOR(1234,500)", 1000), ("FLOOR(-2.5,-2)", -2), ("FLOOR(-2.5,2)", -4), ("FLOOR(-4,2)", -4), ("FLOOR(0.3,0.1)", 0.3), ("_xlfn.FLOOR.MATH(0.3,0.1)", 0.3), ("_xlfn.FLOOR.MATH(-8.1,2)", -10), ("FLOOR(2.5,-2)", NUM),
        ("INT(-1.5)", -2), ("TRUNC(-1.5)", -1), ("TRUNC(8.987,2)", 8.98), ("EVEN(3)", 4), ("EVEN(-1)", -2), ("ODD(2)", 3), ("ODD(-2)", -3), ("MOD(-3,2)", 1), ("MOD(3,-2)", -1), ("MOD(10,3)", 1), ("MOD(5,0)", DIV), ("QUOTIENT(-10,3)", -3), ("ABS(-7.5)", 7.5), ("SIGN(-3)", -1),
        ("SQRT(2)", math.sqrt(2)), ("SQRT(-1)", NUM), ("POWER(5,2)", 25), ("2^10", 1024), ("2^0.5", math.sqrt(2)), ("-2^2", 4), ("0-2^2", -4), ("2^3^2", 64), ("EXP(1)", math.e), ("LN(10)", math.log(10)), ("LN(0)", NUM), ("LOG(8,2)", 3), ("LOG(100)", 2), ("LOG10(86)", math.log10(86)),
        ("FACT(5)", 120), ("FACTDOUBLE(7)", 105), ("COMBIN(8,2)", 28), ("_xlfn.COMBINA(4,3)", 20), ("PERMUT(100,3)", 970200), ("GCD(24,36)", 12), ("LCM(24,36)", 72), ("PI()", math.pi), ("SIN(PI()/6)", 0.5), ("COS(PI()/3)", 0.5), ("TAN(PI()/4)", 1), ("ASIN(1)", math.pi / 2), ("ACOS(0.5)", math.pi / 3),
        ("ATAN(1)", math.pi / 4), ("ATAN2(-1,-1)", -3 * math.pi / 4), ("SINH(1)", math.sinh(1)), ("COSH(1)", math.cosh(1)), ("TANH(1)", math.tanh(1)), ("DEGREES(PI())", 180), ("RADIANS(270)", 1.5 * math.pi), ("ROMAN(499)", "CDXCIX"), ('_xlfn.ARABIC("MCMXII")', 1912), ("_xlfn.BASE(100,16)", "64"),
        ("_xlfn.BASE(7,2,8)", "00000111"), ('_xlfn.DECIMAL("FF",16)', 255), ("BIN2DEC(1100100)", 100), ("DEC2BIN(9,4)", "1001"), ("DEC2HEX(100,4)", "0064"), ('HEX2DEC("A5")', 165), ("OCT2DEC(54)", 44), ("_xlfn.BITAND(13,25)", 9), ("_xlfn.BITOR(23,10)", 31), ("_xlfn.BITXOR(5,3)", 6), ("_xlfn.BITLSHIFT(4,2)", 16),
        ('CONVERT(1,"lbm","kg")', 0.45359237), ('CONVERT(68,"F","C")', 20), ('CONVERT(2.5,"ft","m")', 0.762), ('CONVERT(1,"ha","m2")', 10000), ('CONVERT(1,"kg","m")', N), ("SUMSQ(3,4)", 25), ("MULTINOMIAL(2,3,4)", 1260), ("DELTA(5,4)", 0), ("GESTEP(5,4)", 1), ("10%*200", 20), ("0.1+0.2=0.3", True), ("1.1*3=3.3", True),
        ("1E+3+1", 1001), ("9999999999*9999999999", 9999999999.0 ** 2), ("1/3*3", 1), ("SUM(1,TRUE,\"3\")", 5), ("SUM(0.1,0.2,-0.3)", 0), ("2>1", True), ("\"5\"*2", 10), ("TRUE+1", 2), ("-\"3\"", -3), ("5-3-1", 1), ("100/10/2", 5), ("50%", 0.5), ("0.1+0.2-0.3=0", True), ('IF(1.1-1-0.1=0,"khớp","lệch")', "khớp"), ("LEN(0.1+0.2)", 3), ("LEN(1.1*3)", 3),
    ]


def words():
    return [
        ('LEN("Cộng hòa")', 8), ('LEFT("Hà Nội",2)', "Hà"), ('RIGHT("Đà Nẵng",4)', "Nẵng"), ('MID("Thành phố Huế",7,3)', "phố"), ('LEFT("abc",10)', "abc"), ('MID("abc",5,2)', ""), ('LEFT("abc",-1)', VALUE), ('UPPER("đặng thị ửng")', "ĐẶNG THỊ ỬNG"), ('LOWER("ĐỖ ƯỚC")', "đỗ ước"),
        ('PROPER("nguyễn văn ánh")', "Nguyễn Văn Ánh"), ('PROPER("LÊ THỊ ĐÀO-mai")', "Lê Thị Đào-Mai"), ('PROPER("phòng 2b")', "Phòng 2B"), ('TRIM("  a   b  ")', "a b"), ('SUBSTITUTE("a-b-a","a","x",2)', "a-b-x"), ('SUBSTITUTE("aaa","a","b")', "bbb"), ('SUBSTITUTE("1.234.567",".","")', "1234567"),
        ('REPLACE("abcdef",3,2,"*")', "ab*ef"), ('FIND("M","Miriam McGovern",3)', 8), ('FIND("đ","Đường đi")', 7), ('SEARCH("đ","Đường đi")', 1), ('SEARCH("n?i","Hà Nội")', 4), ('SEARCH("~?","có ?")', 4), ('FIND("z","abc")', VALUE), ('CONCATENATE("a",1,TRUE)', "a1TRUE"), ("_xlfn.CONCAT(B2:B3)", "Cà phê sữaTrà đào"),
        ('_xlfn.TEXTJOIN(", ",TRUE,G2:G10)', ", ".join(x for x in NOTE if x)), ('_xlfn.TEXTJOIN("-",FALSE,G2:G4)', "bán chạy--sáng"), ('"Mã "&A2&"/"&2026', "Mã 0012/2026"), ('REPT("-",5)', "-----"), ('REPT("ab",0)', ""), ('VALUE("1200")', 1200), ('VALUE("12%")', 0.12), ('VALUE("abc")', VALUE), ("A2*1", 12), ("A2+0", 12),
        ('TEXT(12,"0000")', "0012"), ('TEXT(DATE(2026,1,5),"dd/mm/yyyy")', "05/01/2026"), ('TEXT(DATE(2026,1,5),"d/m/yy")', "5/1/26"), ('TEXT(DATE(2026,1,5),"yyyy-mm-dd")', "2026-01-05"), ('TEXT(0.75,"hh:mm")', "18:00"), ('TEXT(1.5,"[h]:mm")', "36:00"), ('TEXT(-5,"0;(0)")', "(5)"), ('TEXT(0.285,"0%")', "29%"),
        ('TEXT(5,"000-000")', "000-005"), ('TEXT(84901234567,"+00 000 000 000")', "+84 901 234 567"), ('TEXT("abc","0")', "abc"), ('TEXT(1234567,"0")&" đồng"', "1234567 đồng"), ('EXACT("Abc","abc")', False), ('"Abc"="abc"', True), ('"ĐỖ"="đỗ"', True), ("CHAR(65)", "A"), ('CODE("A")', 65), ("_xlfn.UNICHAR(272)", "Đ"), ('_xlfn.UNICODE("Đ")', 272),
        ('CLEAN("a"&CHAR(7)&"b")', "ab"), ('_xlfn.NUMBERVALUE("2.500,27",",",".")', 2500.27), ('_xlfn.NUMBERVALUE("9%")', 0.09), ("T(5)", ""), ('T("x")', "x"), ('_xlfn.TEXTBEFORE("hoten@mien.vn","@")', "hoten"), ('_xlfn.TEXTAFTER("a-b-c","-",2)', "c"), ('_xlfn.TEXTAFTER("abc","-")', N), ('LEN("")', 0), ('LEN(G3)', 0), ('""=G3', True), ("0=G3", True),
        ('"a"<"b"', True), ('5<"a"', True), ('"z"<TRUE', True), ('"é"="e"', False), ('SUBSTITUTE("Nguyễn","ễ","e")', "Nguyen"), ('RIGHT(B2,3)', "sữa"), ('LEFT(B2,FIND(" ",B2)-1)', "Cà"), ('TRIM(RIGHT(SUBSTITUTE("Nguyễn Văn An"," ",REPT(" ",50)),50))', "An"), ('LEN("a"&CHAR(10)&"b")', 3), ('_xlfn.TEXTBEFORE("Trần Thị Bình"," ",-1)', "Trần Thị"),
    ]


def work_days(a, b, off=(5, 6), holidays=()):
    return sum(1 for i in range((b - a).days + 1) if (a + datetime.timedelta(i)).weekday() not in off and a + datetime.timedelta(i) not in holidays)


def after_work_days(a, n, off=(5, 6)):
    while n:
        a += datetime.timedelta(1 if n > 0 else -1)
        if a.weekday() not in off:
            n += -1 if n > 0 else 1
    return a


def dates():
    new_year = D(2026, 1, 1)
    week = lambda d: ((d - D(d.year, 1, 1)).days + (D(d.year, 1, 1).weekday() + 1) % 7) // 7 + 1  # noqa: E731  tuần tính từ Chủ nhật
    s = lambda d: int(serial(d))  # noqa: E731
    return [
        ("DATE(2026,12,27)", day(2026, 12, 27)), ("DATE(2026,14,1)", day(2027, 2, 1)), ("DATE(2026,3,0)", day(2026, 2, 28)), ("DATE(2024,2,30)", day(2024, 3, 1)), ("DATE(108,1,2)", day(2008, 1, 2)), ("DATE(1900,1,1)", 1), ("DATE(1900,3,1)", 61), ("YEAR(E2)", 2026), ("MONTH(E4)", 2), ("DAY(E6)", 31),
        ("WEEKDAY(E2)", 2), ("WEEKDAY(E2,2)", 1), ("WEEKDAY(DATE(2026,12,27))", 1), ("WEEKDAY(DATE(2026,12,27),2)", 7), ("WEEKNUM(DATE(2026,12,27))", week(D(2026, 12, 27))), ("_xlfn.ISOWEEKNUM(DATE(2026,12,27))", D(2026, 12, 27).isocalendar()[1]), ("_xlfn.ISOWEEKNUM(DATE(2027,1,1))", 53),
        ("EDATE(DATE(2026,1,31),1)", day(2026, 2, 28)), ("EDATE(DATE(2024,2,29),12)", day(2025, 2, 28)), ("EDATE(DATE(2026,3,31),-1)", day(2026, 2, 28)), ("EOMONTH(E4,0)", day(2026, 2, 28)), ("EOMONTH(E10,0)", day(2024, 2, 29)), ("EOMONTH(E4,-2)", day(2025, 12, 31)),
        ('DATEDIF(DATE(2024,3,15),DATE(2026,12,27),"y")', 2), ('DATEDIF(DATE(2024,3,15),DATE(2026,12,27),"m")', 33), ('DATEDIF(DATE(2024,3,15),DATE(2026,12,27),"d")', (D(2026, 12, 27) - D(2024, 3, 15)).days), ('DATEDIF(DATE(2024,3,15),DATE(2026,12,27),"ym")', 9), ('DATEDIF(DATE(2024,3,15),DATE(2026,12,27),"md")', 12),
        ('DATEDIF(DATE(2026,12,27),DATE(2024,3,15),"d")', NUM), ("_xlfn.DAYS(DATE(2026,12,31),DATE(2026,1,1))", 364), ("DAYS360(DATE(2026,1,30),DATE(2026,3,31))", 60), ("DAYS360(DATE(2026,1,15),DATE(2026,3,31))", 76), ("DAYS360(DATE(2026,1,15),DATE(2026,3,31),TRUE)", 75), ("E3-E2", 15), ("E2+30", s(DAYS[0]) + 30),
        ("NETWORKDAYS(DATE(2026,12,1),DATE(2026,12,31))", work_days(D(2026, 12, 1), D(2026, 12, 31))), ("NETWORKDAYS(DATE(2026,1,1),DATE(2026,1,31),DATE(2026,1,1))", work_days(new_year, D(2026, 1, 31), holidays=(new_year,))), ("NETWORKDAYS.INTL(DATE(2026,12,1),DATE(2026,12,31),11)", work_days(D(2026, 12, 1), D(2026, 12, 31), (6,))),
        ('NETWORKDAYS.INTL(DATE(2026,12,1),DATE(2026,12,31),"0000001")', work_days(D(2026, 12, 1), D(2026, 12, 31), (6,))), ("WORKDAY(DATE(2026,12,24),5)", s(after_work_days(D(2026, 12, 24), 5))), ("WORKDAY(DATE(2026,12,28),-1)", day(2026, 12, 25)), ("WORKDAY.INTL(DATE(2026,12,25),2,11)", s(after_work_days(D(2026, 12, 25), 2, (6,)))),
        ("YEARFRAC(DATE(2026,1,1),DATE(2026,7,1))", 0.5), ("YEARFRAC(DATE(2026,1,1),DATE(2026,7,1),1)", 181 / 365), ("YEARFRAC(DATE(2026,1,1),DATE(2026,7,1),3)", 181 / 365), ("TIME(14,30,0)", 14.5 / 24), ("TIME(27,0,0)", 3 / 24), ("HOUR(0.75)", 18), ("MINUTE(TIME(14,35,20))", 35), ("SECOND(TIME(14,35,20))", 20),
        ('TIMEVALUE("14:30")', 14.5 / 24), ('DATEVALUE("2026-12-27")', day(2026, 12, 27)), ("TODAY()=INT(NOW())", True), ("TIME(17,30,0)-TIME(8,0,0)", 9.5 / 24), ("(TIME(6,0,0)+1-TIME(22,0,0))*24", 8), ("DATE(2026,12,27)>DATE(2026,12,26)", True), ("YEAR(0)", 1900), ('TEXT(60,"dd/mm/yyyy")', "29/02/1900"), ("YEAR(-1)", NUM),
        ('TEXT(E2,"mm")', "01"), ('"Tháng "&MONTH(E5)&"/"&YEAR(E5)', "Tháng 2/2026"), ("DATE(YEAR(E2),MONTH(E2)+1,1)-1", day(2026, 1, 31)), ("INT((DATE(2026,12,27)-DATE(1990,5,20))/365.25)", 36), ("SUM(E2-E2,1)", 1),
    ]


def finding():
    total = sum(Q)
    return [
        ('VLOOKUP("0108",A2:D10,4,FALSE)', 65000), ('VLOOKUP("zzz",A2:D10,4,FALSE)', N), ("VLOOKUP(72,K2:L5,2)", "B"), ("VLOOKUP(80,K2:L5,2,TRUE)", "A"), ("VLOOKUP(-1,K2:L5,2)", N), ('VLOOKUP("*đào",B2:D10,3,0)', 42000), ('VLOOKUP("Tr? đào",B2:D10,3,0)', 42000), ('VLOOKUP("bún*",B:D,3,0)', 60000), ('VLOOKUP("Trà~*",B2:D10,3,0)', N), ('HLOOKUP("*giá",A1:G10,3,FALSE)', 42000), ('VLOOKUP("0108",A2:D10,9,FALSE)', REF), ("VLOOKUP(12,A2:D10,2,FALSE)", N),
        ('HLOOKUP("Đơn giá",A1:G10,3,FALSE)', 42000), ("INDEX(A2:D10,3,2)", "Bánh mì"), ("SUM(INDEX(A2:D10,0,3))", total), ("INDEX(A2:D10,20,1)", REF), ('MATCH("Phở bò",B2:B10,0)', 4), ('MATCH("phở BÒ",B2:B10,0)', 4), ("MATCH(72,K2:K5,1)", 3), ("MATCH(72,K2:K5)", 3), ("MATCH(80,{100,80,50},-1)", 2), ('MATCH("x",B2:B10,0)', N),
        ('INDEX(B2:B10,MATCH(MAX(D2:D10),D2:D10,0))', "Phở bò"), ('_xlfn.XLOOKUP("0202",A2:A10,B2:B10)', "Nước suối"), ('_xlfn.XLOOKUP("x",A2:A10,B2:B10,"không có")', "không có"), ('_xlfn.XLOOKUP("x",A2:A10,B2:B10)', N), ("_xlfn.XLOOKUP(70,K2:K5,L2:L5,,-1)", "B"), ("_xlfn.XLOOKUP(70,K2:K5,L2:L5,,1)", "A"),
        ('_xlfn.XLOOKUP("Đồ uống",F2:F10,B2:B10,,0,-1)', "Trả hàng"), ('_xlfn.XLOOKUP("*giấy",B2:B10,C2:C10,,2)', 3), ('_xlfn.XMATCH("Khác",F2:F10)', 5), ("_xlfn.XMATCH(70,K2:K5,-1)", 3), ('CHOOSE(2,"a","b","c")', "b"), ('CHOOSE(5,"a","b")', VALUE), ("OFFSET(A1,3,1)", "Bánh mì"), ("SUM(OFFSET(C1,1,0,3,1))", 45), ("OFFSET(A1,-1,0)", REF),
        ("INDIRECT(\"'Số liệu'!C\"&4)", 25), ("SUM(INDIRECT(\"'Số liệu'!C2:C4\"))", 45), ("INDIRECT(\"'Số liệu'!R2C3\",FALSE)", 12), ('INDIRECT("không")', REF), ("ROW(C5)", 5), ("COLUMN(C5)", 3), ("ROWS(A2:D10)", 9), ("COLUMNS(A2:D10)", 4), ("ADDRESS(2,3)", "$C$2"), ("ADDRESS(2,3,4)", "C2"), ('ADDRESS(2,3,1,1,"Số liệu")', "'Số liệu'!$C$2"), ("LOOKUP(72,K2:K5,L2:L5)", "B"),
        ('LOOKUP(2,1/(F2:F10="Đồ ăn"),B2:B10)', "Bún chả"), ('HYPERLINK("https://example.com","mở")', "mở"), ("SUM(C2:INDEX(C2:C10,3))", 45), ("SUM(C2:C4 C3:D3)", 8), ("SUM(C2:C4,C3:C5)", 45 + 47), ("SUM(Doanh_số)", total), ("COUNTIF(Doanh_số,\">=\"&K3)", 0), ("SUM(C:C)", total), ("SUM(2:2)", 12 + 35000 + day(2026, 1, 5) + 24 - 10000 + day(2008, 1, 1) - 1000),
    ]


def logic():
    return [
        ('IF(C2>10,"nhiều","ít")', "nhiều"), ("IF(FALSE,1)", False), ("IF(C2>10,)", 0), ('_xlfn.IFS(C3>10,"a",C3>5,"b",TRUE,"c")', "b"), ('_xlfn.IFS(FALSE,1)', N), ('_xlfn.SWITCH(2,1,"một",2,"hai","khác")', "hai"), ('_xlfn.SWITCH(9,1,"một","khác")', "khác"), ("AND(C2>10,D2>0)", True), ("AND(TRUE,FALSE)", False), ("OR(FALSE,C2=12)", True),
        ("NOT(TRUE)", False), ("_xlfn.XOR(TRUE,TRUE)", False), ('IFERROR(1/0,"lỗi")', "lỗi"), ('IFERROR(VLOOKUP("x",A2:B10,2,0),"")', ""), ("_xlfn.IFNA(NA(),0)", 0), ("_xlfn.IFNA(1/0,0)", DIV), ("ISBLANK(G3)", True), ("ISBLANK(G2)", False), ("ISNUMBER(A2)", False), ("ISNUMBER(E2)", True), ("ISTEXT(A2)", True), ("ISERROR(H10)", True), ("ISNA(H10)", True),
        ("ISERR(NA())", False), ("ISLOGICAL(FALSE)", True), ("ISNONTEXT(1)", True), ("ISEVEN(4)", True), ("ISODD(-1)", True), ("ISREF(A1)", True), ("_xlfn.ISFORMULA(H2)", True), ("_xlfn.ISFORMULA(C2)", False), ("TYPE(1)", 1), ('TYPE("a")', 2), ("TYPE(TRUE)", 4), ("TYPE(NA())", 16), ("TYPE({1,2})", 64), ("N(TRUE)", 1), ('N("a")', 0), ("ERROR.TYPE(NA())", 7), ("ERROR.TYPE(1/0)", 2),
        ("1/0", DIV), ('"a"+1', VALUE), ("NA()", N), ("A1:A2 C3:C4", NULL), ("INDEX(A2:B3,5,1)", REF), ('""+0', VALUE), ("SUM(A2:A10)", 0), ("SUM(H2:H9)", 2 * sum(Q[:-1])), ("IF(NA(),1,2)", N), ("IF(TRUE,1,1/0)", 1), ("COUNTIF(H2:H10,NA())", 1), ('COUNTIF(C2:C10,">="&10)', 5),
        ('IF(AND(C2>=10,F2="Đồ uống"),D2*0.9,D2)', 31500), ("IF(ISBLANK(G3),\"trống\",G3)", "trống"), ("NOT(0)", True), ("OR(0,1)", True), ('AND("a")', VALUE), ("IF(\"TRUE\",1,2)", 1),
    ]


def money():
    rate, n, loan = 0.08 / 12, 60, 500000000
    pay = lambda r, k, pv, fv=0.0, start=0: -(pv * (1 + r) ** k + fv) * r / ((1 + r) ** k - 1) / (1 + r * start)  # noqa: E731
    owe = lambda r, k, p, pv: pv * (1 + r) ** k + p * ((1 + r) ** k - 1) / r  # noqa: E731
    p = pay(rate, n, loan)
    flow = [-1000, 300, 400, 500, 200]
    npv = lambda r, v=flow: sum(x / (1 + r) ** i for i, x in enumerate(v))  # noqa: E731
    dated = lambda r: sum(v / (1 + r) ** ((d - CASH[0][1]).days / 365) for v, d in CASH)  # noqa: E731
    gone = lambda k: -owe(rate, k, p, loan) * rate  # noqa: E731
    p9 = pay(0.09 / 12, 360, 125000)
    fixed = round(1 - (100000 / 1000000) ** (1 / 6), 3)                    # DB làm tròn tỷ lệ tới ba chữ số
    first = 1000000 * fixed * 7 / 12
    second = (1000000 - first) * fixed
    good = -npv(0.1, [min(x, 0) for x in flow])
    back = sum(max(x, 0) * 1.12 ** (4 - i) for i, x in enumerate(flow))
    return [
        ("PMT(8%/12,60,500000000)", p), ("PMT(8%/12,60,500000000,0,1)", pay(rate, n, loan, 0, 1)), ("PMT(0,10,1000)", -100), ("IPMT(8%/12,1,60,500000000)", -loan * rate), ("PPMT(8%/12,1,60,500000000)", p + loan * rate), ("IPMT(8%/12,24,60,500000000)", gone(23)), ("PPMT(8%/12,24,60,500000000)", p - gone(23)),
        ("NPER(1%,-10000000,300000000)", -math.log(1 - 300000000 * 0.01 / 10000000) / math.log(1.01)), ("ROUND(RATE(60,-10138197,500000000),9)", round(root(lambda r: owe(r, 60, -10138197, 500000000), 1e-6, 0.05), 9)), ("PV(7%/12,240,-5000000)", 5000000 * (1 - (1 + 0.07 / 12) ** -240) / (0.07 / 12)),
        ("FV(6%/12,12,-2000000,-10000000,1)", 10000000 * 1.005 ** 12 + 2000000 * 1.005 * (1.005 ** 12 - 1) / 0.005), ("NPV(10%,Q2:Q6)", npv(0.1) / 1.1), ("Q2+NPV(10%,Q3:Q6)", npv(0.1)), ("ROUND(IRR(Q2:Q6),9)", round(root(npv, 0.0, 1.0), 9)), ("MIRR(Q2:Q6,10%,12%)", (back / good) ** (1 / 4) - 1),
        ("XNPV(9%,N2:N6,O2:O6)", dated(0.09)), ("ROUND(XIRR(N2:N6,O2:O6),6)", round(root(dated, 0.0, 1.0), 6)), ("SLN(30000000,7500000,10)", 2250000), ("SYD(30000,7500,10,1)", 22500 * 10 / 55), ("SYD(30000,7500,10,10)", 22500 / 55), ("DB(1000000,100000,6,1,7)", first), ("DB(1000000,100000,6,2,7)", second), ("DDB(2400,300,10,1)", 480), ("DDB(2400,300,10,2)", 384),
        ("EFFECT(5.25%,4)", (1 + 0.0525 / 4) ** 4 - 1), ("NOMINAL(5.3543%,4)", 4 * (1.053543 ** 0.25 - 1)), ("CUMIPMT(9%/12,360,125000,1,1,0)", -937.5), ("CUMPRINC(9%/12,360,125000,1,1,0)", p9 + 937.5), ("_xlfn.RRI(96,10000,11000)", 1.1 ** (1 / 96) - 1), ("_xlfn.PDURATION(2.5%,2000,2200)", math.log(1.1) / math.log(1.025)), ("DOLLARDE(1.02,16)", 1.125), ("ISPMT(10%/12,1,36,8000000)", -8000000 * 0.1 / 12 * 35 / 36),
        ("ROUND(-PMT(1%,12,12000000)*12-12000000,0)", away(-pay(0.01, 12, 12000000) * 12 - 12000000)),
    ]


def spills():
    """(công thức, mảng kết quả). Mỗi mảng tràn từ một ô."""
    food = [[a, b, c] for a, b, c, *_, g, _n in ROWS if g == "Đồ ăn"]
    cols = lambda *v: [list(r) for r in zip(*v)]  # noqa: E731
    one = lambda v: [[x] for x in v]  # noqa: E731
    order = sorted(range(9), key=lambda i: Q[i])
    return [
        ('_xlfn._xlws.FILTER(A2:C10,F2:F10="Đồ ăn")', food), ('_xlfn._xlws.FILTER(A2:C10,F2:F10="x","không có")', [["không có"]]), ('_xlfn._xlws.FILTER(B2:B10,(F2:F10="Đồ uống")*(D2:D10>40000))', one(["Trà đào", "Sinh tố bơ"])), ("_xlfn.UNIQUE(F2:F10)", one(["Đồ uống", "Đồ ăn", "Khác"])),
        ("_xlfn._xlws.SORT(_xlfn.UNIQUE(F2:F10))", one(["Đồ ăn", "Đồ uống", "Khác"])), ("_xlfn._xlws.SORT(C2:C10,,-1)", one(sorted(Q, reverse=True))), ("_xlfn._xlws.SORT(B2:C10,2)", [[GOODS[i], Q[i]] for i in order]), ("_xlfn.SORTBY(B2:B10,C2:C10,-1)", one([GOODS[i] for i in reversed(order)])),
        ("_xlfn.SEQUENCE(3,2,10,5)", [[10, 15], [20, 25], [30, 35]]), ("TRANSPOSE(A2:C3)", [["0012", "0013"], ["Cà phê sữa", "Trà đào"], [12, 8]]), ("_xlfn.TAKE(C2:C10,2)", one(Q[:2])), ("_xlfn.TAKE(C2:C10,-2)", one(Q[-2:])), ("_xlfn.DROP(C2:C10,7)", one(Q[7:])), ("_xlfn.VSTACK(C2:C3,D2:D3)", one([12, 8, 35000, 42000])),
        ("_xlfn.HSTACK(C2:C3,D2:D3)", [[12, 35000], [8, 42000]]), ("_xlfn.TOCOL(C2:D3)", one([12, 35000, 8, 42000])), ("_xlfn.TOROW(C2:D3,,TRUE)", [[12, 8, 35000, 42000]]), ("_xlfn.WRAPROWS(C2:C7,2)", [[12, 8], [25, 14], [3, 40]]), ("_xlfn.WRAPCOLS(C2:C7,2)", [[12, 25, 3], [8, 14, 40]]), ("_xlfn.CHOOSECOLS(A2:D3,1,4)", [["0012", 35000], ["0013", 42000]]),
        ("_xlfn.CHOOSEROWS(B2:B10,1,-1)", one(["Cà phê sữa", "Trả hàng"])), ("_xlfn.EXPAND(C2:C3,3,2,0)", [[12, 0], [8, 0], [0, 0]]), ("FREQUENCY(C2:C10,{5;15;30})", one([sum(q <= 5 for q in Q), sum(5 < q <= 15 for q in Q), sum(15 < q <= 30 for q in Q), sum(q > 30 for q in Q)])), ("MMULT({1,2;3,4},{5;6})", one([17, 39])),
        ("MINVERSE({2,0;0,4})", [[0.5, 0], [0, 0.25]]), ("C2:C4*D2:D4", one([12 * 35000, 8 * 42000, 25 * 20000])), ("ROUND(LINEST(C2:C10,D2:D10),9)", [[round(st.linear_regression(P, Q).slope, 9), round(st.linear_regression(P, Q).intercept, 9)]]), ('_xlfn.TEXTSPLIT("a,b;c,d",",",";")', [["a", "b"], ["c", "d"]]),
        ("ROW(A1:A3)", one([1, 2, 3])), ('IF(C2:C5>10,"nhiều","ít")', one(["nhiều", "ít", "nhiều", "nhiều"])), ("LEN(B2:B4)", one([10, 7, 7])), ("_xlfn.UNIQUE(_xlfn.VSTACK(F2:F4,F9:F10))", one(["Đồ uống", "Đồ ăn"])), ('_xlfn._xlws.FILTER(C2:C10,C2:C10>100)', [[VALUE]]),                       # màn hình hiện #CALC!, trong tệp Excel cũng ghi #VALUE!
        ('_xlfn._xlws.SORT({"Khác";"Đồ ăn";"Dưa";"Em";"Đậu";"ăn";"Ánh";"Da"})', one(["Ánh", "ăn", "Da", "Dưa", "Đậu", "Đồ ăn", "Em", "Khác"])),       # Dưa trước Đậu, Ánh trước ăn: theo bảng chữ cái tiếng Việt
    ]


def region():
    """Vùng Việt Nam: phẩy là phần thập phân, chấm ngăn hàng nghìn, ngày trước tháng. Chuỗi trong công thức viết theo vùng của người dùng."""
    return [
        ('"Tổng: "&C2/8', "Tổng: 1,5"), ('"Tổng: "&(0.1+0.2)', "Tổng: 0,3"), ('"Tổng: "&1.1*3', "Tổng: 3,3"), ('CONCATENATE(C2/8," kg")', "1,5 kg"), ('_xlfn.CONCAT(C2/8," kg")', "1,5 kg"), ('_xlfn.TEXTJOIN("; ",TRUE,C2/8,2.5)', "1,5; 2,5"), ("LEFT(C2/8,2)", "1,"), ("MID(C2/8,2,2)", ",5"),
        ('SUBSTITUTE(C2/8,",",".")', "1.5"), ('FIND(",",C2/8)', 2), ('EXACT(C2/8,"1,5")', True), ('TEXT(1234567.5,"#.##0,0")', "1.234.567,5"), ('TEXT(D2*C2,"#.##0")&" đ"', "420.000 đ"), ("FIXED(1234.567,1)", "1.234,6"), ("DOLLAR(1234.5,0)", "1.235 ₫"), ('VALUE("1,5")', 1.5), ('"1,5"*2', 3), ('VALUE("35.000")', 35000),
        ('VALUE("1.234.567,5")', 1234567.5), ('VALUE("12,5%")', 0.125), ('DATEVALUE("05/01/2026")', day(2026, 1, 5)), ('VALUE("31/12/2026")', day(2026, 12, 31)), ('YEAR("31/12/2026")', 2026), ('"31/12/2026"-"01/12/2026"', 30), ('TEXT("31/12/2026","yyyy-mm-dd")', "2026-12-31"), ('TEXT(E2,"dddd")', "Thứ Hai"), ('TEXT(0.285,"0,0%")', "28,5%"),
        ('COUNTIF(D2:D10,">=35000,5")', 4), ('COUNTIF(E2:E10,">=01/03/2026")', 4), ('SUMIF(E2:E10,"<01/02/2026",C2:C10)', 18), ('SUMIFS(C2:C10,E2:E10,">=01/01/2026",E2:E10,"<=31/01/2026")', 20), ('COUNTIF(E2:E10,"05/01/2026")', 1), ('_xlfn.NUMBERVALUE("1,5")', 1.5), ('"Đ">"E"', False), ('"ă"<"b"', True), ('"đ">"d"', True),
        ('"Ngày "&TEXT(E2,"dd/mm/yyyy")', "Ngày 05/01/2026"), ('"Ngày "&DAY(E2)&" tháng "&MONTH(E2)&" năm "&YEAR(E2)', "Ngày 5 tháng 1 năm 2026"), ('TEXT(E2,"mmmm")', "Tháng Giêng"), ('ISNUMBER("1,5"+0)', True), ('IFERROR("1.5"+0,"không phải số")', "không phải số"),
    ]


# Chương trình chưa tính được nhưng phải giữ nguyên công thức, để Excel hoặc WPS mở ra vẫn dùng được
KEPT = [("_xlfn.LET(_xlpm.a,5,_xlpm.b,_xlpm.a*2,_xlpm.a+_xlpm.b)", 15), ("_xlfn.LAMBDA(_xlpm.x,_xlpm.x^2)(4)", 16), ("AREAS((A1:B2,C3))", 2), ("RANK(C2,(C2:C4,C7:C9))", 4), ("_xlfn.HAMSAUNAY(C2)", 7), ("_xll.HAMRIENG(C2)", 9)]
LISTS = [("Cộng và đếm", counting), ("Số", numbers), ("Chữ", words), ("Ngày giờ", dates), ("Tra cứu", finding), ("Lô-gic và lỗi", logic), ("Tiền", money), ("Theo vùng", region)]


def dap_an_ham():
    b = Book("Đáp án hàm", stale=True)
    s = b.sheet("Số liệu")
    s.row(1, ["Mã hàng", "Tên hàng", "Số lượng", "Đơn giá", "Ngày", "Nhóm", "Ghi chú", "Gấp đôi"], **TOP)
    for i, r in enumerate(ROWS, 2):
        s.row(i, r, each=[dict(fmt="@"), None, None, dict(fmt=WHOLE), dict(fmt=DAY)])
        s.put(f"H{i}", F(f"IF(C{i}<0,NA(),C{i}*2)", N if r[2] < 0 else r[2] * 2))
    s.row(1, ["Từ điểm", "Xếp loại"], start=11, **TOP)
    s.row(1, ["Dòng tiền", "Ngày"], start=14, **TOP)
    s.put("Q1", "Đều kỳ", **TOP)
    for i, m in enumerate(MARKS, 2):
        s.row(i, m, start=11)
    for i, (v, d) in enumerate(CASH, 2):
        s.row(i, [v, d], start=14, each=[None, dict(fmt=DAY)])
    for i, v in enumerate((-1000, 300, 400, 500, 200), 2):
        s.put(f"Q{i}", v)
    s.widths.update({2: 16, 4: 12, 5: 12, 6: 12, 15: 12})
    b.name("Doanh_số", "'Số liệu'!$C$2:$C$10")
    expect = {f"Số liệu!H{i}": s_value for i, s_value in ((i, {"error": "#N/A"} if q < 0 else q * 2) for i, q in enumerate(Q, 2))}

    def put(sheet, ref, value):
        sheet.put(ref, value)
        expect[f"{sheet.name}!{ref}"] = b.keep["cells"][sheet.name][ref]
    for name, make in LISTS:
        t = b.sheet(name)
        t.row(1, ["Công thức", "Kết quả"], **TOP)
        t.widths.update({1: 60, 2: 24})
        for i, (text, value) in enumerate(make(), 2):
            t.put(f"A{i}", text.replace("_xlfn._xlws.", "").replace("_xlfn.", "").replace("_xlpm.", ""), fmt="@")
            put(t, f"B{i}", F(on_data(text), value))
    t, r = b.sheet("Mảng tự tràn"), 1
    t.widths[1] = 60
    for text, table in spills():
        t.put(f"A{r}", text.replace("_xlfn._xlws.", "").replace("_xlfn.", ""), fmt="@")
        for i, line in enumerate(table):
            for j, value in enumerate(line):
                put(t, f"{col(3 + j)}{r + i}", F(on_data(text), value, area=f"C{r}:{col(2 + len(line))}{r + len(table) - 1}", dynamic=True) if i == j == 0 else F("", value))
        r += len(table) + 1
    k = b.sheet("Hàm chưa có")
    k.row(1, ["Công thức", "Kết quả"], **TOP)
    for i, (text, value) in enumerate(KEPT, 2):
        k.put(f"A{i}", text, fmt="@")
        k.put(f"B{i}", F(on_data(text), value))
    b.sheet("Nháp").put("A1", 1)
    return b, {"sheet": "Nháp", "cell": "A1", "type": "2", "expect": expect, "then": None}


def on_data(text):
    """Công thức viết như đang đứng ở trang Số liệu; ở trang khác thì thêm tên trang vào trước mỗi địa chỉ, trừ trong chuỗi."""
    import re
    out = []
    for i, part in enumerate(re.split(r'("(?:[^"]|"")*")', text)):
        out.append(part if i % 2 else re.sub(r"(?<![\w.$!'])(\$?[A-Z]{1,2}\$?\d+(?::\$?[A-Z]{1,2}\$?\d+)?|[A-Z]:[A-Z]|(?<=\()\d+:\d+)(?![\w(.])", r"'Số liệu'!\1", part))
    return "".join(out)


__all__ = ["dap_an_ham", "at"]
