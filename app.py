import streamlit as st
import pandas as pd
import json
import os
from datetime import datetime

# ============ 配置 ============
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
SCHEDULE_FILE = os.path.join(DATA_DIR, "schedule.json")
RULES_FILE = os.path.join(DATA_DIR, "rules.json")

# 时段定义（名称、时间段、系统ID、在线时长小时）
TIME_SLOTS = [
    {"name": "早餐1", "time": "06:00-08:00", "slot_id": "6201737", "hours": 2},
    {"name": "早餐2", "time": "08:00-10:30", "slot_id": "6201738", "hours": 2.5},
    {"name": "午高峰", "time": "10:30-13:30", "slot_id": "6201739", "hours": 3},
    {"name": "下午茶1", "time": "13:30-15:30", "slot_id": "6201740", "hours": 2},
    {"name": "下午茶2", "time": "15:30-17:00", "slot_id": "6201741", "hours": 1.5},
    {"name": "晚高峰", "time": "17:00-20:00", "slot_id": "6201742", "hours": 3},
    {"name": "夜宵1", "time": "20:00-22:00", "slot_id": "6201743", "hours": 2},
    {"name": "夜宵2", "time": "22:00-24:00", "slot_id": "6201744", "hours": 2},
    {"name": "夜宵3", "time": "00:00-02:00", "slot_id": "6201745", "hours": 2},
    {"name": "夜宵4", "time": "02:00-04:00", "slot_id": "6201746", "hours": 2},
    {"name": "夜宵5", "time": "04:00-06:00", "slot_id": "6201747", "hours": 2},
]

SLOT_NAMES = [s["name"] for s in TIME_SLOTS]
SLOT_HOURS = {s["name"]: s["hours"] for s in TIME_SLOTS}

# 默认规则
DEFAULT_RULES = {
    "max_daily_hours": 11,
    "max_daily_slots": 6,
    "min_lunch_peak_coverage": 0.85,
    "min_dinner_peak_coverage": 0.85,
    "min_3slots_ratio": 0.85,
    "afternoon_tea_target": 0.7,
    "night_snack_target": 0.6,
}

# ============ 工具函数 ============
def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)

def load_json(filepath, default=None):
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    return default if default is not None else {}

def save_json(filepath, data):
    ensure_data_dir()
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_users():
    return load_json(USERS_FILE, {"admin": {"password": "admin123", "role": "admin", "team": ""}})

def save_users(users):
    save_json(USERS_FILE, users)

def load_schedule():
    return load_json(SCHEDULE_FILE, {})

def save_schedule(schedule):
    save_json(SCHEDULE_FILE, schedule)

def load_rules():
    return load_json(RULES_FILE, DEFAULT_RULES)

def save_rules(rules):
    save_json(RULES_FILE, rules)

def calc_daily_hours(slots_selected):
    return sum(SLOT_HOURS[s] for s in slots_selected if s in SLOT_HOURS)

def calc_daily_slots(slots_selected):
    return len(slots_selected)

def validate_daily(slots_selected, rules):
    errors = []
    hours = calc_daily_hours(slots_selected)
    count = calc_daily_slots(slots_selected)
    if hours > rules.get("max_daily_hours", 11):
        errors.append(f"⚠️ 当日在线时长 {hours}h 超过上限 {rules['max_daily_hours']}h")
    if count > rules.get("max_daily_slots", 6):
        errors.append(f"⚠️ 当日班次数 {count} 超过上限 {rules['max_daily_slots']}")
    return errors

def get_team_stats(schedule_data, team_riders, dates, rules):
    stats = {}
    for date in dates:
        date_stats = {"total": len(team_riders), "lunch_peak": 0, "dinner_peak": 0,
                      "slots_3plus": 0, "afternoon_tea": 0, "night_snack": 0}
        for rider_key in team_riders:
            rider_slots = schedule_data.get(rider_key, {}).get(date, [])
            if "午高峰" in rider_slots:
                date_stats["lunch_peak"] += 1
            if "晚高峰" in rider_slots:
                date_stats["dinner_peak"] += 1
            if len(rider_slots) >= 3:
                date_stats["slots_3plus"] += 1
            if "下午茶1" in rider_slots or "下午茶2" in rider_slots:
                date_stats["afternoon_tea"] += 1
            if any(s in rider_slots for s in ["夜宵1", "夜宵2", "夜宵3", "夜宵4", "夜宵5"]):
                date_stats["night_snack"] += 1
        stats[date] = date_stats
    return stats

# ============ 页面：登录 ============
def login_page():
    st.title("🏍️ 骑手排班管理系统")
    st.markdown("---")
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.subheader("登录")
        username = st.text_input("姓名", key="login_user")
        password = st.text_input("密码", type="password", key="login_pass")
        if st.button("登录", use_container_width=True):
            users = load_users()
            if username in users and users[username]["password"] == password:
                st.session_state["logged_in"] = True
                st.session_state["username"] = username
                st.session_state["role"] = users[username]["role"]
                st.session_state["team"] = users[username].get("team", "")
                st.rerun()
            else:
                st.error("姓名或密码错误")

# ============ 页面：管理员 ============
def admin_page():
    st.title("🏍️ 排班管理系统 - 管理员")
    tab1, tab2, tab3, tab4 = st.tabs(["📤 上传数据", "👥 骑士长管理", "📏 规则设置", "📥 导出数据"])

    with tab1:
        admin_upload()
    with tab2:
        admin_users()
    with tab3:
        admin_rules()
    with tab4:
        admin_export()

def admin_upload():
    st.subheader("上传排班源数据")
    st.info("请上传 Sheet3（数据源）格式的 Excel 文件，系统会自动解析骑手信息和现有排班。")
    uploaded = st.file_uploader("选择 Excel 文件", type=["xlsx", "xls"], key="upload_source")
    if uploaded:
        try:
            df = pd.read_excel(uploaded, header=0)
            st.success(f"文件解析成功！共 {len(df)} 条记录")
            st.dataframe(df.head(10), use_container_width=True)

            if st.button("确认导入", key="confirm_import"):
                schedule_data = load_schedule()
                riders_info = {}
                for _, row in df.iterrows():
                    rider_key = f"{row.iloc[2]}_{row.iloc[3]}"  # 骑手ID_姓名
                    date = str(int(row.iloc[4])) if pd.notna(row.iloc[4]) else ""
                    rider_type = str(row.iloc[5]) if pd.notna(row.iloc[5]) else "普通骑手"
                    # 记录骑手基本信息
                    if rider_key not in riders_info:
                        riders_info[rider_key] = {
                            "group_id": str(int(row.iloc[0])) if pd.notna(row.iloc[0]) else "",
                            "group_name": str(row.iloc[1]) if pd.notna(row.iloc[1]) else "",
                            "rider_id": str(int(row.iloc[2])) if pd.notna(row.iloc[2]) else "",
                            "rider_name": str(row.iloc[3]) if pd.notna(row.iloc[3]) else "",
                            "rider_type": rider_type,
                        }
                    # 解析时段排班
                    slots = []
                    for i, slot in enumerate(TIME_SLOTS):
                        col_idx = 6 + i
                        if col_idx < len(row) and pd.notna(row.iloc[col_idx]) and int(row.iloc[col_idx]) == 1:
                            slots.append(slot["name"])
                    if rider_key not in schedule_data:
                        schedule_data[rider_key] = {"info": riders_info[rider_key], "dates": {}}
                    schedule_data[rider_key]["dates"][date] = slots

                save_schedule(schedule_data)
                # 保存骑手-小队映射
                meta = load_json(os.path.join(DATA_DIR, "meta.json"), {})
                meta["riders"] = riders_info
                meta["dates"] = sorted(set(
                    str(int(row.iloc[4])) for _, row in df.iterrows() if pd.notna(row.iloc[4])
                ))
                save_json(os.path.join(DATA_DIR, "meta.json"), meta)
                st.success(f"导入成功！共 {len(riders_info)} 名骑手，{len(meta['dates'])} 天数据")
                st.rerun()
        except Exception as e:
            st.error(f"文件解析失败：{e}")

def admin_users():
    st.subheader("骑士长账号管理")
    users = load_users()
    schedule_data = load_schedule()

    # 获取所有管理组
    groups = set()
    for rider_key, rider_data in schedule_data.items():
        if "info" in rider_data:
            groups.add(rider_data["info"].get("group_name", ""))
    groups = sorted([g for g in groups if g])

    # 显示现有骑士长
    st.markdown("**现有账号：**")
    for uname, uinfo in users.items():
        if uinfo["role"] == "captain":
            col1, col2, col3, col4 = st.columns([2, 2, 3, 1])
            col1.write(f"👤 {uname}")
            col2.write(f"密码: {uinfo['password']}")
            col3.write(f"管理: {uinfo.get('team', '未分配')}")
            if col4.button("删除", key=f"del_{uname}"):
                del users[uname]
                save_users(users)
                st.rerun()

    # 添加新骑士长
    st.markdown("---")
    st.markdown("**添加骑士长：**")
    col1, col2, col3 = st.columns(3)
    new_name = col1.text_input("姓名", key="new_captain_name")
    new_pass = col2.text_input("密码", value="123456", key="new_captain_pass")
    new_team = col3.selectbox("负责小队", options=[""] + groups, key="new_captain_team")

    if st.button("添加", key="add_captain"):
        if new_name and new_pass:
            users[new_name] = {"password": new_pass, "role": "captain", "team": new_team}
            save_users(users)
            st.success(f"已添加骑士长：{new_name}")
            st.rerun()
        else:
            st.warning("请填写姓名和密码")

def admin_rules():
    st.subheader("排班规则设置")
    rules = load_rules()

    col1, col2 = st.columns(2)
    with col1:
        rules["max_daily_hours"] = st.number_input("每日最大在线时长(h)", value=float(rules.get("max_daily_hours", 11)), step=0.5, key="rule_hours")
        rules["max_daily_slots"] = st.number_input("每日最大班次数", value=int(rules.get("max_daily_slots", 6)), step=1, key="rule_slots")
        rules["min_lunch_peak_coverage"] = st.slider("午高峰最低覆盖率", 0.0, 1.0, float(rules.get("min_lunch_peak_coverage", 0.85)), 0.05, key="rule_lunch")
        rules["min_dinner_peak_coverage"] = st.slider("晚高峰最低覆盖率", 0.0, 1.0, float(rules.get("min_dinner_peak_coverage", 0.85)), 0.05, key="rule_dinner")
    with col2:
        rules["min_3slots_ratio"] = st.slider("3班次以上占比目标", 0.0, 1.0, float(rules.get("min_3slots_ratio", 0.85)), 0.05, key="rule_3slots")
        rules["afternoon_tea_target"] = st.slider("下午茶覆盖率目标", 0.0, 1.0, float(rules.get("afternoon_tea_target", 0.7)), 0.05, key="rule_tea")
        rules["night_snack_target"] = st.slider("夜宵覆盖率目标", 0.0, 1.0, float(rules.get("night_snack_target", 0.6)), 0.05, key="rule_night")

    if st.button("保存规则", key="save_rules"):
        save_rules(rules)
        st.success("规则已保存！")

def admin_export():
    st.subheader("导出排班数据")
    schedule_data = load_schedule()
    meta = load_json(os.path.join(DATA_DIR, "meta.json"), {})

    if not schedule_data:
        st.warning("暂无排班数据，请先上传源数据。")
        return

    dates = meta.get("dates", [])
    st.info(f"当前数据：{len(schedule_data)} 名骑手，日期范围 {dates[0] if dates else ''} ~ {dates[-1] if dates else ''}")

    # 按小队筛选导出
    users = load_users()
    teams = set()
    for rider_key, rider_data in schedule_data.items():
        if "info" in rider_data:
            teams.add(rider_data["info"].get("group_name", ""))
    teams = sorted([t for t in teams if t])

    export_team = st.selectbox("选择导出小队", ["全部"] + teams, key="export_team")

    if st.button("生成导出文件", key="do_export"):
        rows = []
        for rider_key, rider_data in schedule_data.items():
            info = rider_data.get("info", {})
            if export_team != "全部" and info.get("group_name", "") != export_team:
                continue
            for date in sorted(rider_data.get("dates", {}).keys()):
                slots = rider_data["dates"][date]
                row = {
                    "管理组ID": info.get("group_id", ""),
                    "管理组名称": info.get("group_name", ""),
                    "骑手ID": info.get("rider_id", ""),
                    "骑手姓名": info.get("rider_name", ""),
                    "日期": date,
                    "骑手类型": info.get("rider_type", "普通骑手"),
                }
                for slot in TIME_SLOTS:
                    col_name = f"{slot['name']}|{slot['time']}|{slot['slot_id']}"
                    row[col_name] = 1 if slot["name"] in slots else 0
                rows.append(row)

        if rows:
            df_export = pd.DataFrame(rows)
            st.dataframe(df_export.head(20), use_container_width=True)
            st.write(f"共 {len(df_export)} 条记录")

            # 生成下载
            from io import BytesIO
            buffer = BytesIO()
            df_export.to_excel(buffer, index=False, engine="openpyxl")
            buffer.seek(0)
            st.download_button(
                "📥 下载 Excel 文件",
                data=buffer,
                file_name=f"排班导出_{export_team}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        else:
            st.warning("没有符合条件的数据")

# ============ 页面：骑士长 ============
def captain_page():
    username = st.session_state["username"]
    team = st.session_state.get("team", "")
    st.title(f"🏍️ 排班管理 - {username}")

    schedule_data = load_schedule()
    meta = load_json(os.path.join(DATA_DIR, "meta.json"), {})
    rules = load_rules()
    dates = meta.get("dates", [])

    if not schedule_data:
        st.warning("暂无排班数据，请等待管理员上传。")
        return

    # 筛选本小队骑手
    team_riders = {}
    for rider_key, rider_data in schedule_data.items():
        info = rider_data.get("info", {})
        if info.get("group_name", "") == team:
            team_riders[rider_key] = rider_data

    if not team_riders:
        st.warning(f"未找到小队「{team}」的骑手数据，请联系管理员确认分配。")
        return

    st.info(f"当前管理小队：**{team}** | 骑手数：**{len(team_riders)}** | 日期：{dates[0] if dates else ''} ~ {dates[-1] if dates else ''}")

    tab1, tab2 = st.tabs(["📝 编辑排班", "📊 达标监控"])

    with tab1:
        captain_edit(team_riders, dates, rules, schedule_data)
    with tab2:
        captain_monitor(team_riders, dates, rules, schedule_data)

def captain_edit(team_riders, dates, rules, schedule_data):
    # 选择日期
    selected_date = st.selectbox("选择日期", dates, key="cap_date")

    if not selected_date:
        return

    st.markdown(f"### {selected_date} 排班编辑")
    st.caption(f"规则：每日时长≤{rules.get('max_daily_hours', 11)}h，班次≤{rules.get('max_daily_slots', 6)}个")

    # 显示所有骑手的排班
    changes_made = False
    updated_riders = {}

    for rider_key in sorted(team_riders.keys(), key=lambda k: team_riders[k]["info"]["rider_name"]):
        rider_data = team_riders[rider_key]
        rider_name = rider_data["info"]["rider_name"]
        current_slots = rider_data.get("dates", {}).get(selected_date, [])

        with st.expander(f"👤 {rider_name} | 当前：{len(current_slots)}个班次 / {calc_daily_hours(current_slots)}h", expanded=False):
            cols = st.columns(4)
            new_slots = []
            for i, slot in enumerate(TIME_SLOTS):
                col = cols[i % 4]
                checked = col.checkbox(
                    f"{slot['name']} ({slot['time']}, {slot['hours']}h)",
                    value=slot["name"] in current_slots,
                    key=f"{rider_key}_{selected_date}_{slot['name']}"
                )
                if checked:
                    new_slots.append(slot["name"])

            # 实时校验
            errors = validate_daily(new_slots, rules)
            if errors:
                for err in errors:
                    st.warning(err)

            hours = calc_daily_hours(new_slots)
            count = calc_daily_slots(new_slots)
            if not errors:
                st.caption(f"✅ 时长 {hours}h / 班次 {count}个")

            updated_riders[rider_key] = new_slots

    # 保存按钮
    st.markdown("---")
    if st.button("💾 保存当天排班", use_container_width=True, key="save_schedule"):
        has_error = False
        for rider_key, new_slots in updated_riders.items():
            errs = validate_daily(new_slots, rules)
            if errs:
                has_error = True
                rider_name = team_riders[rider_key]["info"]["rider_name"]
                st.error(f"{rider_name}: {'; '.join(errs)}")

        if has_error:
            st.error("存在不合规的排班，请修正后再保存。")
        else:
            for rider_key, new_slots in updated_riders.items():
                if rider_key not in schedule_data:
                    schedule_data[rider_key] = {"info": team_riders[rider_key]["info"], "dates": {}}
                schedule_data[rider_key]["dates"][selected_date] = new_slots
            save_schedule(schedule_data)
            st.success("保存成功！✅")
            st.rerun()

def captain_monitor(team_riders, dates, rules, schedule_data):
    st.subheader("小队排班达标监控")

    rider_keys = list(team_riders.keys())
    total = len(rider_keys)

    if total == 0:
        st.warning("暂无骑手数据")
        return

    # 按日期统计
    monitor_data = []
    for date in dates:
        lunch_count = 0
        dinner_count = 0
        slots_3plus = 0
        tea_count = 0
        night_count = 0
        scheduled_count = 0

        for rider_key in rider_keys:
            slots = schedule_data.get(rider_key, {}).get("dates", {}).get(date, [])
            if slots:
                scheduled_count += 1
            if "午高峰" in slots:
                lunch_count += 1
            if "晚高峰" in slots:
                dinner_count += 1
            if len(slots) >= 3:
                slots_3plus += 1
            if "下午茶1" in slots or "下午茶2" in slots:
                tea_count += 1
            if any(s in slots for s in ["夜宵1", "夜宵2", "夜宵3", "夜宵4", "夜宵5"]):
                night_count += 1

        monitor_data.append({
            "日期": date,
            "排班率": f"{scheduled_count/total:.1%}" if total > 0 else "0%",
            "午高峰覆盖": f"{lunch_count/total:.1%}" if total > 0 else "0%",
            "晚高峰覆盖": f"{dinner_count/total:.1%}" if total > 0 else "0%",
            "3班次+占比": f"{slots_3plus/total:.1%}" if total > 0 else "0%",
            "下午茶覆盖": f"{tea_count/total:.1%}" if total > 0 else "0%",
            "夜宵覆盖": f"{night_count/total:.1%}" if total > 0 else "0%",
            "午高峰达标": "✅" if lunch_count/total >= rules.get("min_lunch_peak_coverage", 0.85) else "❌",
            "晚高峰达标": "✅" if dinner_count/total >= rules.get("min_dinner_peak_coverage", 0.85) else "❌",
            "3班次达标": "✅" if slots_3plus/total >= rules.get("min_3slots_ratio", 0.85) else "❌",
        })

    df_monitor = pd.DataFrame(monitor_data)
    st.dataframe(df_monitor, use_container_width=True, hide_index=True)

    # 目标提示
    st.markdown("---")
    st.markdown("**达标要求：**")
    st.caption(f"午高峰覆盖率 ≥ {rules.get('min_lunch_peak_coverage', 0.85):.0%} | "
               f"晚高峰覆盖率 ≥ {rules.get('min_dinner_peak_coverage', 0.85):.0%} | "
               f"3班次以上占比 ≥ {rules.get('min_3slots_ratio', 0.85):.0%} | "
               f"下午茶覆盖率 ≥ {rules.get('afternoon_tea_target', 0.7):.0%} | "
               f"夜宵覆盖率 ≥ {rules.get('night_snack_target', 0.6):.0%}")

# ============ 主程序 ============
def main():
    st.set_page_config(page_title="骑手排班管理系统", page_icon="🏍️", layout="wide")

    # 初始化
    ensure_data_dir()
    if not os.path.exists(USERS_FILE):
        save_users({"admin": {"password": "admin123", "role": "admin", "team": ""}})

    # 侧边栏
    if st.session_state.get("logged_in"):
        with st.sidebar:
            st.write(f"👤 当前用户：**{st.session_state['username']}**")
            st.write(f"角色：{'管理员' if st.session_state['role'] == 'admin' else '骑士长'}")
            if st.session_state.get("team"):
                st.write(f"小队：{st.session_state['team']}")
            if st.button("退出登录"):
                for key in ["logged_in", "username", "role", "team"]:
                    st.session_state.pop(key, None)
                st.rerun()

    # 路由
    if not st.session_state.get("logged_in"):
        login_page()
    elif st.session_state["role"] == "admin":
        admin_page()
    else:
        captain_page()

if __name__ == "__main__":
    main()
