#!/usr/bin/env python3
"""
HubSpot Custom Properties Setup Script
=======================================
创建或更新 Company 对象的自定义属性：
  - company_size (单选)
  - industry (单选)
  - industry_vertical (单选)
"""

import os
import json
import requests

HUBSPOT_ACCESS_TOKEN = os.environ.get("HUBSPOT_ACCESS_TOKEN", "")
HUBSPOT_API_BASE = "https://api.hubapi.com"

def hubspot_headers():
    return {
        "Authorization": f"Bearer {HUBSPOT_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }

def get_property(prop_name):
    """检查属性是否存在"""
    url = f"{HUBSPOT_API_BASE}/crm/v3/properties/companies/{prop_name}"
    resp = requests.get(url, headers=hubspot_headers(), timeout=30)
    if resp.status_code == 200:
        return resp.json()
    return None

def create_property(prop_name, label, description, options):
    """创建新属性"""
    url = f"{HUBSPOT_API_BASE}/crm/v3/properties/companies"
    payload = {
        "name": prop_name,
        "label": label,
        "description": description,
        "type": "enumeration",
        "fieldType": "select",
        "groupName": "companyinformation",
        "options": [
            {"label": opt, "value": opt, "displayOrder": idx}
            for idx, opt in enumerate(options)
        ],
    }
    print(f"  [创建] POST {url}")
    print(f"  [创建] 属性名: {prop_name}, 选项数: {len(options)}")
    resp = requests.post(url, headers=hubspot_headers(), json=payload, timeout=30)
    print(f"  [创建] 状态码: {resp.status_code}")
    try:
        data = resp.json()
        print(f"  [创建] 响应: {json.dumps(data, ensure_ascii=False, indent=2)[:500]}")
    except Exception:
        print(f"  [创建] 响应(非JSON): {resp.text[:300]}")
    resp.raise_for_status()
    return data

def update_property(prop_name, label, description, options):
    """更新已有属性"""
    url = f"{HUBSPOT_API_BASE}/crm/v3/properties/companies/{prop_name}"
    payload = {
        "label": label,
        "description": description,
        "options": [
            {"label": opt, "value": opt, "displayOrder": idx}
            for idx, opt in enumerate(options)
        ],
    }
    print(f"  [更新] PATCH {url}")
    print(f"  [更新] 属性名: {prop_name}, 选项数: {len(options)}")
    resp = requests.patch(url, headers=hubspot_headers(), json=payload, timeout=30)
    print(f"  [更新] 状态码: {resp.status_code}")
    try:
        data = resp.json()
        print(f"  [更新] 响应: {json.dumps(data, ensure_ascii=False, indent=2)[:500]}")
    except Exception:
        print(f"  [更新] 响应(非JSON): {resp.text[:300]}")
    resp.raise_for_status()
    return data

def upsert_property(prop_name, label, description, options):
    """创建或更新属性"""
    existing = get_property(prop_name)
    if existing:
        print(f"\n属性 '{prop_name}' 已存在，执行更新...")
        return update_property(prop_name, label, description, options)
    else:
        print(f"\n属性 '{prop_name}' 不存在，执行创建...")
        return create_property(prop_name, label, description, options)


# =====================================================================
# 属性定义
# =====================================================================

COMPANY_SIZE_OPTIONS = [
    "1-10",
    "51-200",
    "201-500",
    "1,000-5,000",
    "5001-10000",
    "10001+",
]

INDUSTRY_OPTIONS = [
    "Accounting",
    "Airlines/Aviation",
    "Alternative Dispute Resolution",
    "Alternative Medicine",
    "Animation",
    "Apparel & Fashion",
    "Architecture & Planning",
    "Arts and Crafts",
    "Automotive",
    "Aviation & Aerospace",
    "Banking",
    "Biotechnology",
    "Broadcast Media",
    "Building Materials",
    "Business Supplies and Equipment",
    "Capital Markets",
    "Chemicals",
    "Civic & Social Organization",
    "Civil Engineering",
    "Commercial Real Estate",
    "Computer & Network Security",
    "Computer Games",
    "Computer Hardware",
    "Computer Networking",
    "Computer Software",
    "Construction",
    "Consumer Electronics",
    "Consumer Goods",
    "Consumer Services",
    "Cosmetics",
    "Dairy",
    "Defense & Space",
    "Design",
    "Education Management",
    "E-Learning",
    "Electrical/Electronic Manufacturing",
    "Entertainment",
    "Environmental Services",
    "Events Services",
    "Executive Office",
    "Facilities Services",
    "Farming",
    "Financial Services",
    "Fine Art",
    "Fishery",
    "Food & Beverages",
    "Food Production",
    "Fund-Raising",
    "Furniture",
    "Gambling & Casinos",
    "Glass, Ceramics & Concrete",
    "Government Administration",
    "Government Relations",
    "Graphic Design",
    "Health, Wellness and Fitness",
    "Higher Education",
    "Hospital & Health Care",
    "Hospitality",
    "Human Resources",
    "Import and Export",
    "Individual & Family Services",
    "Industrial Automation",
    "Information Services",
    "Information Technology and Services",
    "Insurance",
    "International Affairs",
    "International Trade and Development",
    "Investment Banking",
    "Investment Management",
    "Judiciary",
    "Law Enforcement",
    "Law Practice",
    "Legal Services",
    "Legislative Office",
    "Libraries",
    "Logistics and Supply Chain",
    "Luxury Goods & Jewelry",
    "Machinery",
    "Management Consulting",
    "Maritime",
    "Market Research",
    "Marketing and Advertising",
    "Mechanical or Industrial Engineering",
    "Media Production",
    "Medical Devices",
    "Medical Practice",
    "Mental Health Care",
    "Military",
    "Mining & Metals",
    "Motion Pictures and Film",
    "Museums and Institutions",
    "Music",
    "Nanotechnology",
    "Newspapers",
    "Non-Profit Organization Management",
    "Oil & Energy",
    "Online Media",
    "Outsourcing/Offshoring",
    "Package/Freight Delivery",
    "Packaging and Containers",
    "Paper & Forest Products",
    "Performing Arts",
    "Pharmaceuticals",
    "Philanthropy",
    "Photography",
    "Plastics",
    "Political Organization",
    "Primary/Secondary Education",
    "Printing",
    "Professional Training & Coaching",
    "Program Development",
    "Public Policy",
    "Public Relations and Communications",
    "Public Safety",
    "Publishing",
    "Railroad Manufacture",
    "Ranching",
    "Real Estate",
    "Recreational Facilities and Services",
    "Religious Institutions",
    "Renewables & Environment",
    "Research",
    "Restaurants",
    "Retail",
    "Semiconductors",
    "Shipbuilding",
    "Sporting Goods",
    "Sports",
    "Staffing and Recruiting",
    "Supermarkets",
    "Telecommunications",
    "Textiles",
    "Think Tanks",
    "Tobacco",
    "Translation and Localization",
    "Transportation/Trucking/Railroad",
    "Utilities",
    "Venture Capital & Private Equity",
    "Veterinary",
    "Warehousing",
    "Wholesale",
    "Wine and Spirits",
    "Wireless",
    "Writing and Editing",
]

INDUSTRY_VERTICAL_OPTIONS = [
    "Aero / Automotive / Transport",
    "Agriculture / Mining",
    "Business Support",
    "Consumer Goods",
    "Creation / Entertainment",
    "Education / Services",
    "Financial Services",
    "Government / Public Services",
    "Healthcare & Life Sciences",
    "Manufacturing/Industrial",
    "Services & Consulting",
    "Technology - Hardware",
    "Technology - Software / Internet",
]


# =====================================================================
# 主流程
# =====================================================================

if __name__ == "__main__":
    if not HUBSPOT_ACCESS_TOKEN:
        print("错误: 未设置 HUBSPOT_ACCESS_TOKEN 环境变量")
        sys.exit(1)

    print("=" * 60)
    print("HubSpot 自定义属性设置")
    print("=" * 60)

    # 1. Company Size
    upsert_property(
        prop_name="company_size",
        label="Company Size",
        description="公司员工规模（单选）",
        options=COMPANY_SIZE_OPTIONS,
    )

    # 2. Industry
    upsert_property(
        prop_name="industry",
        label="Industry",
        description="公司所属行业（单选）",
        options=INDUSTRY_OPTIONS,
    )

    # 3. Industry Vertical
    upsert_property(
        prop_name="industry_vertical",
        label="Industry Vertical",
        description="行业垂直领域（单选）",
        options=INDUSTRY_VERTICAL_OPTIONS,
    )

    print("\n" + "=" * 60)
    print("全部完成！")
    print("=" * 60)
