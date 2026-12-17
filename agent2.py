import json
import re

REPORT_FIELDS = ("profile", "development_advice", "learning_roadmap")
PROFICIENCY_LEVELS = {"了解": 1, "掌握": 2, "熟练": 3}


def parse_job_requirements(raw_requirements):
    """Parse and validate a role name and its required skill levels."""
    try:
        requirements = json.loads(raw_requirements)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("岗位需求必须是合法 JSON。") from exc

    if not isinstance(requirements, dict):
        raise ValueError("岗位需求 JSON 顶层必须是对象。")
    role = requirements.get("岗位名称")
    skills = requirements.get("技能要求")
    if not isinstance(role, str) or not role.strip():
        raise ValueError("岗位需求必须填写非空的‘岗位名称’。")
    if not isinstance(skills, dict) or not skills:
        raise ValueError("‘技能要求’必须是至少包含一项技能的对象。")

    normalized = {}
    for skill, level in skills.items():#利用items提取键值对
        if not isinstance(skill, str) or not skill.strip():
            raise ValueError("技能名称必须是非空文本。")
        if not isinstance(level, str) or level not in PROFICIENCY_LEVELS:
            raise ValueError(f"技能‘{skill}’的要求等级须为：了解、掌握或熟练。")
        normalized[skill.strip()] = level
    return {"岗位名称": role.strip(), "技能要求": normalized}


def match_job_requirements(profile, requirements):
    """Compare listed user skills with role requirements using self-reported levels."""
    user_skills = profile.get("核心技能", "")#后面一个参数为默认值
    if isinstance(user_skills, str):
        user_skills = dict(re.findall(r"([^,，;；\n:：]+)\s*[:：]\s*(了解|掌握|熟练)", user_skills))
    elif not isinstance(user_skills, dict):
        user_skills = {}

    user_skills = {str(name).strip().casefold(): level for name, level in user_skills.items()}
    results = []
    met = 0
    for skill, required_level in requirements["技能要求"].items():
        user_level = user_skills.get(skill.casefold())
        meets = user_level in PROFICIENCY_LEVELS and PROFICIENCY_LEVELS[user_level] >= PROFICIENCY_LEVELS[required_level]
        met += int(meets)
        results.append({
            "技能": skill,
            "岗位要求": required_level,
            "当前水平": user_level or "未填写",
            "匹配": "符合" if meets else "待提升",
        })
    total = len(results)
    return {
        "岗位名称": requirements["岗位名称"],
        "匹配数量": met,
        "技能总数": total,
        "匹配率": round(met / total * 100),
        "技能明细": results,
    }


def build_prompt(profile):
    return f"""
请根据以下用户资料，生成职业发展报告。

用户资料：
{json.dumps(profile, ensure_ascii=False, indent=2)}

只返回合法 JSON，不要返回 Markdown、代码块或其他解释文字。
JSON 必须包含以下三个字符串字段：
profile：格式化后的用户画像；
development_advice：结合目标岗位给出的后续发展建议；
learning_roadmap：按短期、中期、长期组织的学习路线建议。
请使用中文，内容具体、务实，并结合用户已有技能和经历。
""".strip()


def create_client(llm_config):
    from openai import OpenAI

    base_url = (llm_config.get("base_url") or "").strip().rstrip("/")
    if not base_url:
        raise ValueError("请先填写 Base URL。")
    return OpenAI(api_key=llm_config.get("api_key") or "", base_url=base_url)


def parse_report_response(content):
    try:
        report = json.loads(content)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("模型返回的内容不是合法 JSON。") from exc

    if not isinstance(report, dict) or any(
        not isinstance(report.get(field), str) or not report[field].strip()
        for field in REPORT_FIELDS
    ):
        raise ValueError("模型返回的 JSON 缺少必要字段。")

    return {field: report[field].strip() for field in REPORT_FIELDS}


def build_fallback_report(profile):
    target_role = profile.get("目标岗位", "目标岗位")
    skills = profile.get("核心技能", "待补充")
    experience = profile.get("经历概览", "待补充")
    return {
        "profile": (
            f"{profile.get('姓名', '用户')}当前身份为{profile.get('当前身份', '暂未填写')}，"
            f"目标方向是{target_role}。核心技能：{skills}。经历概览：{experience}。"
        ),
        "development_advice": (
            f"围绕{target_role}补齐岗位核心能力，优先把已有技能转化为可展示的项目成果；"
            "通过作品集、项目复盘和面试演练持续验证能力，并根据岗位要求定期调整重点。"
        ),
        "learning_roadmap": (
            "短期：梳理岗位要求，补齐基础知识并完成一个可运行的小项目。\n"
            "中期：完成一个接近真实业务的完整项目，补充测试、部署和文档。\n"
            "长期：形成稳定的技术方向，积累可量化成果，并持续关注行业实践。"
        ),
    }


def generate_career_report(profile, llm_config):
    if not llm_config.get("configured"):
        fallback = build_fallback_report(profile)
        fallback["source"] = "fallback"
        return fallback

    try:
        client = create_client(llm_config)
        response = client.chat.completions.create(
            model=(llm_config.get("model") or "").strip(),
            messages=[
                {"role": "system", "content": "你是一名专业、务实的职业发展顾问。"},
                {"role": "user", "content": build_prompt(profile)},
            ],
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content
        report = parse_report_response(content)
        report["source"] = "llm"
        return report
    except Exception as exc:
        fallback = build_fallback_report(profile)
        fallback["source"] = "fallback"
        fallback["error"] = f"{type(exc).__name__}: {exc}"
        return fallback
