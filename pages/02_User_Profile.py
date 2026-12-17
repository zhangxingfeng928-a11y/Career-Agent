import streamlit as st
import json

from moudles.agent import (
    generate_career_report,
    match_job_requirements,
    parse_job_requirements,
)


st.set_page_config(page_title="用户画像生成器", page_icon="👤", layout="centered")


def build_profile(name, current_role, target_role, skills, experience, goals):
    return {
        "姓名": name.strip(),
        "当前身份": current_role.strip() or "暂未填写",
        "目标岗位": target_role.strip(),
        "核心技能": skills.strip() or "待补充",
        "经历概览": experience.strip() or "待补充",
        "职业目标": goals.strip() or "待补充",
    }


def render_profile(profile):
    st.subheader("用户画像")
    left, right = st.columns(2)
    left.metric("姓名", profile["姓名"])
    right.metric("目标岗位", profile["目标岗位"])
    st.markdown(f"**当前身份**：{profile['当前身份']}")
    st.markdown(f"**核心技能**：{profile['核心技能']}")
    st.markdown(f"**经历概览**：{profile['经历概览']}")
    st.markdown(f"**职业目标**：{profile['职业目标']}")


def render_report(report):
    source = "模型生成" if report.get("source") == "llm" else "本地降级结果"
    st.caption(f"报告来源：{source}")
    st.subheader("格式化用户画像")
    st.markdown(report["profile"])
    st.subheader("后续发展建议")
    st.markdown(report["development_advice"])
    st.subheader("学习路线建议")
    st.markdown(report["learning_roadmap"])


def render_job_match(result):
    st.subheader(f"岗位需求匹配：{result['岗位名称']}")
    st.metric("技能匹配率", f"{result['匹配率']}%", f"{result['匹配数量']}/{result['技能总数']} 项符合")
    st.table(result["技能明细"])


if not st.session_state.get("llm_config", {}).get("configured"):
    st.warning("请先完成 LLM 配置。")
    if st.button("前往配置", type="primary"):
        st.switch_page("config.py")
    st.stop()

st.title("用户画像生成器")
st.caption("填写基本信息，快速生成一份结构化职业画像。")

with st.form("profile_form"):
    name = st.text_input("姓名 *")
    current_role = st.text_input("当前职位或身份")
    target_role = st.text_input("目标岗位 *")
    skills = st.text_area(
        "核心技能",
        help="为参与等级匹配的技能注明水平，例如：Python: 熟练，SQL: 掌握。",
    )
    experience = st.text_area("工作经历 / 教育经历")
    goals = st.text_area("个人目标")
    job_requirements = st.text_area(
        "岗位需求（JSON）",
        value=json.dumps({
            "岗位名称": "Python开发工程师",
            "技能要求": {
                "Python": "熟练",
                "SQL": "掌握",
                "数据结构与算法": "掌握",
                "Django": "了解",
                "Git": "掌握",
            },
        }, ensure_ascii=False, indent=2),
        height=220,
        help="技能等级只支持：了解、掌握、熟练。",
    )
    submitted = st.form_submit_button("生成用户画像", type="primary", use_container_width=True)

if submitted:
    if not name.strip() or not target_role.strip():
        st.error("请至少填写“姓名”和“目标岗位”。")
    else:
        try:
            requirements = parse_job_requirements(job_requirements)
        except ValueError as exc:
            st.error(str(exc))
        else:
            profile = build_profile(
                name, current_role, target_role, skills, experience, goals
            )
            st.session_state.profile = profile
            st.session_state.job_match = match_job_requirements(profile, requirements)
            with st.spinner("正在生成职业发展报告..."):
                st.session_state.report = generate_career_report(
                    profile, st.session_state.get("llm_config", {})
                )
            if st.session_state.report.get("source") == "fallback":
                error_detail = st.session_state.report.get("error", "未提供具体错误信息")
                st.warning(
                    f"模型调用失败，已使用本地规则生成报告。具体原因：{error_detail}"
                )
            )

if "profile" in st.session_state:
    st.divider()
    render_profile(st.session_state.profile)

if "report" in st.session_state:
    st.divider()
    render_report(st.session_state.report)

if "job_match" in st.session_state:
    st.divider()
    render_job_match(st.session_state.job_match)
