import streamlit as st
import pandas as pd
import joblib
import plotly.express as px
import sqlite3
import io

# -----------------------------------
# PAGE CONFIG
# -----------------------------------
st.set_page_config(
    page_title="MBA Admission Predictor",
    page_icon="🎓",
    layout="wide"
)

# -----------------------------------
# DARK THEME + COMPACT UI
# -----------------------------------
st.markdown("""
<style>
header[data-testid="stHeader"] {display:none;}

.block-container{
padding-top:1rem;
padding-bottom:3rem;
}

.stApp{
background-color:#0f172a;
color:#e5e7eb;
}

section[data-testid="stSidebar"]{
background:#111827;
padding:20px;
}

[data-testid="metric-container"]{
background:#1f2937;
padding:15px;
border-radius:12px;
border:1px solid #374151;
}

div[data-baseweb="select"]{
max-width:200px;
}

.stDownloadButton button{
height:45px;
width:200px;
margin-top:25px;
}
</style>
""", unsafe_allow_html=True)

# -----------------------------------
# LOAD MODEL
# -----------------------------------
@st.cache_resource
def load_model():
    return joblib.load("MBA_pipeline.pkl")

model = load_model()

try:
    trained_features = list(model.feature_names_in_)
except:
    trained_features = ["gmat","gpa"]

# -----------------------------------
# SIDEBAR
# -----------------------------------
with st.sidebar:
    st.title("🎓 MBA Predictor")

    menu = st.radio(
        "Navigation",
        ["Manual Prediction","File Prediction"]
    )

    st.markdown("---")
    st.markdown("### Required Columns")

    for col in trained_features:
        st.markdown(f"- `{col}`")

# -----------------------------------
# HEADER
# -----------------------------------
st.title("MBA Admission Prediction System")
st.caption("Predict MBA admission chances using GMAT and GPA scores.")

# ===================================
# MANUAL PREDICTION
# ===================================
if menu == "Manual Prediction":

    st.subheader("Enter Student Details")

    c1,c2 = st.columns(2)

    with c1:
        gmat = st.number_input("GMAT Score",200,800,650)

    with c2:
        gpa = st.number_input("GPA",0.0,4.0,3.0,step=0.01)

    if st.button("Predict Admission"):

        input_df = pd.DataFrame({
            "gmat":[gmat],
            "gpa":[gpa]
        })

        input_df = input_df.reindex(columns=trained_features)

        pred = model.predict(input_df)[0]
        prob = model.predict_proba(input_df)[0][1]

        r1,r2 = st.columns(2)

        with r1:
            if pred==1:
                st.success("Admitted ✅")
            else:
                st.error("Waitlisted ❌")

        with r2:
            st.metric("Admission Probability",f"{round(prob*100,2)} %")

# ===================================
# FILE PREDICTION
# ===================================
elif menu == "File Prediction":

    st.subheader("Batch Prediction")

    sample_df = pd.DataFrame({
        "gmat":[650,720,580,690],
        "gpa":[3.2,3.8,2.9,3.5]
    })

    col1,col2,col3 = st.columns([1,1,6])

    with col1:
        file_format = st.selectbox("Format",["CSV","Excel","SQL"])

    # Sample File Generator
    if file_format == "CSV":
        file_data = sample_df.to_csv(index=False).encode("utf-8")
        file_name = "sample_mba_data.csv"
        mime = "text/csv"

    elif file_format == "Excel":
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            sample_df.to_excel(writer,index=False)
        buffer.seek(0)
        file_data = buffer.read()
        file_name = "sample_mba_data.xlsx"
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    else:
        sql_buffer = io.StringIO()
        sql_buffer.write("CREATE TABLE mba_data (gmat INTEGER, gpa FLOAT);\n\n")
        for _,row in sample_df.iterrows():
            sql_buffer.write(
                f"INSERT INTO mba_data VALUES ({row['gmat']},{row['gpa']});\n"
            )
        file_data = sql_buffer.getvalue().encode("utf-8")
        file_name = "sample_mba_data.sql"
        mime = "text/plain"

    with col2:
        st.download_button("Download Sample File",file_data,file_name,mime)

    st.markdown("---")

    uploaded_file = st.file_uploader(
        "Upload CSV / Excel / SQL file",
        type=["csv","xlsx","sql"]
    )

    # ===================================
    # SAFE FILE HANDLING
    # ===================================
    if uploaded_file is not None:

        try:
            # READ FILE
            if uploaded_file.name.endswith(".csv"):
                df = pd.read_csv(uploaded_file)

            elif uploaded_file.name.endswith(".xlsx"):
                df = pd.read_excel(uploaded_file)

            elif uploaded_file.name.endswith(".sql"):
                sql_text = uploaded_file.read().decode()

                conn = sqlite3.connect(":memory:")
                conn.executescript(sql_text)

                df = pd.read_sql_query("SELECT * FROM mba_data", conn)

            # VALIDATION
            if df is None or df.empty:
                st.error("❌ Uploaded file is empty. Please upload a valid dataset.")
                st.stop()

            if df.columns is None or len(df.columns) == 0:
                st.error("❌ File does not contain valid column headers.")
                st.stop()

            # SAFE COLUMN CLEANING
            df.columns = df.columns.map(str)
            df.columns = df.columns.str.strip().str.lower()

        except sqlite3.Error:
            st.error("❌ Invalid SQL file. Ensure it contains a valid 'mba_data' table.")
            st.stop()

        except Exception as e:
            st.error("❌ Failed to process file. Please upload a valid CSV, Excel, or SQL file.")
            st.exception(e)
            st.stop()

        # PREVIEW
        st.subheader("Data Preview")
        st.dataframe(df.head())

        # CHECK REQUIRED COLUMNS
        missing_cols = [col for col in trained_features if col not in df.columns]

        if missing_cols:
            st.error(f"❌ Missing required columns: {missing_cols}")
            st.info("👉 Please download the sample file and follow the same format.")
            st.stop()

        # ===================================
        # PREDICTION
        # ===================================
        df_model = df.reindex(columns=trained_features)

        df["Prediction"] = model.predict(df_model)
        df["Result"] = df["Prediction"].map({
            1:"Admitted",
            0:"Waitlisted"
        })

        total = len(df)
        admitted = (df["Prediction"]==1).sum()
        waitlisted = (df["Prediction"]==0).sum()

        st.subheader("Summary")

        m1,m2,m3 = st.columns(3)
        m1.metric("Total Students",total)
        m2.metric("Admitted",admitted)
        m3.metric("Waitlisted",waitlisted)

        counts = df["Result"].value_counts().reset_index()
        counts.columns = ["Result","Count"]

        c1,c2 = st.columns(2)

        with c1:
            fig = px.pie(df,names="Result",hole=0.6)
            st.plotly_chart(fig,use_container_width=True)

        with c2:
            fig2 = px.bar(counts,x="Result",y="Count",color="Result")
            st.plotly_chart(fig2,use_container_width=True)

        st.subheader("GMAT vs GPA")

        fig3 = px.scatter(
            df,
            x="gmat",
            y="gpa",
            color="Result"
        )

        st.plotly_chart(fig3,use_container_width=True)

        result_csv = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Results",
            result_csv,
            "mba_predictions.csv",
            "text/csv"
        )

        st.markdown("<br><br><br>", unsafe_allow_html=True)