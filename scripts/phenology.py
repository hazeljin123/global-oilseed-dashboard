#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""作物物候日历配置：为全球 NDVI 面板的每个作物/国家定义生育阶段。

阶段以【相对生长季位置】表示（0=生长季起始月/sm，nm=生长季月数），
与 build_dual.py 的 pos_in_season 横轴严格对齐；month 字段是直接标注的
典型月份（跨年作物已按日历年换算），供图例显示。

物候月份依据（典型年份，实际随品种/气候波动）：
- 大豆：巴西9月中播种、10-11月播种高峰、12月开花灌浆、1-2月收割；
        阿根廷10-12月播种、1-3月生长、3-5月收割；
        美国4月底-6月播种、7-8月开花灌浆、9-11月收割。
        (来源：Safras/大地期货、USDA/申万期货、上海农业农村委)
- 菜籽：加拿大春菜籽5-6月播种、8-10月收获；欧洲冬菜籽8-9月播种、次年6-8月收获；
        乌克兰冬菜籽9-10月播种、次年7-8月收获；俄罗斯春菜籽4-5月播种、8-9月收获；
        澳洲菜籽5-6月播种、10-11月收获。
        (来源：中国植物油行业协会、加拿大油菜理事会、江苏粮食物资储备局)
- 葵籽：俄乌/哈萨克4-5月播种、9-11月收获；阿根廷9-11月播种、次年2-4月收获。
        (来源：网易财经葵花籽产业报告)
- 棕榈：热带全年挂果采收，无明显季节分期。
"""

# 阶段显示元数据：key -> (中文名, 颜色, 是否关键期)
PHASE_META = {
    "sow":     ("播种",   "#93c5fd", False),
    "emerge":  ("出苗",   "#86efac", False),
    "flower":  ("开花",   "#fcd34d", True),   # 开花=需水关键期
    "fill":    ("灌浆",   "#fb923c", True),   # 灌浆=需水关键期
    "harvest": ("收割",   "#c4b5fd", False),
    "annual":  ("全年",   "#a5b4fc", False),
}

# 每个国家级序列的物候阶段：(阶段key, 起始pos, 结束pos, 月份标注)
# pos 区间覆盖 0..nm；绘制时按 nm 截断。
PHENOLOGY = {
    # ---- 大豆 ----
    "br_soy": [("sow",0,1.3,"9-10月"),("emerge",1.3,2.3,"10-11月"),
               ("flower",2.3,3.3,"11-12月"),("fill",3.3,4.3,"12-1月"),
               ("harvest",4.3,5,"1-2月")],
    "arg_soy":[("sow",0,1.5,"10-11月"),("emerge",1.5,2.5,"11-12月"),
               ("flower",2.5,3.7,"12-1月"),("fill",3.7,4.8,"1-2月"),
               ("harvest",4.8,6,"3-5月")],
    "us_soy": [("sow",0,1.3,"4-5月"),("emerge",1.3,2.3,"5-6月"),
               ("flower",2.3,3.7,"6-7月"),("fill",3.7,5,"7-8月"),
               ("harvest",5,6,"9-10月")],
    # ---- 棕榈油（热带全年）----
    "id_palm": [("annual",0,12,"全年")],
    "my_palm": [("annual",0,12,"全年")],
    # ---- 菜籽 ----
    "ca_canola":[("sow",0,1,"5月"),("emerge",1,2,"6月"),
                 ("flower",2,3.3,"7-8月"),("fill",3.3,4.5,"8-9月"),
                 ("harvest",4.5,6,"9-10月")],
    "eu_canola":[("sow",0,1,"9月"),("emerge",1,5.5,"10-3月"),
                 ("flower",5.5,7,"3-4月"),("fill",7,8.5,"4-6月"),
                 ("harvest",8.5,10,"6-8月")],
    "ru_canola":[("sow",0,1,"4-5月"),("emerge",1,2,"5-6月"),
                 ("flower",2,3.5,"6-7月"),("fill",3.5,4.8,"7-8月"),
                 ("harvest",4.8,6,"8-9月")],
    "ua_canola":[("sow",0,1,"9-10月"),("emerge",1,5.5,"10-3月"),
                 ("flower",5.5,7,"3-4月"),("fill",7,9,"4-6月"),
                 ("harvest",9,10,"7-8月")],
    "au_canola":[("sow",0,1,"5-6月"),("emerge",1,2,"6-7月"),
                 ("flower",2,3.5,"7-8月"),("fill",3.5,5.5,"8-10月"),
                 ("harvest",5.5,7,"10-11月")],
    # ---- 葵花籽 ----
    "ua_sun": [("sow",0,1,"4-5月"),("emerge",1,2,"5-6月"),
               ("flower",2,3.5,"6-7月"),("fill",3.5,5,"7-9月"),
               ("harvest",5,6,"9-11月")],
    "ru_sun": [("sow",0,1,"4-5月"),("emerge",1,2,"5-6月"),
               ("flower",2,3.5,"6-7月"),("fill",3.5,5,"7-9月"),
               ("harvest",5,6,"9-11月")],
    "kz_sun": [("sow",0,1,"4-5月"),("emerge",1,2,"5-6月"),
               ("flower",2,3.5,"6-7月"),("fill",3.5,5,"7-9月"),
               ("harvest",5,6,"9-11月")],
    "arg_sun":[("sow",0,1,"11-12月"),("emerge",1,2,"12-1月"),
               ("flower",2,3.5,"1-2月"),("fill",3.5,5,"2-4月"),
               ("harvest",5,6,"2-4月")],
}

# 地区级国家名 -> 国家级 key（地区与所属国家同作物同物候）
REGION_TO_COUNTRY_KEY = {
    "巴西大豆": "br_soy", "阿根廷大豆": "arg_soy", "美国大豆": "us_soy",
    "印尼棕榈油": "id_palm", "马来棕榈油": "my_palm",
    "加拿大菜籽": "ca_canola", "欧洲菜籽": "eu_canola", "俄罗斯菜籽": "ru_canola",
    "乌克兰菜籽": "ua_canola", "澳大利亚菜籽": "au_canola",
    "乌克兰葵籽": "ua_sun", "俄罗斯葵籽": "ru_sun",
    "阿根廷葵籽": "arg_sun", "哈萨克斯坦葵籽": "kz_sun",
}


def get_phases(country_key):
    """返回该序列的物候阶段列表；未知返回空列表。"""
    return PHENOLOGY.get(country_key, [])


def phase_legend(country_key):
    """生成物候图例 HTML（色块 + 阶段名 + 月份），关键期加标记。"""
    phases = get_phases(country_key)
    if not phases:
        return ""
    items = []
    for pkey, _s, _e, month in phases:
        name, color, critical = PHASE_META[pkey]
        star = " ★" if critical else ""
        items.append(f'<span class="ph-item" title="典型月份：{month}">'
                     f'<i style="background:{color}"></i>{name}{star}<em>{month}</em></span>')
    return '<div class="ph-lg">' + "".join(items) + '</div>'
