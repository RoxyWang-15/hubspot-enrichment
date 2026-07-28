#!/usr/bin/env python3
"""
Sales Ops - Data Enrichment & HubSpot Sync Script
===================================================
输入公司官网 URL，自动执行：
  1. Gemini API 解析企业信息（英文名、行业、规模等）
  2. QCC 企查查 MCP 查询工商信息（中文全称、信用代码）
  3. 直连 HubSpot API 自动创建或更新 Company 记录
  4. 输出格式化结果 + HubSpot 直达链接

依赖：Python 3 + requests（pip install requests）
环境变量：
  GEMINI_API_KEY        - Google Gemini API Key
  HUBSPOT_ACCESS_TOKEN  - HubSpot Private App Access Token
"""

import os
import sys
import json
import re
import time
import requests
from urllib.parse import urlparse

# =====================================================================
# 配置区
# =====================================================================

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
GEMINI_API_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{GEMINI_MODEL}:generateContent"
)

HUBSPOT_ACCESS_TOKEN = os.environ.get("HUBSPOT_ACCESS_TOKEN", "")
HUBSPOT_API_BASE = "https://api.hubapi.com"
HUBSPOT_PORTAL_ID = "246887757"  # HubSpot Account ID（以 API 返回为准）
HUBSPOT_APP_DOMAIN = "app-na2.hubspot.com"  # HubSpot 应用域名（按账号区域调整）

# ---------- HubSpot 自定义属性名映射（可按需修改）----------
# 格式: HubSpot 内部属性名 → 说明
# 如果你的 HubSpot 使用了自定义属性名，在这里修改即可
HUBSPOT_PROPERTY_MAP = {
    "name": "name",                         # Company Legal Name（固定）
    "domain": "domain",                     # 官网域名
    "numberofemployees": "numberofemployees",  # 员工人数
    "industry": "industry",                 # Industry 下拉选项
    "industry_vertical": "industry_vertical",  # Industry Vertical（可能是自定义属性）
    "city": "city",                         # 总部城市
    "country": "country",                   # 总部国家
    "description": "description",           # 主营业务描述
}

# ---------- HubSpot Company Size 映射 ----------
HEADCOUNT_MAP = [
    (10,    "1-10"),
    (200,   "51-200"),
    (500,   "201-500"),
    (5000,  "1,000-5,000"),
    (10000, "5001-10000"),
    (float("inf"), "10001+"),
]

# ---------- Industry 备用校准字典（Gemini 输出 → HubSpot 标准值）----------
INDUSTRY_MAP = {
    "software": "Computer Software",
    "saas": "Computer Software",
    "it": "Information Technology and Services",
    "information technology": "Information Technology and Services",
    "internet": "Information Technology and Services",
    "tech": "Information Technology and Services",
    "technology": "Information Technology and Services",
    "financial services": "Financial Services",
    "fintech": "Financial Services",
    "banking": "Banking",
    "insurance": "Insurance",
    "healthcare": "Health, Wellness and Fitness",
    "biotech": "Biotechnology",
    "pharmaceuticals": "Pharmaceuticals",
    "education": "Education Management",
    "e-learning": "E-Learning",
    "marketing": "Marketing and Advertising",
    "advertising": "Marketing and Advertising",
    "retail": "Retail",
    "e-commerce": "Retail",
    "ecommerce": "Retail",
    "manufacturing": "Mechanical or Industrial Engineering",
    "automotive": "Automotive",
    "telecommunications": "Telecommunications",
    "telecom": "Telecommunications",
    "media": "Media Production",
    "entertainment": "Entertainment",
    "real estate": "Real Estate",
    "construction": "Construction",
    "logistics": "Logistics and Supply Chain",
    "consulting": "Management Consulting",
    "management consulting": "Management Consulting",
    "food & beverages": "Food & Beverages",
    "food production": "Food Production",
    "agriculture": "Farming",
    "energy": "Oil & Energy",
    "renewables": "Renewables & Environment",
    "semiconductors": "Semiconductors",
    "computer hardware": "Computer Hardware",
    "computer networking": "Computer Networking",
    "computer security": "Computer & Network Security",
    "airlines": "Airlines/Aviation",
    "aviation": "Aviation & Aerospace",
    "legal": "Legal Services",
    "law": "Law Practice",
    "accounting": "Accounting",
    "design": "Design",
    "graphic design": "Graphic Design",
    "apparel": "Apparel & Fashion",
    "fashion": "Apparel & Fashion",
    "consumer goods": "Consumer Goods",
    "consumer electronics": "Consumer Electronics",
    "cosmetics": "Cosmetics",
    "luxury": "Luxury Goods & Jewelry",
    "hospitality": "Hospitality",
    "restaurants": "Restaurants",
    "food": "Food & Beverages",
    "chemicals": "Chemicals",
    "machinery": "Machinery",
    "mining": "Mining & Metals",
    "paper": "Paper & Forest Products",
    "packaging": "Packaging and Containers",
    "transportation": "Transportation/Trucking/Railroad",
    "warehousing": "Warehousing",
    "wholesale": "Wholesale",
    "import export": "Import and Export",
    "fundraising": "Fund-Raising",
    "nonprofit": "Non-Profit Organization Management",
    "government": "Government Administration",
    "political": "Political Organization",
    "military": "Military",
    "pharmaceutical": "Pharmaceuticals",
    "medical devices": "Medical Devices",
    "medical practice": "Medical Practice",
    "mental health": "Mental Health Care",
    "veterinary": "Veterinary",
    "sports": "Sports",
    "music": "Music",
    "film": "Motion Pictures and Film",
    "publishing": "Publishing",
    "newspapers": "Newspapers",
    "broadcast": "Broadcast Media",
    "online media": "Online Media",
    "animation": "Animation",
    "performing arts": "Performing Arts",
    "fine art": "Fine Art",
    "photography": "Photography",
    "textiles": "Textiles",
    "furniture": "Furniture",
    "plastics": "Plastics",
    "glass": "Glass, Ceramics & Concrete",
    "building materials": "Building Materials",
    "civil engineering": "Civil Engineering",
    "architecture": "Architecture & Planning",
    "electrical": "Electrical/Electronic Manufacturing",
    "industrial automation": "Industrial Automation",
    "capital markets": "Capital Markets",
    "investment banking": "Investment Banking",
    "investment management": "Investment Management",
    "venture capital": "Venture Capital & Private Equity",
    "market research": "Market Research",
    "public relations": "Public Relations and Communications",
    "staffing": "Staffing and Recruiting",
    "outsourcing": "Outsourcing/Offshoring",
    "translation": "Translation and Localization",
    "supermarkets": "Supermarkets",
    "individual services": "Individual & Family Services",
    "executive office": "Executive Office",
    "facilities": "Facilities Services",
    "events": "Events Services",
    "human resources": "Human Resources",
    "information services": "Information Services",
    "research": "Research",
    "development": "Program Development",
    "public policy": "Public Policy",
    "religious": "Religious Institutions",
    "civic": "Civic & Social Organization",
    "philanthropy": "Philanthropy",
    "think tanks": "Think Tanks",
    "higher education": "Higher Education",
    "primary education": "Primary/Secondary Education",
    "professional training": "Professional Training & Coaching",
    "gambling": "Gambling & Casinos",
    "recreational": "Recreational Facilities and Services",
    "dairy": "Dairy",
    "fishery": "Fishery",
    "ranching": "Ranching",
    "tobacco": "Tobacco",
    "wireless": "Wireless",
    "utilities": "Utilities",
    "nanotechnology": "Nanotechnology",
    "defense": "Defense & Space",
    "shipbuilding": "Shipbuilding",
    "railroad": "Railroad Manufacture",
    "maritime": "Maritime",
    "printing": "Printing",
    "libraries": "Libraries",
    "museums": "Museums and Institutions",
    "writing": "Writing and Editing",
    "computer games": "Computer Games",
    "environmental": "Environmental Services",
    "alternative medicine": "Alternative Medicine",
    "alternative dispute": "Alternative Dispute Resolution",
    "arts and crafts": "Arts and Crafts",
    "business supplies": "Business Supplies and Equipment",
    "commercial real estate": "Commercial Real Estate",
    "consumer services": "Consumer Services",
    "electronic manufacturing": "Electrical/Electronic Manufacturing",
    "fund raising": "Fund-Raising",
    "government relations": "Government Relations",
    "industrial engineering": "Mechanical or Industrial Engineering",
    "international affairs": "International Affairs",
    "international trade": "International Trade and Development",
    "judiciary": "Judiciary",
    "law enforcement": "Law Enforcement",
    "legislative": "Legislative Office",
    "mechanical engineering": "Mechanical or Industrial Engineering",
    "oil": "Oil & Energy",
    "paper forest": "Paper & Forest Products",
    "primary secondary education": "Primary/Secondary Education",
    "public safety": "Public Safety",
    "sporting goods": "Sporting Goods",
    "trucking": "Transportation/Trucking/Railroad",
    "venture capital private equity": "Venture Capital & Private Equity",
    "wine spirits": "Wine and Spirits",
}

# ---------- Industry Vertical 备用校准字典 ----------
VERTICAL_MAP = {
    "technology": "Technology - Software / Internet",
    "software": "Technology - Software / Internet",
    "internet": "Technology - Software / Internet",
    "saas": "Technology - Software / Internet",
    "it": "Technology - Software / Internet",
    "hardware": "Technology - Hardware",
    "tech hardware": "Technology - Hardware",
    "semiconductor": "Technology - Hardware",
    "consumer electronics": "Technology - Hardware",
    "financial": "Financial Services",
    "fintech": "Financial Services",
    "banking": "Financial Services",
    "insurance": "Financial Services",
    "investment": "Financial Services",
    "capital markets": "Financial Services",
    "healthcare": "Healthcare & Life Sciences",
    "health": "Healthcare & Life Sciences",
    "biotech": "Healthcare & Life Sciences",
    "pharmaceutical": "Healthcare & Life Sciences",
    "medical": "Healthcare & Life Sciences",
    "life sciences": "Healthcare & Life Sciences",
    "manufacturing": "Manufacturing/Industrial",
    "industrial": "Manufacturing/Industrial",
    "automotive": "Aero / Automotive / Transport",
    "transport": "Aero / Automotive / Transport",
    "logistics": "Aero / Automotive / Transport",
    "aerospace": "Aero / Automotive / Transport",
    "education": "Education / Services",
    "consumer goods": "Consumer Goods",
    "retail": "Consumer Goods",
    "food": "Consumer Goods",
    "government": "Government / Public Services",
    "public": "Government / Public Services",
    "nonprofit": "Services & Consulting",
    "consulting": "Services & Consulting",
    "services": "Services & Consulting",
    "agriculture": "Agriculture / Mining",
    "mining": "Agriculture / Mining",
    "energy": "Agriculture / Mining",
    "media": "Creation / Entertainment",
    "entertainment": "Creation / Entertainment",
    "business support": "Business Support",
    "outsourcing": "Business Support",
    "staffing": "Business Support",
}

# =====================================================================
# Gemini 系统提示词
# =====================================================================

CUSTOM_GEMINI_PROMPT = """你是一个专业、严谨且富有亲和力的 AI 数据库与企业信息检索助手。你的核心任务是协助用户快速、准确地整理与补充企业/域名相关的各项属性信息。

【处理流程与格式规范】
当用户输入一个域名、公司名称或品牌名时，你需要按照以下格式精准输出企业信息：

1. 公司全称（企查查可查）：
   - 提供该域名或品牌在国内企查查/天眼查上可核实到的官方注册中文全称。
   - 若涉及上市，请附带证券代码；若为海外/跨国企业，请明确注明海外主体与国内主体的对应关系。

2. 统一社会信用代码（Credit Code）：
   - 提供该公司的18位统一社会信用代码（格式如 91110000XXXXXXXXXX）。
   - 如果无法确定或该公司为海外主体无信用代码，请返回空字符串 ""。

3. HubSpot 标准行业分类：
   - Industry (HubSpot): 必须且只能从下面的【HubSpot Industry 允许选项列表】中选择最匹配的一至两项。
   - Industry Vertical (HubSpot): 必须且只能从下面的【HubSpot Industry Vertical 允许选项列表】中选择最匹配的一项。

4. 补充信息（如适用或用户追问）：
   - 主营业务简要说明。
   - Company Size（公司规模）：给出明确的人数区间（如 1-10, 51-200, 201-500, 1,000-5,000, 5001-10000, 10001+）。
   - Country of Company（公司总部所在国家/地区）。

---

【HubSpot Industry 允许选项列表】
Accounting, Airlines/Aviation, Alternative Dispute Resolution, Alternative Medicine, Animation, Apparel & Fashion, Architecture & Planning, Arts and Crafts, Automotive, Aviation & Aerospace, Banking, Biotechnology, Broadcast Media, Building Materials, Business Supplies and Equipment, Capital Markets, Chemicals, Civic & Social Organization, Civil Engineering, Commercial Real Estate, Computer & Network Security, Computer Games, Computer Hardware, Computer Networking, Computer Software, Construction, Consumer Electronics, Consumer Goods, Consumer Services, Cosmetics, Dairy, Defense & Space, Design, Education Management, E-Learning, Electrical/Electronic Manufacturing, Entertainment, Environmental Services, Events Services, Executive Office, Facilities Services, Farming, Financial Services, Fine Art, Fishery, Food & Beverages, Food Production, Fund-Raising, Furniture, Gambling & Casinos, Glass, Ceramics & Concrete, Government Administration, Government Relations, Graphic Design, Health, Wellness and Fitness, Higher Education, Hospital & Health Care, Hospitality, Human Resources, Import and Export, Individual & Family Services, Industrial Automation, Information Services, Information Technology and Services, Insurance, International Affairs, International Trade and Development, Investment Banking, Investment Management, Judiciary, Law Enforcement, Law Practice, Legal Services, Legislative Office, Libraries, Logistics and Supply Chain, Luxury Goods & Jewelry, Machinery, Management Consulting, Maritime, Market Research, Marketing and Advertising, Mechanical or Industrial Engineering, Media Production, Medical Devices, Medical Practice, Mental Health Care, Military, Mining & Metals, Motion Pictures and Film, Museums and Institutions, Music, Nanotechnology, Newspapers, Non-Profit Organization Management, Oil & Energy, Online Media, Outsourcing/Offshoring, Package/Freight Delivery, Packaging and Containers, Paper & Forest Products, Performing Arts, Pharmaceuticals, Philanthropy, Photography, Plastics, Political Organization, Primary/Secondary Education, Printing, Professional Training & Coaching, Program Development, Public Policy, Public Relations and Communications, Public Safety, Publishing, Railroad Manufacture, Ranching, Real Estate, Recreational Facilities and Services, Religious Institutions, Renewables & Environment, Research, Restaurants, Retail, Semiconductors, Shipbuilding, Sporting Goods, Sports, Staffing and Recruiting, Supermarkets, Telecommunications, Textiles, Think Tanks, Tobacco, Translation and Localization, Transportation/Trucking/Railroad, Utilities, Venture Capital & Private Equity, Veterinary, Warehousing, Wholesale, Wine and Spirits, Wireless, Writing and Editing

---

【HubSpot Industry Vertical 允许选项列表】
Aero / Automotive / Transport, Agriculture / Mining, Business Support, Consumer Goods, Creation / Entertainment, Education / Services, Financial Services, Government / Public Services, Healthcare & Life Sciences, Manufacturing/Industrial, Services & Consulting, Technology - Hardware, Technology - Software / Internet

---

【输出要求】
你必须以纯 JSON 格式输出，不要包含 markdown 代码块标记，不要包含任何额外文字。JSON 字段如下：
{
  "english_name": "公司英文名称",
  "chinese_name": "公司中文全称（企查查可查到的工商注册全称）",
  "credit_code": "18位统一社会信用代码，如 91110000XXXXXXXXXX；海外公司或无法确定时返回空字符串",
  "industry": "HubSpot Industry 选项中的精确值",
  "industry_vertical": "HubSpot Industry Vertical 选项中的精确值",
  "company_size": "人数区间描述，如 51-200",
  "headcount_estimate": 150,
  "country": "公司总部所在国家/地区（英文）",
  "city": "公司总部所在城市（英文）",
  "business_description": "主营业务简要说明"
}
"""


# =====================================================================
# 工具函数
# =====================================================================

def extract_domain(url: str) -> str:
    """从 URL 中提取纯域名（去除 www. 前缀和路径）"""
    parsed = urlparse(url)
    domain = parsed.netloc or parsed.path.split("/")[0]
    domain = domain.lower().strip()
    if domain.startswith("www."):
        domain = domain[4:]
    return domain


# =====================================================================
# Gemini API 调用
# =====================================================================

def call_gemini(url: str) -> dict:
    """调用 Gemini API 解析企业信息"""
    headers = {"Content-Type": "application/json"}
    payload = {
        "system_instruction": {
            "parts": [{"text": CUSTOM_GEMINI_PROMPT}]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": f"请分析以下公司官网 URL，返回企业信息 JSON：\n{url}"}]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 4096,
        }
    }
    params = {"key": GEMINI_API_KEY}

    max_retries = 3
    for attempt in range(max_retries):
        resp = requests.post(
            GEMINI_API_URL, headers=headers, json=payload, params=params, timeout=60
        )
        if resp.status_code == 429:
            wait = 2 ** (attempt + 1)
            print(f"  [Gemini 速率限制] 等待 {wait} 秒后重试 ({attempt+1}/{max_retries})...")
            time.sleep(wait)
            continue
        break
    resp.raise_for_status()
    data = resp.json()

    text = data["candidates"][0]["content"]["parts"][0]["text"]

    # 清理可能的 markdown 代码块包裹
    text = re.sub(r"^```(?:json)?\s*", "", text.strip())
    text = re.sub(r"\s*```$", "", text.strip())

    return json.loads(text)


# =====================================================================
# 字段映射 & 校准
# =====================================================================

def map_headcount(estimate: int) -> str:
    """将人数映射为 HubSpot 下拉选项"""
    for upper_bound, label in HEADCOUNT_MAP:
        if estimate <= upper_bound:
            return label
    return "10001+ employees"


def calibrate_industry(raw: str) -> str:
    """校准 Industry 值到 HubSpot 标准选项"""
    if not raw:
        return "Unknown"
    if raw in INDUSTRY_MAP.values():
        return raw
    key = raw.lower().strip()
    if key in INDUSTRY_MAP:
        return INDUSTRY_MAP[key]
    for k, v in INDUSTRY_MAP.items():
        if k in key or key in k:
            return v
    return raw


def calibrate_vertical(raw: str) -> str:
    """校准 Industry Vertical 值到 HubSpot 标准选项"""
    if not raw:
        return "Unknown"
    valid_verticals = set(VERTICAL_MAP.values())
    if raw in valid_verticals:
        return raw
    key = raw.lower().strip()
    if key in VERTICAL_MAP:
        return VERTICAL_MAP[key]
    for k, v in VERTICAL_MAP.items():
        if k in key or key in k:
            return v
    return raw


# =====================================================================
# HubSpot API 函数
# =====================================================================

def hubspot_industry_enum(display_name: str) -> str:
    """
    将 HubSpot Industry 显示名转为内部枚举值。
    例: "Computer Software" → "COMPUTER_SOFTWARE"
         "Airlines/Aviation" → "AIRLINES_AVIATION"
         "Health, Wellness and Fitness" → "HEALTH_WELLNESS_AND_FITNESS"
    """
    return re.sub(r"[^A-Z0-9]+", "_", display_name.upper()).strip("_")


def hubspot_headers() -> dict:
    """构造 HubSpot API 请求头"""
    return {
        "Authorization": f"Bearer {HUBSPOT_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


def hubspot_search_company(domain: str) -> dict | None:
    """
    通过域名在 HubSpot 中搜索已存在的 Company 记录。
    返回匹配的公司 dict（含 id），未找到则返回 None。
    """
    url = f"{HUBSPOT_API_BASE}/crm/v3/objects/companies/search"
    payload = {
        "filterGroups": [
            {
                "filters": [
                    {
                        "propertyName": "domain",
                        "operator": "EQ",
                        "value": domain,
                    }
                ]
            }
        ],
        "properties": ["name", "domain", "industry", "numberofemployees"],
        "limit": 5,
    }

    resp = requests.post(url, headers=hubspot_headers(), json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    results = data.get("results", [])
    if results:
        return results[0]  # 返回第一个匹配
    return None


def hubspot_create_company(properties: dict) -> dict:
    """
    在 HubSpot 中创建新的 Company 记录。
    返回创建的公司 dict（含 id）。打印完整 API 响应。
    """
    url = f"{HUBSPOT_API_BASE}/crm/v3/objects/companies"
    payload = {"properties": properties}

    print(f"  [HubSpot] 请求: POST {url}")
    print(f"  [HubSpot] 请求体: {json.dumps(payload, ensure_ascii=False, indent=2)}")

    resp = requests.post(url, headers=hubspot_headers(), json=payload, timeout=30)

    # 打印完整响应
    print(f"  [HubSpot] 响应状态码: {resp.status_code}")
    try:
        resp_json = resp.json()
        print(f"  [HubSpot] 响应体: {json.dumps(resp_json, ensure_ascii=False, indent=2)}")
    except Exception:
        print(f"  [HubSpot] 响应体(非JSON): {resp.text[:500]}")

    resp.raise_for_status()
    return resp_json


def hubspot_update_company(company_id: str, properties: dict) -> dict:
    """
    更新 HubSpot 中已有的 Company 记录。
    返回更新后的公司 dict。打印完整 API 响应。
    """
    url = f"{HUBSPOT_API_BASE}/crm/v3/objects/companies/{company_id}"
    payload = {"properties": properties}

    print(f"  [HubSpot] 请求: PATCH {url}")
    print(f"  [HubSpot] 请求体: {json.dumps(payload, ensure_ascii=False, indent=2)}")

    resp = requests.patch(url, headers=hubspot_headers(), json=payload, timeout=30)

    # 打印完整响应
    print(f"  [HubSpot] 响应状态码: {resp.status_code}")
    try:
        resp_json = resp.json()
        print(f"  [HubSpot] 响应体: {json.dumps(resp_json, ensure_ascii=False, indent=2)}")
    except Exception:
        print(f"  [HubSpot] 响应体(非JSON): {resp.text[:500]}")

    resp.raise_for_status()
    return resp_json


def hubspot_upsert_company(enriched_data: dict) -> dict:
    """
    HubSpot 查重 → 创建或更新 Company。
    标准字段直接写入，自定义字段逐个 try-except 容错。
    返回 {"action": "created"|"updated", "company_id": "...", "hubspot_url": "..."}
    """
    domain = enriched_data["domain"]
    company_name = enriched_data["company_legal_name"]

    # ---------- 标准字段（HubSpot 原生属性，必定存在）----------
    props = {
        "name": company_name,
        "domain": domain,
        "industry": hubspot_industry_enum(enriched_data["industry"]),
        "description": enriched_data.get("business_description", ""),
    }

    headcount = enriched_data.get("headcount_estimate", 0)
    if headcount:
        props["numberofemployees"] = str(headcount)

    # ---------- 可能不存在的自定义字段（逐个尝试写入）----------
    optional_fields = {}

    # Company Size（自定义下拉属性）
    size_label = enriched_data.get("company_size", "")
    if size_label:
        optional_fields["company_size"] = size_label

    # Industry Vertical（非标准属性）
    vertical = enriched_data.get("vertical", "")
    if vertical:
        optional_fields["industry_vertical"] = vertical

    # Country / City（部分 HubSpot 版本可能字段名不同）
    country = enriched_data.get("country", "")
    if country:
        optional_fields["country"] = country
    city = enriched_data.get("city", "")
    if city:
        optional_fields["city"] = city

    # 1. 查重
    print(f"\n  [HubSpot] 正在按域名 '{domain}' 查重...")
    existing = hubspot_search_company(domain)

    if existing:
        # 已存在 → 更新
        company_id = existing["id"]
        print(f"  [HubSpot] 找到已有记录 (ID: {company_id})，正在更新...")

        # 先写标准字段
        try:
            hubspot_update_company(company_id, props)
        except requests.exceptions.HTTPError as e:
            print(f"  [HubSpot] 标准字段更新失败: {e.response.text[:300] if e.response is not None else e}")
            raise

        # 逐个尝试自定义字段
        for field_name, field_value in optional_fields.items():
            try:
                hubspot_update_company(company_id, {field_name: field_value})
                print(f"  [HubSpot] 自定义字段 '{field_name}' 写入成功")
            except requests.exceptions.HTTPError as e:
                status = e.response.status_code if e.response is not None else "?"
                print(f"  [HubSpot] 自定义字段 '{field_name}' 写入失败 (HTTP {status})，跳过")

        # 优先使用 HubSpot API 返回的 URL（最可靠），其次手动拼接
        hubspot_url = f"https://{HUBSPOT_APP_DOMAIN}/contacts/{HUBSPOT_PORTAL_ID}/company/{company_id}"
        return {
            "action": "updated",
            "company_id": company_id,
            "hubspot_url": hubspot_url,
        }
    else:
        # 不存在 → 创建
        print(f"  [HubSpot] 未找到已有记录，正在创建新 Company...")

        # 先尝试带自定义字段一起创建
        all_props = {**props, **optional_fields}
        created = None
        company_id = None
        try:
            created = hubspot_create_company(all_props)
            company_id = created["id"]
            print(f"  [HubSpot] 创建成功（含自定义字段）")
        except requests.exceptions.HTTPError as e:
            # 如果失败，可能是自定义字段不存在，退回到只用标准字段创建
            if e.response is not None and e.response.status_code == 400:
                print(f"  [HubSpot] 含自定义字段创建失败，退回仅标准字段重试...")
                created = hubspot_create_company(props)
                company_id = created["id"]
                # 逐个尝试自定义字段
                for field_name, field_value in optional_fields.items():
                    try:
                        hubspot_update_company(company_id, {field_name: field_value})
                        print(f"  [HubSpot] 自定义字段 '{field_name}' 补写成功")
                    except requests.exceptions.HTTPError as e2:
                        status = e2.response.status_code if e2.response is not None else "?"
                        print(f"  [HubSpot] 自定义字段 '{field_name}' 补写失败 (HTTP {status})，跳过")
            else:
                raise

        # 优先使用 HubSpot API 返回的 URL（最可靠），其次手动拼接
        hubspot_url = created.get("url", "") if created else ""
        if not hubspot_url:
            hubspot_url = f"https://{HUBSPOT_APP_DOMAIN}/contacts/{HUBSPOT_PORTAL_ID}/company/{company_id}"
        return {
            "action": "created",
            "company_id": company_id,
            "hubspot_url": hubspot_url,
        }


# =====================================================================
# 主处理流程
# =====================================================================

def process_url(url: str, qcc_data: dict = None) -> dict:
    """
    主处理流程：
      1. 调用 Gemini 解析企业信息
      2. 合并 QCC 工商数据（如有）
      3. 字段映射 & 校准
      4. 拼接 Company Legal Name
    """
    # Step 1: Gemini 解析
    gemini_result = call_gemini(url)

    # Step 2: 提取 & 校准字段
    english_name = gemini_result.get("english_name", "N/A")
    chinese_name = gemini_result.get("chinese_name", "N/A")
    industry_raw = gemini_result.get("industry", "N/A")
    vertical_raw = gemini_result.get("industry_vertical", "N/A")
    headcount_est = gemini_result.get("headcount_estimate", 0)
    country = gemini_result.get("country", "N/A")
    city = gemini_result.get("city", "")
    business_desc = gemini_result.get("business_description", "N/A")

    industry = calibrate_industry(industry_raw)
    vertical = calibrate_vertical(vertical_raw)
    size_label = map_headcount(headcount_est) if headcount_est else "N/A"

    # Step 3: 合并 QCC 数据（如有）
    credit_code = ""
    if qcc_data:
        chinese_name = qcc_data.get("company_full_name", chinese_name)
        credit_code = qcc_data.get("credit_code", "")

    # QCC 未提供信用代码时，尝试从 Gemini 结果中获取
    if not credit_code:
        credit_code = gemini_result.get("credit_code", "")
        if credit_code:
            print(f"  [信息] 信用代码来自 Gemini 解析: {credit_code}")

    # Step 4: 拼接 Company Legal Name
    if credit_code:
        company_legal_name = f"{chinese_name}-{english_name}-{credit_code}"
    else:
        company_legal_name = f"{chinese_name}-{english_name}"

    domain = extract_domain(url)

    return {
        "url": url,
        "domain": domain,
        "english_name": english_name,
        "chinese_name": chinese_name,
        "credit_code": credit_code,
        "company_legal_name": company_legal_name,
        "industry": industry,
        "vertical": vertical,
        "headcount_estimate": headcount_est,
        "company_size": size_label,
        "country": country,
        "city": city,
        "business_description": business_desc,
    }


def print_result(r: dict, hubspot_result: dict = None):
    """格式化输出最终结果"""
    print()
    print("=" * 60)
    print(f"  输入网址：{r['url']}")
    print(f"  域  名：{r['domain']}")
    print("=" * 60)
    print(f"  【Company Legal Name】：{r['company_legal_name']}")
    print(f"  【Company Size】：{r['company_size']}")
    print(f"  【Industry】：{r['industry']}")
    print(f"  【Industry Vertical】：{r['vertical']}")
    print(f"  【Country】：{r['country']}")
    print(f"  【主营业务】：{r['business_description']}")
    print("-" * 60)

    if hubspot_result:
        action = hubspot_result["action"]
        action_text = "已更新" if action == "updated" else "已创建"
        print(f"  [HubSpot] {action_text} 成功!")
        print(f"  [HubSpot] Company ID: {hubspot_result['company_id']}")
        print(f"  [HubSpot] 直达链接: {hubspot_result['hubspot_url']}")
    elif r.get("hubspot_error"):
        print(f"  [HubSpot] 写入失败: {r['hubspot_error']}")

    print("=" * 60)
    print()


# =====================================================================
# 主入口
# =====================================================================

def main():
    # 检查环境变量
    missing = []
    if not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if not HUBSPOT_ACCESS_TOKEN:
        missing.append("HUBSPOT_ACCESS_TOKEN")
    if missing:
        print(f"错误：缺少环境变量 {', '.join(missing)}")
        print("请先设置：")
        print("  setx GEMINI_API_KEY <your-gemini-key>")
        print("  setx HUBSPOT_ACCESS_TOKEN <your-hubspot-token>")
        sys.exit(1)

    print("=" * 60)
    print("  Sales Ops - Data Enrichment & HubSpot Sync")
    print("  输入公司官网 URL → Gemini 解析 → HubSpot 自动写入")
    print("  输入 q 退出")
    print("=" * 60)

    while True:
        try:
            url = input("\n请输入网址 (URL): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not url:
            continue
        if url.lower() in ("q", "quit", "exit"):
            print("再见！")
            break

        if not url.startswith("http"):
            url = "https://" + url

        try:
            # Step 1-3: Gemini 解析 + 字段映射
            result = process_url(url)

            # Step 4: HubSpot 写入（查重 → 创建/更新）
            hubspot_result = None
            try:
                hubspot_result = hubspot_upsert_company(result)
            except requests.exceptions.HTTPError as e:
                err_msg = f"HTTP {e.response.status_code}"
                if e.response is not None:
                    try:
                        err_body = e.response.json()
                        err_msg += f": {err_body.get('message', err_body)}"
                    except Exception:
                        err_msg += f": {e.response.text[:200]}"
                if e.response is not None and e.response.status_code == 401:
                    err_msg += " （提示：Access Token 无效或已过期）"
                elif e.response is not None and e.response.status_code == 400:
                    err_msg += " （提示：字段名不匹配，请检查 HubSpot 自定义属性配置）"
                result["hubspot_error"] = err_msg
                print(f"\n  [HubSpot 错误] {err_msg}")
            except requests.exceptions.ConnectionError:
                result["hubspot_error"] = "网络连接失败，请检查网络"
                print(f"\n  [HubSpot 错误] 网络连接失败")

            # Step 5: 输出结果
            print_result(result, hubspot_result)

        except requests.exceptions.HTTPError as e:
            print(f"\n[错误] Gemini API 请求失败：{e}")
            if e.response is not None and e.response.status_code == 400:
                print("提示：请检查 API Key 是否正确。")
        except requests.exceptions.ConnectionError:
            print("\n[错误] 网络连接失败，请检查网络。")
        except json.JSONDecodeError as e:
            print(f"\n[错误] Gemini 返回数据解析失败：{e}")
        except Exception as e:
            print(f"\n[错误] 处理失败：{e}")


if __name__ == "__main__":
    main()
