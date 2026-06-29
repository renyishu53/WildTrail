"""山野智行 — 测试数据生成脚本"""
import sys, os, random, bcrypt
from datetime import datetime, date, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import SessionLocal, Base, engine
from models.user import User, UserRole, UserIdentity, UserStatus
from models.route import HikingRoute, RouteCategory, RouteDifficulty, RouteStatus
from models.product import Product, ProductCategory, ProductCondition, ProductStatus
from models.qa import QA, QAType, QACategory, QAStatus
from models.buddy import HikingBuddy, FitnessLevel, BuddyStatus, BuddyApplication, ApplicationStatus
from models.order import Order, OrderItem, OrderStatus, generate_order_id
from models.favorite import Favorite, Comment
from routers.auth import _ensure_default_avatar

# ── 确保表已创建 ──
Base.metadata.create_all(bind=engine)

db = SessionLocal()

def hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

# ═══════════════════════════════════════════
# 1. 用户
# ═══════════════════════════════════════════
print("Creating users...")
users_data = [
    {"username": "山野行者", "phone": "13800000001", "identity": UserIdentity.SENIOR, "role": UserRole.ADMIN},
    {"username": "背包客小李", "phone": "13800000002", "identity": UserIdentity.SENIOR, "role": UserRole.USER},
    {"username": "户外小白", "phone": "13800000003", "identity": UserIdentity.BEGINNER, "role": UserRole.USER},
    {"username": "雪山飞狐", "phone": "13800000004", "identity": UserIdentity.SENIOR, "role": UserRole.USER},
    {"username": "露营达人阿强", "phone": "13800000005", "identity": UserIdentity.SENIOR, "role": UserRole.USER},
    {"username": "徒步爱好者", "phone": "13800000006", "identity": UserIdentity.BEGINNER, "role": UserRole.USER},
    {"username": "装备控老王", "phone": "13800000007", "identity": UserIdentity.SENIOR, "role": UserRole.USER},
    {"username": "自然摄影师", "phone": "13800000008", "identity": UserIdentity.SENIOR, "role": UserRole.USER},
    {"username": "周末探险家", "phone": "13800000009", "identity": UserIdentity.BEGINNER, "role": UserRole.USER},
    {"username": "越野跑者", "phone": "13800000010", "identity": UserIdentity.SENIOR, "role": UserRole.USER},
]

users = []
for u in users_data:
    existing = db.query(User).filter(User.phone == u["phone"]).first()
    if existing:
        users.append(existing)
    else:
        user = User(
            username=u["username"],
            password_hash=hash_pw("test123"),
            phone=u["phone"],
            role=u["role"],
            identity=u["identity"],
            status=UserStatus.ACTIVE,
            contact=f"微信号: {u['username']}_wx",
        )
        db.add(user)
        db.flush()
        _ensure_default_avatar(user, db)
        users.append(user)

# admin 用户（init_db.sql 里已创建，role 值可能大小写不匹配，直接跳过）
try:
    admin = db.query(User).filter(User.username == "admin").first()
    if admin:
        users.insert(0, admin)
except KeyError:
    pass  # ENUM 大小写不匹配，跳过

db.commit()
print(f"  [OK] {len(users)} users")

# ═══════════════════════════════════════════
# 2. 路线
# ═══════════════════════════════════════════
print("Creating routes...")
routes_data = [
    {
        "title": "黄山经典徒步路线",
        "category": RouteCategory.DAY_HIKE,
        "region": "安徽黄山",
        "distance": 12.5,
        "elevation": 1860,
        "difficulty": RouteDifficulty.MEDIUM,
        "season": "春秋",
        "description": "黄山以奇松、怪石、云海、温泉四绝闻名于世。此路线从云谷寺出发，经白鹅岭、光明顶至玉屏楼，涵盖黄山最精华的风景。沿途可欣赏迎客松、飞来石、西海大峡谷等著名景点。全程约6-8小时，适合有一定徒步经验的户外爱好者。",
        "supplies": "登山杖、防滑鞋、冲锋衣、2L水、能量棒、防晒霜、雨衣",
        "risk_tips": "黄山天气多变，出发前务必查看天气预报；雨天石阶湿滑，注意防滑；雷雨天气请勿在山顶停留。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "武功山高山草甸穿越",
        "category": RouteCategory.HEAVY,
        "region": "江西萍乡",
        "distance": 22.0,
        "elevation": 1918,
        "difficulty": RouteDifficulty.HARD,
        "season": "夏秋",
        "description": "武功山被誉为'云中草原'，拥有十万亩高山草甸，是华东地区最经典的户外穿越路线之一。从龙山村出发，经金顶、发云界至羊狮幕，两天一夜的行程让你充分感受高山草甸的壮美。日出、云海、星空，每一帧都是大片。",
        "supplies": "帐篷、睡袋（温标0℃）、防潮垫、登山杖、头灯、3L水、干粮2天份、充电宝、急救包、防晒用品",
        "risk_tips": "金顶海拔较高，夜间温度低，注意保暖；草甸路段缺少遮阴，夏季需注意防晒和补水；遇到大雾天气容易迷路，建议跟随有经验的队伍。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "西湖环湖徒步",
        "category": RouteCategory.SHORT,
        "region": "浙江杭州",
        "distance": 10.0,
        "elevation": 50,
        "difficulty": RouteDifficulty.EASY,
        "season": "全年",
        "description": "西湖环湖是最适合新手的入门级徒步路线。沿苏堤、白堤、杨公堤环绕西湖一圈，途经断桥残雪、雷峰塔、花港观鱼等十大景点。全程平坦，柏油路面，适合全家出游、晨练或黄昏散步。",
        "supplies": "舒适运动鞋、遮阳帽、相机、水壶",
        "risk_tips": "周末游客较多，建议错峰出行；湖边注意安全，不要靠近无护栏的水域。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "四姑娘山二峰登顶",
        "category": RouteCategory.CAMPING,
        "region": "四川阿坝",
        "distance": 28.0,
        "elevation": 5276,
        "difficulty": RouteDifficulty.HARD,
        "season": "6-10月",
        "description": "四姑娘山二峰是入门级雪山攀登的最佳选择，海拔5276米。从日隆镇出发，经大本营冲顶，需3天2夜。这是你人生第一座雪山的最佳起点，不需要专业攀冰技术，但需要良好的体能和毅力。",
        "supplies": "高山帐篷、羽绒睡袋（温标-15℃）、冰爪、冰镐、高山靴、冲锋衣裤、抓绒衣、保暖内衣、头灯、雪镜、防晒霜SPF50+、氧气瓶、高热量食品",
        "risk_tips": "高海拔地区注意预防高原反应，建议提前在日隆镇适应1-2天；天气变化剧烈，需有备用方案；必须聘请当地向导或加入专业登山队。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "徽杭古道徒步",
        "category": RouteCategory.DAY_HIKE,
        "region": "安徽绩溪",
        "distance": 15.0,
        "elevation": 1050,
        "difficulty": RouteDifficulty.EASY,
        "season": "春秋",
        "description": "徽杭古道是中国十大古道之一，历史上是徽商入浙的必经之路。从绩溪鱼川村出发，经蓝天凹、江南第一关，全程约15公里。古道保存完好，沿途青山绿水，竹林掩映，风景秀丽。",
        "supplies": "徒步鞋、登山杖、1.5L水、午餐便当、相机",
        "risk_tips": "部分路段为石板路，雨天较滑；蓝天凹风力较大，注意防风。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "雨崩村徒步",
        "category": RouteCategory.CAMPING,
        "region": "云南迪庆",
        "distance": 35.0,
        "elevation": 3800,
        "difficulty": RouteDifficulty.HARD,
        "season": "5-10月",
        "description": "雨崩村被称为'人神共居的地方'，是梅里雪山脚下的世外桃源。从西当村出发，徒步进入雨崩，再前往冰湖和神瀑，全程3-4天。沿途可仰望梅里雪山主峰卡瓦格博，感受藏区独特的自然与人文景观。",
        "supplies": "帐篷、睡袋、防潮垫、登山杖、冲锋衣、3L水、干粮3天、防晒霜、高原药品、现金（村里无ATM）",
        "risk_tips": "高海拔徒步需预防高原反应；进入雨崩需购买门票；尊重当地藏族风俗和信仰；雨季注意山体滑坡。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "长城箭扣段徒步",
        "category": RouteCategory.DAY_HIKE,
        "region": "北京怀柔",
        "distance": 10.0,
        "elevation": 1000,
        "difficulty": RouteDifficulty.MEDIUM,
        "season": "春秋",
        "description": "箭扣长城是明长城最险峻的一段，也是摄影爱好者的天堂。从西栅子村出发，经箭扣、鹰飞倒仰、天梯至慕田峪，全程约10公里。长城蜿蜒于崇山峻岭之间，气势磅礴，尤其适合日出和日落时分拍摄。",
        "supplies": "登山鞋（防滑）、手套、登山杖、2L水、能量食品、相机",
        "risk_tips": "箭扣部分路段为野长城，坍塌严重，攀爬需格外小心；鹰飞倒仰段极为险峻，恐高者慎入；禁止在长城上生火和露营。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "稻城亚丁转山",
        "category": RouteCategory.CAMPING,
        "region": "四川甘孜",
        "distance": 45.0,
        "elevation": 4700,
        "difficulty": RouteDifficulty.HARD,
        "season": "6-10月",
        "description": "稻城亚丁被誉为'蓝色星球上的最后一片净土'。转山路线从冲古寺出发，经洛绒牛场、牛奶海、五色海、仙乃日神山，全程约45公里，需要4-5天。三座神山（仙乃日、央迈勇、夏诺多吉）的壮美让人终生难忘。",
        "supplies": "高山帐篷、羽绒睡袋（温标-10℃）、登山杖、冲锋衣裤、保暖层、防晒霜SPF50+、高原药品、卫星电话、5天干粮、水净化器",
        "risk_tips": "海拔极高，严重高原反应者请勿前往；转山部分路段无信号，需提前报备行程；当地气候多变，一天内可能经历四季。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "莫干山竹林徒步",
        "category": RouteCategory.SHORT,
        "region": "浙江湖州",
        "distance": 8.0,
        "elevation": 720,
        "difficulty": RouteDifficulty.EASY,
        "season": "全年",
        "description": "莫干山是中国四大避暑胜地之一，以竹海、清泉、别墅群闻名。徒步路线穿梭于竹林之间，途经剑池、芦花荡、怪石角等景点。全程约8公里，轻松惬意，适合周末家庭出游。",
        "supplies": "运动鞋、遮阳帽、水、零食、驱蚊液",
        "risk_tips": "竹林内蚊虫较多，夏季需做好防蚊措施；部分路段有台阶，老人小孩需注意。",
        "status": RouteStatus.PUBLISHED,
    },
    {
        "title": "虎跳峡高路徒步",
        "category": RouteCategory.HEAVY,
        "region": "云南丽江",
        "distance": 25.0,
        "elevation": 2670,
        "difficulty": RouteDifficulty.MEDIUM,
        "season": "4-6月,9-11月",
        "description": "虎跳峡高路是世界十大经典徒步路线之一。从桥头镇出发，经纳西雅阁、28道拐、Halfway客栈至中虎跳，全程两天。行走在哈巴雪山和玉龙雪山之间，脚下是奔腾的金沙江，壮丽非凡。",
        "supplies": "登山杖、徒步鞋、冲锋衣、2L水、干粮、防晒霜、充电宝",
        "risk_tips": "28道拐路段持续上坡，耗费体力较大；部分路段较窄，注意脚下安全；夏季金沙江水位上涨，中虎跳石可能关闭。",
        "status": RouteStatus.PUBLISHED,
    },
]

routes = []
for r in routes_data:
    route = HikingRoute(
        title=r["title"],
        category=r["category"],
        region=r["region"],
        distance=r["distance"],
        elevation=r["elevation"],
        difficulty=r["difficulty"],
        season=r["season"],
        description=r["description"],
        supplies=r["supplies"],
        risk_tips=r["risk_tips"],
        cover_image="",
        status=r["status"],
        publisher_id=random.choice(users).id,
        views=random.randint(50, 5000),
        likes=random.randint(5, 300),
    )
    db.add(route)
    db.flush()
    routes.append(route)
db.commit()
print(f"  [OK] {len(routes)} routes")

# ═══════════════════════════════════════════
# 3. 装备商品
# ═══════════════════════════════════════════
print("Creating products...")
products_data = [
    {"name": "始祖鸟 Beta AR 冲锋衣", "category": ProductCategory.CLOTHING, "price": 5299.00, "stock": 15, "description": "Gore-Tex Pro面料，极致防水透气，适合高山徒步和恶劣天气。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "哥伦比亚徒步鞋 OutDry", "category": ProductCategory.CLOTHING, "price": 899.00, "stock": 30, "description": "OutDry防水科技，Omni-Grip大底防滑耐磨，中帮保护脚踝。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "Black Diamond 登山杖", "category": ProductCategory.PROTECTION, "price": 698.00, "stock": 25, "description": "碳纤维材质，轻量仅240g，折叠式设计方便收纳。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "牧高笛 双人帐篷 冷山3", "category": ProductCategory.CAMPING, "price": 499.00, "stock": 20, "description": "三季帐，双层设计，防水指数3000mm，适合大多数户外露营场景。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "Osprey Kestrel 48L 背包", "category": ProductCategory.CAMPING, "price": 1499.00, "stock": 12, "description": "AirScape背板透气舒适，48L容量适合2-3天徒步，多仓分区设计。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "黑冰 G700 羽绒睡袋", "category": ProductCategory.CAMPING, "price": 799.00, "stock": 18, "description": "700蓬鹅绒，舒适温标-5℃，极限-12℃，适合三季露营。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "山力士 头灯 H150", "category": ProductCategory.PROTECTION, "price": 159.00, "stock": 40, "description": "150流明，IPX6防水，USB充电，续航12小时。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "户外急救包 36件套", "category": ProductCategory.PROTECTION, "price": 89.00, "stock": 50, "description": "含创可贴、绷带、止血带、急救毯等36件，户外出行必备。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "山之厨 户外自热米饭", "category": ProductCategory.FOOD, "price": 25.00, "stock": 100, "description": "无需火源，15分钟自热，红烧牛肉/咖喱鸡肉/宫保鸡丁三种口味可选。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "GU 能量胶 混合装", "category": ProductCategory.FOOD, "price": 12.00, "stock": 200, "description": "马拉松/越野跑专用，每包100卡路里，含电解质和氨基酸。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "Patagonia 抓绒衣 R1", "category": ProductCategory.CLOTHING, "price": 1299.00, "stock": 10, "description": "Polartec Power Grid面料，透气保暖，中间层最佳选择。", "is_secondhand": False, "condition": None, "images": ""},
    {"name": "露营炉头 BRS-3000T", "category": ProductCategory.CAMPING, "price": 199.00, "stock": 25, "description": "钛合金材质仅25g，火力3500W，适合轻量化露营。", "is_secondhand": False, "condition": None, "images": ""},
    # 二手装备
    {"name": "二手 始祖鸟 Atom LT 棉服", "category": ProductCategory.CLOTHING, "price": 899.00, "stock": 1, "description": "穿了一个雪季，轻微使用痕迹，保暖性能依然出色。M码，适合170-178cm身高。", "is_secondhand": True, "condition": ProductCondition.GOOD, "images": ""},
    {"name": "二手 格里高利 Baltoro 65L 背包", "category": ProductCategory.CAMPING, "price": 899.00, "stock": 1, "description": "用过3次长线，肩带略有磨损，背负系统完好。65L适合5-7天徒步。", "is_secondhand": True, "condition": ProductCondition.GOOD, "images": ""},
    {"name": "二手 MSR Hubba NX 单人帐篷", "category": ProductCategory.CAMPING, "price": 1200.00, "stock": 1, "description": "使用过约15晚，地布有正常使用痕迹，无破损漏雨，已清洁消毒。", "is_secondhand": True, "condition": ProductCondition.LIKE_NEW, "images": ""},
]

products = []
for p in products_data:
    product = Product(
        name=p["name"],
        category=p["category"],
        price=p["price"],
        stock=p["stock"],
        description=p["description"],
        is_secondhand=p["is_secondhand"],
        condition=p["condition"],
        seller_id=random.choice(users).id,
        status=ProductStatus.LISTED,
        images=p["images"],
    )
    db.add(product)
    db.flush()
    products.append(product)
db.commit()
print(f"  [OK] {len(products)} products")

# ═══════════════════════════════════════════
# 4. 问答
# ═══════════════════════════════════════════
print("Creating QA...")
qa_data = [
    {
        "type": QAType.QUESTION, "category": QACategory.BEGINNER,
        "title": "第一次徒步需要准备什么装备？",
        "content": "我是纯新手，想开始尝试户外徒步，但不知道该买什么装备。预算2000以内，主要走一日短线，求老驴推荐必备装备清单！",
        "answers": [
            "2000预算走一日短线绰绰有余！推荐优先级：1) 徒步鞋（500-800元，最重要！推荐哥伦比亚或凯乐石）；2) 双肩背包20-30L（200-400元，Osprey或迪卡侬）；3) 速干衣裤（200元，迪卡侬够用）；4) 登山杖一对（100-200元）；5) 雨衣+防晒+水壶（200元）。剩下的钱买点能量食品，出发吧！",
            "补充一点：不要穿纯棉T恤！出汗后湿了干不了容易失温。袜子也很重要，买专业的徒步袜，厚底的，防磨脚。",
        ],
    },
    {
        "type": QAType.QUESTION, "category": QACategory.RISK,
        "title": "遇到雷雨天气怎么办？",
        "content": "上周走武功山遇到雷阵雨，吓得不轻。求教户外遇到雷雨天气的正确应对方法，尤其是山顶和山脊上。",
        "answers": [
            "雷雨天气黄金法则：1) 立即下山，远离山脊和山顶；2) 远离孤立的大树（至少树高的2倍距离）；3) 蹲在低洼处，双脚并拢，双手抱膝，减少接地点；4) 扔掉金属登山杖，关闭手机和电子设备；5) 远离水域和铁丝网。如果在帐篷里，远离帐杆，蹲在垫子上。",
            "提前预防比应对更重要：出发前查看天气，山区夏季午后雷雨多发，尽量早出发早下山，中午12点前过山顶。",
        ],
    },
    {
        "type": QAType.EXPERIENCE, "category": QACategory.CLOTHING,
        "title": "三层穿衣法详解——我的秋冬徒步穿着心得",
        "content": "走了三年户外，踩过无数坑，今天分享一下三层穿衣法的实践心得。\n\n内层（排汗层）：美利奴羊毛 > 合成纤维速干 > 纯棉（绝对不要！）。推荐Icebreaker或Smartwool的羊毛内衣，虽然贵但穿了好几年。\n\n中层（保暖层）：抓绒衣和薄羽绒各有优势。抓绒透气好但重，羽绒轻但怕湿。一日徒步推荐抓绒，多日露营推荐羽绒。Patagonia R1和始祖鸟Atom LT都是经典之选。\n\n外层（防护层）：冲锋衣看防水指数，日常徒步10000mm足够，高山恶劣天气需要20000mm以上。透气性同样重要，Gore-Tex是标杆但不是唯一选择。\n\n记住：出发时微凉，走起来刚好——这是判断穿得是否合适的标准。",
        "answers": [],
    },
    {
        "type": QAType.QUESTION, "category": QACategory.EMERGENCY,
        "title": "野外迷路了怎么办？",
        "content": "害怕在山里迷路，求教野外方向辨别和求救方法，以及必备的应急装备。",
        "answers": [
            "应急六步法：1) 停下来！S.T.O.P原则（Stop停下, Think思考, Observe观察, Plan计划）；2) 用手机GPS定位，或打开两步路/六只脚App看轨迹；3) 如果没有信号，利用太阳+手表辨别方向（时针指向太阳，时针与12点夹角的平分线指向南方）；4) 寻找溪流，顺流而下通常能找到人烟；5) 发出求救信号：三声哨响/三堆烟火/三面反光镜，国际通用；6) 随身必带：充电宝、哨子、指南针、急救毯、头灯。",
            "最重要的：出发前告诉家人你的路线和预计返回时间！去陌生路线一定要下载离线路书。",
        ],
    },
    {
        "type": QAType.EXPERIENCE, "category": QACategory.TEAM,
        "title": "如何组织一次成功的AA户外活动",
        "content": "作为领队带了两年队伍，总结几条经验：\n\n1. 提前踩线：不认识的路不要带，对路线难度、水源、营地心中有数\n2. 控制人数：新手路线不超过15人，重装路线不超过10人\n3. 队员筛选：提前了解队员体能和经验，新驴比例不超过30%\n4. 费用透明：AA制提前公布预算，结队后多退少补\n5. 安全第一：永远准备Plan B，天气不好果断取消\n6. 环保意识：LNT无痕山林原则，垃圾全部带走",
        "answers": [],
    },
    {
        "type": QAType.QUESTION, "category": QACategory.MAINTENANCE,
        "title": "冲锋衣怎么清洗和保养？",
        "content": "我的冲锋衣穿了一年防水效果变差了，听说不能随便洗？求正确的清洗和DWR修复方法。",
        "answers": [
            "冲锋衣可以洗也必须洗！污垢会堵塞防水膜的微孔，影响透气性。正确方法：1) 拉上所有拉链，松开抽绳；2) 用专用洗涤剂（Nikwax Tech Wash或Grangers），不要用普通洗衣液/柔顺剂；3) 洗衣机轻柔模式，30℃温水；4) 自然晾干，不要暴晒不要烘干；5) DWR修复：喷雾式或洗涤式DWR处理剂，喷在湿衣服上，低温烘干激活。",
        ],
    },
    {
        "type": QAType.QUESTION, "category": QACategory.BEGINNER,
        "title": "徒步和登山有什么区别？",
        "content": "经常看到徒步、登山、穿越这些词，它们到底有什么区别？选哪种适合我？",
        "answers": [
            "简单区分：\n- 徒步（Hiking）：有明确路径，一天往返，海拔变化不大，如西湖环湖、徽杭古道\n- 登山（Mountaineering）：目标是登顶，涉及高海拔、冰雪地形，需要专业装备，如四姑娘山\n- 穿越（Trekking）：多日长途，从A点到B点，如武功山穿越、雨崩徒步\n\n新手建议从一日徒步开始，逐步进阶到穿越，最后再来登山。",
        ],
    },
    {
        "type": QAType.EXPERIENCE, "category": QACategory.RISK,
        "title": "我的高原反应经历和应对方法",
        "content": "去年去稻城亚丁，在洛绒牛场（4200m）出现了严重高反：头痛欲裂、恶心呕吐、整夜睡不着。分享几点经验：\n\n1. 提前2天到康定（2700m）适应，不要直接飞稻城\n2. 红景天提前一周吃，高原安到了再吃\n3. 多喝水！每天至少3L，尿液保持清澈\n4. 缓慢上升，遵循'爬高睡低'原则\n5. 感觉不对立刻下撤，不要硬撑\n6. 布洛芬缓解头痛，乙酰唑胺（需医生处方）预防高反",
        "answers": [],
    },
]

qa_list = []
for q in qa_data:
    qa = QA(
        type=q["type"],
        category=q["category"],
        title=q["title"],
        content=q["content"],
        status=QAStatus.PUBLISHED,
        author_id=random.choice(users).id,
        likes=random.randint(5, 200),
        views=random.randint(100, 3000),
    )
    db.add(qa)
    db.flush()
    qa_list.append(qa)

    for ans in q["answers"]:
        ans_qa = QA(
            type=QAType.ANSWER,
            category=q["category"],
            title=f"回复：{q['title']}",
            content=ans,
            parent_id=qa.id,
            status=QAStatus.PUBLISHED,
            author_id=random.choice(users).id,
            likes=random.randint(1, 80),
            views=0,
        )
        db.add(ans_qa)
        qa_list.append(ans_qa)
db.commit()
print(f"  [OK] {len(qa_list)} QA entries")

# ═══════════════════════════════════════════
# 5. 约伴（Hiking Buddies）
# ═══════════════════════════════════════════
print("Creating hiking buddies...")
buddies_data = [
    {
        "route_id": routes[1].id, "custom_route": "",
        "departure_date": date.today() + timedelta(days=14),
        "fitness_level": FitnessLevel.MEDIUM, "recruit_count": 3,
        "description": "计划周末两天穿越武功山，目前已有2人（1男1女），再招3人。周六早上从萍乡出发，周日下午返回。要求有徒步经验，能背自己的装备。费用AA，预计人均300元。",
        "status": BuddyStatus.RECRUITING,
    },
    {
        "route_id": routes[3].id, "custom_route": "",
        "departure_date": date.today() + timedelta(days=30),
        "fitness_level": FitnessLevel.INTENSE, "recruit_count": 2,
        "description": "四姑娘山二峰攀登计划，已有向导和2名队员，再招2人。需要提前到日隆镇适应海拔2天。要求有高原徒步经验，体能好。费用AA，预计人均2500元（含向导费）。",
        "status": BuddyStatus.RECRUITING,
    },
    {
        "route_id": None, "custom_route": "杭州九溪十八涧-龙井村-十里琅珰",
        "departure_date": date.today() + timedelta(days=7),
        "fitness_level": FitnessLevel.BEGINNER, "recruit_count": 4,
        "description": "周末轻松徒步，九溪烟树到龙井村，沿途溪水茶园，风景优美。全程约10公里，适合新手。中午在龙井村吃农家菜，下午走十里琅珰到云栖竹径。纯休闲局，欢迎户外萌新！",
        "status": BuddyStatus.RECRUITING,
    },
    {
        "route_id": routes[5].id, "custom_route": "",
        "departure_date": date.today() + timedelta(days=21),
        "fitness_level": FitnessLevel.MEDIUM, "recruit_count": 3,
        "description": "雨崩徒步4天3夜，已有2人，找3个搭子。计划从丽江出发，包车到西当村，徒步进雨崩。冰湖和神瀑都去。要有徒步经验，性格开朗不矫情。",
        "status": BuddyStatus.RECRUITING,
    },
    {
        "route_id": routes[0].id, "custom_route": "",
        "departure_date": date.today() + timedelta(days=3),
        "fitness_level": FitnessLevel.BEGINNER, "recruit_count": 2,
        "description": "黄山一日游，已有3人（2女1男），再找2人拼车。周六早上杭州出发，自驾过去。山上住一晚看日出，周日下山。女生优先（方便拼房）。",
        "status": BuddyStatus.FULL,
    },
]

buddies = []
for b in buddies_data:
    buddy = HikingBuddy(
        route_id=b["route_id"],
        custom_route=b["custom_route"],
        departure_date=b["departure_date"],
        fitness_level=b["fitness_level"],
        recruit_count=b["recruit_count"],
        description=b["description"],
        publisher_id=random.choice(users).id,
        status=b["status"],
    )
    db.add(buddy)
    db.flush()
    buddies.append(buddy)
db.commit()
print(f"  [OK] {len(buddies)} hiking buddies")

# ═══════════════════════════════════════════
# 6. 订单
# ═══════════════════════════════════════════
print("Creating orders...")
orders_data = [
    {"user_id": users[2].id, "total_amount": 899.00, "status": OrderStatus.PAID,
     "items": [{"product_id": products[1].id, "product_name": products[1].name, "price": 899.00, "quantity": 1}]},
    {"user_id": users[3].id, "total_amount": 5299.00, "status": OrderStatus.PAID,
     "items": [{"product_id": products[0].id, "product_name": products[0].name, "price": 5299.00, "quantity": 1}]},
    {"user_id": users[4].id, "total_amount": 799.00, "status": OrderStatus.PAID,
     "items": [{"product_id": products[5].id, "product_name": products[5].name, "price": 799.00, "quantity": 1}]},
]

orders_data.append({"user_id": users[2].id, "total_amount": 184.00, "status": OrderStatus.PENDING_PAY,
    "items": [
        {"product_id": products[6].id, "product_name": products[6].name, "price": 159.00, "quantity": 1},
        {"product_id": products[8].id, "product_name": products[8].name, "price": 25.00, "quantity": 1},
    ]})

orders_data.append({"user_id": users[5].id, "total_amount": 1499.00, "status": OrderStatus.PAID,
    "items": [{"product_id": products[4].id, "product_name": products[4].name, "price": 1499.00, "quantity": 1}]})

orders_data.append({"user_id": users[6].id, "total_amount": 199.00, "status": OrderStatus.PAID,
    "items": [{"product_id": products[11].id, "product_name": products[11].name, "price": 199.00, "quantity": 1}]})

for o in orders_data:
    order = Order(
        id=generate_order_id(),
        user_id=o["user_id"],
        total_amount=o["total_amount"],
        status=o["status"],
        payment_time=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=random.randint(1, 30)) if o["status"] == OrderStatus.PAID else None,
    )
    db.add(order)
    db.flush()
    for item in o["items"]:
        oi = OrderItem(
            order_id=order.id,
            product_id=item["product_id"],
            product_name=item["product_name"],
            price=item["price"],
            quantity=item["quantity"],
        )
        db.add(oi)
db.commit()
print(f"  [OK] {len(orders_data)} orders")

# ═══════════════════════════════════════════
# 7. 收藏 & 评论
# ═══════════════════════════════════════════
print("Creating favorites & comments...")
fav_count = 0
for user in users:
    for _ in range(random.randint(1, 5)):
        target_type = random.choice(["route", "product", "qa"])
        if target_type == "route" and routes:
            target_id = random.choice(routes).id
        elif target_type == "product" and products:
            target_id = random.choice(products).id
        elif target_type == "qa" and qa_list:
            target_id = random.choice(qa_list).id
        else:
            continue
        fav = Favorite(user_id=user.id, target_type=target_type, target_id=target_id)
        db.add(fav)
        fav_count += 1

comment_count = 0
comments_text = [
    "这条路线太棒了，风景绝美！", "感谢分享，很实用！", "上周刚走过，和描述一致",
    "新手友好，推荐！", "装备推荐很到位", "学到了，谢谢大佬",
    "好想去，有没有一起的？", "收藏了，下次试试", "写得真好，点赞",
    "这个信息很有用，感谢！", "厉害厉害，膜拜大神", "路线难度适中，推荐",
]
for _ in range(30):
    target_type = random.choice(["route", "qa", "buddy"])
    if target_type == "route" and routes:
        target_id = random.choice(routes).id
    elif target_type == "qa" and qa_list:
        target_id = random.choice(qa_list).id
    elif target_type == "buddy" and buddies:
        target_id = random.choice(buddies).id
    else:
        continue
    comment = Comment(
        user_id=random.choice(users).id,
        target_type=target_type,
        target_id=target_id,
        content=random.choice(comments_text),
    )
    db.add(comment)
    comment_count += 1

db.commit()
print(f"  [OK] {fav_count} favorites, {comment_count} comments")

# ═══════════════════════════════════════════
# 8. 同步到 ES
# ═══════════════════════════════════════════
print("\nSyncing to Elasticsearch...")
try:
    from services.es_service import sync_document

    # 同步路线
    for r in routes:
        sync_document("routes", r.id, {
            "id": r.id, "title": r.title, "category": r.category.value,
            "region": r.region, "distance": r.distance, "elevation": r.elevation,
            "difficulty": r.difficulty.value, "season": r.season,
            "description": r.description, "supplies": r.supplies or "",
            "risk_tips": r.risk_tips or "", "cover_image": r.cover_image or "",
            "status": r.status.value, "publisher_id": r.publisher_id,
            "views": r.views, "likes": r.likes,
            "created_at": r.created_at.isoformat(),
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        })
    print(f"  [OK] {len(routes)} routes synced to ES")

    # 同步商品
    for p in products:
        sync_document("products", p.id, {
            "id": p.id, "name": p.name, "category": p.category.value,
            "price": p.price, "stock": p.stock,
            "description": p.description or "",
            "is_secondhand": p.is_secondhand,
            "condition": p.condition.value if p.condition else "",
            "seller_id": p.seller_id, "status": p.status.value,
            "is_bundle": p.is_bundle, "images": p.images or "",
            "created_at": p.created_at.isoformat(),
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        })
    print(f"  [OK] {len(products)} products synced to ES")

    # 同步问答
    for q in qa_list:
        sync_document("qa", q.id, {
            "id": q.id, "type": q.type.value, "category": q.category.value,
            "title": q.title, "content": q.content,
            "parent_id": q.parent_id, "status": q.status.value,
            "author_id": q.author_id, "likes": q.likes, "views": q.views,
            "created_at": q.created_at.isoformat(),
            "updated_at": q.updated_at.isoformat() if q.updated_at else None,
        })
    print(f"  [OK] {len(qa_list)} QA entries synced to ES")

    # 同步约伴
    for b in buddies:
        sync_document("hiking_buddies", b.id, {
            "id": b.id, "route_id": b.route_id,
            "custom_route": b.custom_route or "",
            "departure_date": b.departure_date.isoformat(),
            "fitness_level": b.fitness_level.value,
            "recruit_count": b.recruit_count,
            "description": b.description or "",
            "publisher_id": b.publisher_id, "status": b.status.value,
            "created_at": b.created_at.isoformat(),
            "updated_at": b.updated_at.isoformat() if b.updated_at else None,
        })
    print(f"  [OK] {len(buddies)} hiking buddies synced to ES")

except Exception as e:
    print(f"  [WARN] ES sync skipped: {e}")

db.close()
print("\n=== 测试数据生成完成! ===")
print(f"   Users: {len(users)}")
print(f"   Routes: {len(routes)}")
print(f"   Products: {len(products)}")
print(f"   QA: {len(qa_list)}")
print(f"   Hiking Buddies: {len(buddies)}")
print(f"   Orders: {len(orders_data)}")
print(f"   Favorites: {fav_count}")
print(f"   Comments: {comment_count}")
print(f"\n   登录账号: admin / admin123")
print(f"   普通用户密码统一: test123")