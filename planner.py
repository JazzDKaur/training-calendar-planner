import streamlit as st
import pandas as pd
from datetime import timedelta
from streamlit_calendar import calendar  # pip install streamlit-calendar

st.set_page_config(page_title="Calendar Generator", layout="wide")
st.title("ILT + SDL Calendar Generator (Weekly Days + End Date + Stable Calendar UI)")

# --------------------------
# Helpers
# --------------------------
DAY_LIST = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

def load_holidays(holiday_file):
    holidays = []
    if holiday_file is None:
        return holidays

    try:
        if holiday_file.name.endswith(".csv"):
            df = pd.read_csv(holiday_file)
        else:
            df = pd.read_excel(holiday_file, engine="openpyxl")

        df.columns = [c.strip() for c in df.columns]
        if "Date" not in df.columns:
            st.error("Holiday file must contain a column named 'Date'")
            return []

        holidays = pd.to_datetime(df["Date"], errors="coerce").dt.date.dropna().tolist()
        return holidays

    except Exception as e:
        st.error(f"Error reading holiday file: {e}")
        return []

def generate_calendar_by_weekdays(university, batch, start_date, end_date,
                                 ilt_days, sdl_days, ilt_hours_per_day, sdl_hours_per_day,
                                 holidays):
    rows = []
    d = start_date

    # Add HOLIDAY rows for holidays that fall within date range AND on ILT/SDL days
    holiday_days_set = set(ilt_days) | set(sdl_days)

    while d <= end_date:
        day_name = d.strftime("%A")
        is_holiday = d in holidays

        if is_holiday and day_name in holiday_days_set:
            rows.append({
                "University": university,
                "Batch": batch,
                "Date": d,
                "Day": day_name,
                "Type": "HOLIDAY",
                "Hours": 0,
                "Trainer Required": "No",
                "Is Holiday": "Yes"
            })
            d += timedelta(days=1)
            continue

        # Allocate ILT/SDL only if not holiday
        if not is_holiday:
            if day_name in ilt_days:
                rows.append({
                    "University": university,
                    "Batch": batch,
                    "Date": d,
                    "Day": day_name,
                    "Type": "ILT",
                    "Hours": ilt_hours_per_day,
                    "Trainer Required": "Yes",
                    "Is Holiday": "No"
                })
            elif day_name in sdl_days:
                rows.append({
                    "University": university,
                    "Batch": batch,
                    "Date": d,
                    "Day": day_name,
                    "Type": "SDL",
                    "Hours": sdl_hours_per_day,
                    "Trainer Required": "No",
                    "Is Holiday": "No"
                })

        d += timedelta(days=1)

    df = pd.DataFrame(rows).sort_values(["Date", "Type"]).reset_index(drop=True)
    return df

def to_calendar_events(df):
    events = []
    for _, r in df.iterrows():
        if r["Type"] == "HOLIDAY":
            title = f"{r['Batch']} | HOLIDAY"
        else:
            title = f"{r['Batch']} | {r['Type']} ({r['Hours']}h)"

        events.append({
            "title": title,
            "start": r["Date"].strftime("%Y-%m-%d"),
            "end": (r["Date"] + timedelta(days=1)).strftime("%Y-%m-%d"),
        })
    return events


# --------------------------
# Inputs
# --------------------------
st.subheader("1) Program Setup")

c1, c2, c3 = st.columns(3)
with c1:
    university = st.text_input("University", value="University A")
with c2:
    start_date = st.date_input("Start Date")
with c3:
    end_date = st.date_input("End Date")

if end_date < start_date:
    st.error("End date must be after start date.")
    st.stop()

st.subheader("2) Weekly Pattern")

c4, c5 = st.columns(2)
with c4:
    ilt_days = st.multiselect("ILT Days (every week)", DAY_LIST, default=["Tuesday"])
    ilt_hours_per_day = st.number_input("ILT Hours per Day", min_value=1, value=2)

with c5:
    sdl_days = st.multiselect("SDL Days (every week)", DAY_LIST, default=["Monday", "Wednesday", "Friday"])
    sdl_hours_per_day = st.number_input("SDL Hours per Day", min_value=1, value=2)

# Optional: prevent overlap
overlap = set(ilt_days) & set(sdl_days)
if overlap:
    st.warning(f"Days overlap between ILT and SDL: {sorted(list(overlap))}. Remove overlap for clean schedules.")

holiday_file = st.file_uploader("Upload Holidays (.xlsx or .csv) with column 'Date'", type=["xlsx", "csv"])
holidays = load_holidays(holiday_file)

st.divider()

# --------------------------
# Multi-batch
# --------------------------
st.subheader("3) Multiple Batches")

batch_count = st.number_input("Number of Batches", min_value=1, max_value=50, value=2, step=1)
batches = []
for i in range(int(batch_count)):
    st.markdown(f"### Batch {i+1}")
    bc1, bc2 = st.columns(2)
    with bc1:
        batch_name = st.text_input(f"Batch Name #{i+1}", value=f"Batch-{i+1}", key=f"bname_{i}")
    with bc2:
        # optional: allow different patterns per batch later; for now same pattern
        pass
    batches.append(batch_name)

# --------------------------
# Generate + store in session_state to stabilize calendar UI
# --------------------------
if "final_df" not in st.session_state:
    st.session_state.final_df = None

if st.button("Generate Timetable"):
    all_df = []
    for b in batches:
        df_b = generate_calendar_by_weekdays(
            university=university,
            batch=b,
            start_date=start_date,
            end_date=end_date,
            ilt_days=ilt_days,
            sdl_days=sdl_days,
            ilt_hours_per_day=ilt_hours_per_day,
            sdl_hours_per_day=sdl_hours_per_day,
            holidays=holidays
        )
        all_df.append(df_b)

    final_df = pd.concat(all_df, ignore_index=True).sort_values(["Batch", "Date"]).reset_index(drop=True)
    st.session_state.final_df = final_df
    st.success("Timetable generated and locked for view/download.")

# --------------------------
# Views
# --------------------------
final_df = st.session_state.final_df
if final_df is not None and not final_df.empty:

    st.subheader("4) Table View (Holiday Highlight)")

    def highlight_holidays(row):
        if row["Type"] == "HOLIDAY":
            return ["background-color: #fff3cd"] * len(row)
        return [""] * len(row)

    st.dataframe(final_df.style.apply(highlight_holidays, axis=1), use_container_width=True)

    st.subheader("5) Calendar View")

    selected_batch = st.selectbox("Select Batch", sorted(final_df["Batch"].unique().tolist()))
    df_one = final_df[final_df["Batch"] == selected_batch].copy()

    cal_options = {
        "initialView": "dayGridMonth",
        "initialDate": start_date.strftime("%Y-%m-%d"),  # keeps it stable (no jumping)
        "headerToolbar": {
            "left": "prev,next today",
            "center": "title",
            "right": "dayGridMonth,timeGridWeek,timeGridDay,listWeek"
        },
        "height": 650,
    }

    cal_events = to_calendar_events(df_one)

    # Key makes the component stable across reruns
    calendar(events=cal_events, options=cal_options, key=f"cal_{selected_batch}")

    st.subheader("6) Download Excel")
    out_file = "Academic_Calendar_WeeklyPattern.xlsx"
    final_df.to_excel(out_file, index=False)

    with open(out_file, "rb") as f:
        st.download_button(
            "Download Excel",
            f,
            file_name=out_file,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
else:
    st.info("Click **Generate Timetable** to create the table + calendar view.")