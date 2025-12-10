import streamlit as st
import pandas as pd
import gspread
import json
import uuid
from io import StringIO
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import numpy as np

# --- Configuration ---
SHEET_ID = "188i0tHyaEH_0hkSXfdMXoP1c3quEp54EAyuqmMUgHN0"
WORKSHEET_NAME = "form_data"
DISC_PROFILES = ["D", "I", "S", "C"]
DISC_ATTRIBUTES = {
    "D": {"name": "Dominance", "subtitle": "Results-oriented, Direct, Decisive", "color": "#E74C3C"},
    "I": {"name": "Influence", "subtitle": "People-oriented, Optimistic, Enthusiastic", "color": "#F39C12"},
    "S": {"name": "Steadiness", "subtitle": "Pace-oriented, Cooperative, Supportive", "color": "#3498DB"},
    "C": {"name": "Conscientiousness", "subtitle": "Process-oriented, Accurate, Analytical", "color": "#2ECC71"},
}

DISC_DETAILS = {
    "D": {
        "strengths": ["Direct communicator", "Quick decision-maker", "Results-focused", "Confident leader", "Problem solver"],
        "challenges": ["May appear aggressive", "Can be impatient", "May overlook feelings", "Resistant to being controlled"],
        "motivators": ["Challenges", "Authority", "Prestige", "Direct answers", "Results"],
        "fears": ["Being taken advantage of", "Loss of control", "Vulnerability"],
    },
    "I": {
        "strengths": ["Excellent communicator", "Enthusiastic", "Persuasive", "Optimistic", "Collaborative"],
        "challenges": ["May be overly optimistic", "Can be disorganized", "May avoid conflict", "Easily distracted"],
        "motivators": ["Recognition", "Social interaction", "Freedom from control", "Group activities"],
        "fears": ["Rejection", "Loss of influence", "Disapproval"],
    },
    "S": {
        "strengths": ["Patient listener", "Team player", "Loyal", "Calm under pressure", "Consistent"],
        "challenges": ["May resist change", "Can be overly sensitive", "May avoid confrontation", "Difficulty saying no"],
        "motivators": ["Stability", "Sincere appreciation", "Traditional procedures", "Limited territory"],
        "fears": ["Loss of security", "Change", "Confrontation"],
    },
    "C": {
        "strengths": ["Detail-oriented", "Analytical", "High standards", "Systematic", "Thorough"],
        "challenges": ["Can be perfectionistic", "May be overly critical", "Slow decision-making", "Can be distant"],
        "motivators": ["Quality standards", "Defined expectations", "Clear parameters", "Time to analyze"],
        "fears": ["Criticism of work", "Being wrong", "Strong displays of emotion"],
    }
}

# --- Google Sheets Connection and Data Management ---

@st.cache_resource(ttl=3600)
def connect_to_gsheets(creds_dict):
    """Connects to Google Sheets using service account credentials."""
    try:
        gc = gspread.service_account_from_dict(creds_dict)
        spreadsheet = gc.open_by_key(SHEET_ID)
        worksheet = spreadsheet.worksheet(WORKSHEET_NAME)
        return worksheet
    except Exception as e:
        st.error(f"""
        **Connection Failed!** Please check the following:
        1.  **Credentials:** Ensure the JSON file you uploaded is the correct Google Service Account key.
        2.  **Permissions:** The Service Account's email address (found in the JSON file) **MUST** be shared with **Editor** access on your Google Sheet.
        3.  **Sheet ID:** The application is targeting the sheet with ID: `{SHEET_ID}`.
        
        **Detailed Error:** {e}
        """)
        return None

@st.cache_data(ttl=5)
def load_data(_worksheet):
    """Loads data from the Google Sheet into a DataFrame."""
    try:
        data = _worksheet.get_all_records()
        df = pd.DataFrame(data)
        
        if 'id' not in df.columns:
            df['id'] = [str(uuid.uuid4()) for _ in range(len(df))]
            st.warning("No 'id' column found in the sheet. Using temporary IDs for CRUD operations.")
        
        df['gsheet_row'] = df.index + 2
        df['id'] = df['id'].astype(str)
        df = df.set_index('id')
        return df
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return pd.DataFrame()

def save_new_row(worksheet, new_contact):
    """Appends a new row to the Google Sheet."""
    try:
        headers = worksheet.row_values(1)
        row_to_append = [new_contact.get(h, '') for h in headers]
        worksheet.append_row(row_to_append, value_input_option='USER_ENTERED')
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Error saving new contact: {e}")
        return False

def update_existing_row(worksheet, row_index, updated_data):
    """Updates an existing row in the Google Sheet."""
    try:
        headers = worksheet.row_values(1)
        values = [updated_data.get(h, '') for h in headers]
        worksheet.update(f'A{row_index}:{chr(ord("A") + len(headers) - 1)}{row_index}', [values], value_input_option='USER_ENTERED')
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Error updating contact: {e}")
        return False

def delete_existing_row(worksheet, row_index):
    """Deletes an existing row from the Google Sheet."""
    try:
        worksheet.delete_rows(row_index)
        st.cache_data.clear()
        return True
    except Exception as e:
        st.error(f"Error deleting contact: {e}")
        return False

# --- Advanced Analytics Functions ---

def create_disc_radar_chart(profile_counts):
    """Creates a radar chart for DISC distribution."""
    fig = go.Figure()
    
    profiles = ['D', 'I', 'S', 'C']
    values = [profile_counts.get(p, 0) for p in profiles]
    
    fig.add_trace(go.Scatterpolar(
        r=values,
        theta=profiles,
        fill='toself',
        name='DISC Distribution',
        line=dict(color='#3498DB', width=3),
        fillcolor='rgba(52, 152, 219, 0.3)'
    ))
    
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, max(values) + 5] if values else [0, 10])
        ),
        showlegend=False,
        height=400,
        margin=dict(l=50, r=50, t=50, b=50)
    )
    
    return fig

def create_disc_pie_chart(profile_counts):
    """Creates an interactive pie chart for DISC distribution."""
    colors = [DISC_ATTRIBUTES[p]["color"] for p in profile_counts.index]
    
    fig = px.pie(
        values=profile_counts.values,
        names=[f"{p} - {DISC_ATTRIBUTES[p]['name']}" for p in profile_counts.index],
        title="DISC Profile Distribution",
        color_discrete_sequence=colors,
        hole=0.4
    )
    
    fig.update_traces(textposition='inside', textinfo='percent+label')
    fig.update_layout(height=450)
    
    return fig

def create_combination_heatmap(df):
    """Creates a heatmap showing DISC profile combinations."""
    if 'leadership_style' in df.columns and 'discprofile' in df.columns:
        combo_data = df.groupby(['discprofile', 'leadership_style']).size().reset_index(name='count')
        
        if not combo_data.empty:
            pivot_data = combo_data.pivot(index='discprofile', columns='leadership_style', values='count').fillna(0)
            
            fig = px.imshow(
                pivot_data,
                labels=dict(x="Leadership Style", y="DISC Profile", color="Count"),
                x=pivot_data.columns,
                y=pivot_data.index,
                color_continuous_scale='Blues',
                aspect="auto"
            )
            
            fig.update_layout(height=400, title="DISC vs Leadership Style Matrix")
            return fig
    
    return None

def calculate_team_dynamics_score(df):
    """Calculates a team dynamics score based on DISC balance."""
    profile_counts = df['discprofile'].value_counts()
    total = len(df)
    
    if total == 0:
        return 0
    
    # Ideal is 25% each type
    ideal_distribution = total / 4
    variance = sum((profile_counts.get(p, 0) - ideal_distribution) ** 2 for p in DISC_PROFILES)
    
    # Normalize to 0-100 scale (lower variance = higher score)
    max_variance = (total ** 2) * 3 / 4
    score = max(0, 100 - (variance / max_variance * 100))
    
    return round(score, 1)

# --- Initialize Session State ---

if 'worksheet' not in st.session_state:
    st.session_state['worksheet'] = None

if 'df' not in st.session_state:
    st.session_state['df'] = pd.DataFrame()

if 'page' not in st.session_state:
    st.session_state['page'] = 'Enhanced Dashboard'

if 'selected_profile_filter' not in st.session_state:
    st.session_state['selected_profile_filter'] = 'All'

# --- Layout and Navigation ---

st.set_page_config(layout="wide", page_title="Advanced DISC CRM Dashboard", page_icon="📊")

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        background: linear-gradient(90deg, #3498DB, #2ECC71);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        padding: 1rem 0;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .profile-badge {
        display: inline-block;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-weight: bold;
        margin: 0.25rem;
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<h1 class="main-header">🎯 Advanced DISC CRM Dashboard</h1>', unsafe_allow_html=True)

# --- Sidebar Authentication ---

st.sidebar.title("🔐 Authentication & Navigation")

uploaded_file = st.sidebar.file_uploader("1. Upload Service Account JSON", type="json", help="Upload your Google Service Account credentials JSON file")

if uploaded_file is not None and st.session_state['worksheet'] is None:
    try:
        stringio = StringIO(uploaded_file.getvalue().decode("utf-8"))
        creds_dict = json.load(stringio)
        
        st.session_state['worksheet'] = connect_to_gsheets(creds_dict)
        
        if st.session_state['worksheet']:
            st.sidebar.success("✅ Successfully connected to Google Sheet!")
            st.session_state['df'] = load_data(st.session_state['worksheet'])
            st.rerun()
        else:
            st.sidebar.error("❌ Connection failed. Check credentials and sheet permissions.")
            
    except Exception as e:
        st.sidebar.error(f"❌ Invalid JSON file or format: {e}")

if st.session_state['worksheet']:
    st.sidebar.markdown("---")
    
    # Navigation menu with icons
    page_options = {
        "📊 Enhanced Dashboard": "Enhanced Dashboard",
        "🔍 Advanced Analytics": "Advanced Analytics",
        "👥 Team Insights": "Team Insights",
        "📝 Profile Explorer": "Profile Explorer",
        "➕ Add New Contact": "Add New Contact",
        "✏️ Edit/Delete Contact": "Edit/Delete Contact",
        "📈 Reports & Export": "Reports & Export"
    }
    
    page_selection = st.sidebar.radio("2. Navigate to:", list(page_options.keys()))
    selected_page = page_options[page_selection]

    if selected_page != st.session_state['page']:
        st.session_state['page'] = selected_page
        st.rerun()
    
    st.session_state['df'] = load_data(st.session_state['worksheet'])
    
    # Live data indicator
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📡 Live Connection Status")
    st.sidebar.success("🟢 Connected to Google Sheets")
    st.sidebar.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")
    
    # Quick stats in sidebar
    if not st.session_state['df'].empty:
        st.sidebar.markdown("---")
        st.sidebar.markdown("### 📊 Quick Stats")
        st.sidebar.metric("Total Contacts", len(st.session_state['df']))
        st.sidebar.metric("DISC Types", st.session_state['df']['discprofile'].nunique())
    
else:
    st.info("👈 Please upload your Google Service Account JSON file in the sidebar to connect to the live data.")
    st.markdown("""
    ### Getting Started:
    1. Create a Google Cloud Service Account
    2. Enable Google Sheets API
    3. Download the JSON credentials file
    4. Share your Google Sheet with the service account email
    5. Upload the JSON file in the sidebar
    """)
    st.stop()

# --- Enhanced Dashboard Page ---

def show_enhanced_dashboard():
    st.header("📊 Enhanced Dashboard Overview")
    df = st.session_state['df']
    
    if df.empty:
        st.info("No contacts found in the sheet. Add some contacts to see analytics!")
        return

    # Top metrics row with gradient cards
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Contacts", len(df), delta="Live Data")
    
    with col2:
        unique_profiles = df['discprofile'].nunique()
        st.metric("DISC Types", unique_profiles, delta=f"{unique_profiles}/4")
    
    with col3:
        dominant_profile = df['discprofile'].mode()[0] if not df['discprofile'].mode().empty else "N/A"
        dominant_count = df['discprofile'].value_counts().max() if not df.empty else 0
        st.metric("Dominant Type", dominant_profile, delta=f"{dominant_count} contacts")
    
    with col4:
        team_score = calculate_team_dynamics_score(df)
        st.metric("Team Balance Score", f"{team_score}/100", delta="Diversity Index")

    st.markdown("---")
    
    # Main visualization row
    col_left, col_right = st.columns([1, 1])
    
    with col_left:
        st.subheader("📈 DISC Distribution - Radar View")
        profile_counts = df['discprofile'].value_counts()
        radar_fig = create_disc_radar_chart(profile_counts)
        st.plotly_chart(radar_fig, use_container_width=True)
    
    with col_right:
        st.subheader("🥧 DISC Distribution - Percentage View")
        pie_fig = create_disc_pie_chart(profile_counts)
        st.plotly_chart(pie_fig, use_container_width=True)

    st.markdown("---")
    
    # Interactive profile cards
    st.subheader("🎯 DISC Profile Breakdown")
    
    cols = st.columns(4)
    for idx, (profile, details) in enumerate(DISC_ATTRIBUTES.items()):
        with cols[idx]:
            profile_df = df[df['discprofile'] == profile]
            count = len(profile_df)
            percentage = (count / len(df) * 100) if len(df) > 0 else 0
            
            st.markdown(f"""
            <div style='background: {details['color']}; padding: 1.5rem; border-radius: 10px; color: white;'>
                <h2 style='margin: 0; font-size: 2.5rem;'>{profile}</h2>
                <h4 style='margin: 0.5rem 0;'>{details['name']}</h4>
                <p style='margin: 0; font-size: 0.9rem;'>{details['subtitle']}</p>
                <hr style='border: 1px solid rgba(255,255,255,0.3); margin: 1rem 0;'>
                <h3 style='margin: 0; font-size: 2rem;'>{count} contacts</h3>
                <p style='margin: 0;'>{percentage:.1f}% of total</p>
            </div>
            """, unsafe_allow_html=True)

    st.markdown("---")
    
    # Recent contacts table with search
    st.subheader("👥 All Contacts Database")
    
    # Search and filter
    search_col, filter_col = st.columns([2, 1])
    
    with search_col:
        search_term = st.text_input("🔍 Search contacts (name, email, profile)", "")
    
    with filter_col:
        profile_filter = st.selectbox("Filter by DISC Type", ["All"] + DISC_PROFILES)
    
    # Apply filters
    filtered_df = df.copy()
    
    if search_term:
        mask = (
            filtered_df['full_name'].str.contains(search_term, case=False, na=False) |
            filtered_df['email'].str.contains(search_term, case=False, na=False) |
            filtered_df['discprofile'].str.contains(search_term, case=False, na=False)
        )
        filtered_df = filtered_df[mask]
    
    if profile_filter != "All":
        filtered_df = filtered_df[filtered_df['discprofile'] == profile_filter]
    
    # Display table
    display_cols = ['full_name', 'email', 'phone', 'discprofile', 'discsales', 'leadership_style', 'company_id']
    valid_cols = [col for col in display_cols if col in filtered_df.columns]
    
    st.dataframe(
        filtered_df[valid_cols],
        use_container_width=True,
        height=400,
        column_config={
            "full_name": st.column_config.TextColumn("Name", width="medium"),
            "email": st.column_config.TextColumn("Email", width="medium"),
            "phone": st.column_config.TextColumn("Phone", width="small"),
            "discprofile": st.column_config.TextColumn("DISC", width="small"),
        }
    )
    
    st.caption(f"Showing {len(filtered_df)} of {len(df)} contacts")

# --- Advanced Analytics Page ---

def show_advanced_analytics():
    st.header("🔬 Advanced Analytics & Insights")
    df = st.session_state['df']
    
    if df.empty:
        st.info("No data available for analytics. Please add contacts first.")
        return
    
    # Analytics tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Distribution Analysis", "🔗 Correlation Insights", "📈 Trends & Patterns", "🎯 Recommendations"])
    
    with tab1:
        st.subheader("DISC Distribution Analysis")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Bar chart with counts
            profile_counts = df['discprofile'].value_counts().sort_index()
            fig_bar = px.bar(
                x=profile_counts.index,
                y=profile_counts.values,
                labels={'x': 'DISC Profile', 'y': 'Count'},
                title='Contact Count by DISC Type',
                color=profile_counts.index,
                color_discrete_map={p: DISC_ATTRIBUTES[p]['color'] for p in DISC_PROFILES}
            )
            fig_bar.update_layout(showlegend=False, height=400)
            st.plotly_chart(fig_bar, use_container_width=True)
        
        with col2:
            # Statistical summary
            st.markdown("### 📊 Statistical Summary")
            st.write(f"**Total Contacts:** {len(df)}")
            st.write(f"**Most Common Type:** {profile_counts.idxmax()} ({profile_counts.max()} contacts)")
            st.write(f"**Least Common Type:** {profile_counts.idxmin()} ({profile_counts.min()} contacts)")
            st.write(f"**Balance Score:** {calculate_team_dynamics_score(df)}/100")
            
            st.markdown("### 📈 Distribution Balance")
            for profile in DISC_PROFILES:
                count = profile_counts.get(profile, 0)
                percentage = (count / len(df) * 100) if len(df) > 0 else 0
                st.progress(percentage / 100, text=f"{profile}: {count} contacts ({percentage:.1f}%)")
    
    with tab2:
        st.subheader("Correlation & Relationship Insights")
        
        # DISC vs Leadership Style heatmap
        heatmap_fig = create_combination_heatmap(df)
        if heatmap_fig:
            st.plotly_chart(heatmap_fig, use_container_width=True)
        else:
            st.info("Not enough data for correlation analysis. Add more contacts with leadership styles.")
        
        # Additional correlations
        if 'discsales' in df.columns:
            st.markdown("### Sales Profile Distribution by DISC Type")
            sales_by_disc = df.groupby(['discprofile', 'discsales']).size().reset_index(name='count')
            if not sales_by_disc.empty:
                fig_sales = px.sunburst(
                    sales_by_disc,
                    path=['discprofile', 'discsales'],
                    values='count',
                    title='DISC and Sales Profile Hierarchy'
                )
                st.plotly_chart(fig_sales, use_container_width=True)
    
    with tab3:
        st.subheader("Trends & Patterns")
        
        # Top communication styles
        if 'disc_communiction' in df.columns:
            st.markdown("### 💬 Communication Style Analysis")
            comm_styles = df['disc_communiction'].value_counts().head(5)
            if not comm_styles.empty:
                fig_comm = px.bar(
                    x=comm_styles.values,
                    y=comm_styles.index,
                    orientation='h',
                    title='Top 5 Communication Styles',
                    labels={'x': 'Count', 'y': 'Style'}
                )
                st.plotly_chart(fig_comm, use_container_width=True)
        
        # Leadership styles
        if 'leadership_style' in df.columns:
            st.markdown("### 👔 Leadership Style Distribution")
            leadership_styles = df['leadership_style'].value_counts().head(5)
            if not leadership_styles.empty:
                fig_lead = px.pie(
                    values=leadership_styles.values,
                    names=leadership_styles.index,
                    title='Top 5 Leadership Styles'
                )
                st.plotly_chart(fig_lead, use_container_width=True)
    
    with tab4:
        st.subheader("🎯 AI-Powered Recommendations")
        
        # Team balance recommendations
        team_score = calculate_team_dynamics_score(df)
        
        st.markdown("### Team Composition Recommendations")
        
        if team_score < 50:
            st.warning("⚠️ Your team composition is imbalanced. Consider recruiting more diverse DISC profiles.")
        elif team_score < 75:
            st.info("ℹ️ Your team has moderate balance. Look for opportunities to diversify further.")
        else:
            st.success("✅ Excellent team balance! You have good DISC diversity.")
        
        # Specific recommendations
        profile_counts = df['discprofile'].value_counts()
        ideal_count = len(df) / 4
        
        st.markdown("### 📋 Hiring Recommendations")
        for profile in DISC_PROFILES:
            count = profile_counts.get(profile, 0)
            diff = ideal_count - count
            
            if diff > 2:
                st.markdown(f"""
                - **{profile} - {DISC_ATTRIBUTES[profile]['name']}**: You have {int(count)} contacts, but ideally should have {int(ideal_count)}. 
                  Consider recruiting **{int(diff)} more {profile}-type** individuals.
                """)

# --- Team Insights Page ---

def show_team_insights():
    st.header("👥 Team Dynamics & Insights")
    df = st.session_state['df']
    
    if df.empty:
        st.info("No team data available yet.")
        return
    
    # Team composition overview
    st.subheader("🎯 Team Composition Overview")
    
    profile_counts = df['discprofile'].value_counts()
    
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        # Donut chart
        fig_donut = go.Figure(data=[go.Pie(
            labels=[f"{p} ({DISC_ATTRIBUTES[p]['name']})" for p in profile_counts.index],
            values=profile_counts.values,
            hole=.5,
            marker=dict(colors=[DISC_ATTRIBUTES[p]['color'] for p in profile_counts.index])
        )])
        fig_donut.update_layout(title='Team DISC Composition', height=400)
        st.plotly_chart(fig_donut, use_container_width=True)
    
    with col2:
        st.markdown("### 🏆 Strengths")
        for profile, count in profile_counts.items():
            percentage = (count / len(df) * 100)
            if percentage > 30:
                st.success(f"**{profile}**: {int(percentage)}%")
                st.caption(f"{DISC_DETAILS[profile]['strengths'][0]}")
    
    with col3:
        st.markdown("### ⚠️ Gaps")
        for profile in DISC_PROFILES:
            count = profile_counts.get(profile, 0)
            percentage = (count / len(df) * 100) if len(df) > 0 else 0
            if percentage < 15:
                st.warning(f"**{profile}**: {int(percentage)}%")
                st.caption("Consider hiring")
    
    st.markdown("---")
    
    # Detailed profile analysis
    st.subheader("📖 Detailed DISC Profile Analysis")
    
    selected_profile = st.selectbox("Select DISC Profile to Analyze", DISC_PROFILES)
    
    if selected_profile:
        profile_data = DISC_DETAILS[selected_profile]
        profile_df = df[df['discprofile'] == selected_profile]
        
        col_a, col_b = st.columns([1, 2])
        
        with col_a:
            st.markdown(f"""
            <div style='background: {DISC_ATTRIBUTES[selected_profile]['color']}; padding: 2rem; border-radius: 15px; color: white; text-align: center;'>
                <h1 style='font-size: 4rem; margin: 0;'>{selected_profile}</h1>
                <h3 style='margin: 0.5rem 0;'>{DISC_ATTRIBUTES[selected_profile]['name']}</h3>
                <p style='margin: 0;'>{DISC_ATTRIBUTES[selected_profile]['subtitle']}</p>
                <hr style='border: 2px solid white; margin: 1.5rem 0;'>
                <h2 style='margin: 0; font-size: 3rem;'>{len(profile_df)}</h2>
                <p style='margin: 0;'>Team Members</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col_b:
            tab_str, tab_chal, tab_mot, tab_fear = st.tabs(["💪 Strengths", "⚠️ Challenges", "🎯 Motivators", "😰 Fears"])
            
            with tab_str:
                st.markdown("### Key Strengths")
                for strength in profile_data['strengths']:
                    st.markdown(f"- ✅ {strength}")
            
            with tab_chal:
                st.markdown("### Potential Challenges")
                for challenge in profile_data['challenges']:
                    st.markdown(f"- ⚠️ {challenge}")
            
            with tab_mot:
                st.markdown("### What Motivates Them")
                for motivator in profile_data['motivators']:
                    st.markdown(f"- 🎯 {motivator}")
            
            with tab_fear:
                st.markdown("### Common Fears")
                for fear in profile_data['fears']:
                    st.markdown(f"- 😰 {fear}")
        
        # List of team members with this profile
        if not profile_df.empty:
            st.markdown("---")
            st.markdown(f"### 👥 Team Members with {selected_profile} Profile")
            
            display_cols = ['full_name', 'email', 'phone', 'leadership_style', 'team_dynamics']
            valid_cols = [col for col in display_cols if col in profile_df.columns]
            
            st.dataframe(profile_df[valid_cols], use_container_width=True, height=300)


# --- Profile Explorer Page ---

def show_profile_explorer():
    st.header("🔍 Individual Profile Explorer")
    df = st.session_state['df']
    
    if df.empty:
        st.info("No profiles to explore yet.")
        return
    
    # Select individual
    contact_list = df['full_name'].tolist()
    selected_contact = st.selectbox("Select a contact to view full profile", contact_list)
    
    if selected_contact:
        contact_data = df[df['full_name'] == selected_contact].iloc[0]
        
        # Header with profile info
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col1:
            disc_profile = contact_data.get('discprofile', 'N/A')
            if disc_profile in DISC_ATTRIBUTES:
                st.markdown(f"""
                <div style='background: {DISC_ATTRIBUTES[disc_profile]['color']}; padding: 2rem; border-radius: 15px; color: white; text-align: center;'>
                    <h1 style='font-size: 5rem; margin: 0;'>{disc_profile}</h1>
                    <h4 style='margin: 0.5rem 0;'>{DISC_ATTRIBUTES[disc_profile]['name']}</h4>
                </div>
                """, unsafe_allow_html=True)
        
        with col2:
            st.markdown(f"### {contact_data.get('prefix', '')} {contact_data.get('full_name', 'N/A')}")
            st.markdown(f"**Email:** {contact_data.get('email', 'N/A')}")
            st.markdown(f"**Phone:** {contact_data.get('phone', 'N/A')}")
            st.markdown(f"**Company:** {contact_data.get('company_id', 'N/A')}")
        
        with col3:
            st.metric("DISC Profile", disc_profile)
            st.metric("Sales Profile", contact_data.get('discsales', 'N/A'))
        
        st.markdown("---")
        
        # Detailed information tabs
        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "💬 Communication", 
            "👔 Leadership", 
            "👥 Team Dynamics",
            "⚔️ Conflict Resolution",
            "📊 Complete Profile"
        ])
        
        with tab1:
            st.subheader("Communication Style")
            comm_style = contact_data.get('disc_communiction', 'No data available')
            st.markdown(comm_style if comm_style else "No communication style data available")
        
        with tab2:
            st.subheader("Leadership Approach")
            leadership = contact_data.get('leadership_style', 'No data available')
            st.markdown(leadership if leadership else "No leadership style data available")
        
        with tab3:
            st.subheader("Team Dynamics Contribution")
            team_dyn = contact_data.get('team_dynamics', 'No data available')
            st.markdown(team_dyn if team_dyn else "No team dynamics data available")
        
        with tab4:
            st.subheader("Conflict Resolution Approach")
            conflict = contact_data.get('conflict_resolution', 'No data available')
            st.markdown(conflict if conflict else "No conflict resolution data available")
        
        with tab5:
            st.subheader("Complete Profile Data")
            
            # Display all available fields
            profile_sections = {
                "Customer Service": contact_data.get('customer_service_approach', ''),
                "Decision Making": contact_data.get('decision-making_style', ''),
                "Workplace Behavior": contact_data.get('workplace_behavior', ''),
                "Hiring Fit": contact_data.get('hiring_and_recruitment', ''),
                "Coaching & Development": contact_data.get('_coaching_and_development', '')
            }
            
            for section, content in profile_sections.items():
                if content:
                    with st.expander(f"📋 {section}", expanded=False):
                        st.markdown(content)

# --- Add New Contact Page (Enhanced) ---

def add_new_contact():
    st.header("➕ Add New Contact")
    
    st.markdown("""
    <div style='background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 1rem; border-radius: 10px; color: white; margin-bottom: 2rem;'>
        <h4 style='margin: 0;'>📝 Add a comprehensive DISC profile for a new contact</h4>
        <p style='margin: 0.5rem 0 0 0; font-size: 0.9rem;'>Fill in as much detail as possible for better insights and analytics</p>
    </div>
    """, unsafe_allow_html=True)
    
    with st.form("add_contact_form", clear_on_submit=True):
        # Personal Information
        st.markdown("### 👤 Personal Information")
        col1, col2, col3, col4 = st.columns([1, 2, 2, 2])
        
        prefix = col1.selectbox("Prefix", ["", "Mr.", "Mrs.", "Ms.", "Dr.", "Prof."])
        first_name = col2.text_input("First Name *", placeholder="John")
        last_name = col3.text_input("Last Name *", placeholder="Doe")
        email = col4.text_input("Email *", placeholder="john.doe@example.com")
        
        col5, col6, col7 = st.columns(3)
        phone = col5.text_input("Phone", placeholder="+1-555-123-4567")
        company_id = col6.text_input("Company", placeholder="Acme Corp")
        date_of_birth = col7.date_input("Date of Birth", value=None)
        
        # Address Information
        with st.expander("📍 Address Information (Optional)", expanded=False):
            col_a1, col_a2 = st.columns(2)
            address_line_1 = col_a1.text_input("Address Line 1")
            address_line_2 = col_a2.text_input("Address Line 2")
            
            col_a3, col_a4, col_a5, col_a6 = st.columns(4)
            city = col_a3.text_input("City")
            state = col_a4.text_input("State")
            postal_code = col_a5.text_input("Postal Code")
            country = col_a6.text_input("Country", value="USA")
        
        st.markdown("---")
        
        # DISC Profile Section
        st.markdown("### 🎯 DISC Profile Assessment")
        
        col_d1, col_d2 = st.columns(2)
        
        with col_d1:
            discprofile = st.selectbox(
                "Primary DISC Profile *",
                options=DISC_PROFILES,
                format_func=lambda x: f"{x} - {DISC_ATTRIBUTES[x]['name']} ({DISC_ATTRIBUTES[x]['subtitle']})"
            )
            
            # Show profile details
            if discprofile:
                st.info(f"**{DISC_ATTRIBUTES[discprofile]['name']}**: {DISC_ATTRIBUTES[discprofile]['subtitle']}")
        
        with col_d2:
            discsales = st.text_input(
                "Sales Sub-Profile",
                placeholder="e.g., High Performer, Relationship Builder, Analytical Closer"
            )
        
        st.markdown("---")
        
        # Detailed DISC Analysis
        st.markdown("### 📝 Detailed DISC Analysis")
        st.caption("Provide in-depth analysis for each category. The more detail, the better the insights!")
        
        col_left, col_right = st.columns(2)
        
        with col_left:
            disc_communiction = st.text_area(
                "💬 Communication Style Analysis",
                placeholder="Describe how this person communicates, expresses ideas, listens, and gives feedback...",
                height=200,
                help="Analyze their communication patterns, preferred methods, and interaction style"
            )
            
            leadership_style = st.text_area(
                "👔 Leadership Style & Approach",
                placeholder="Describe their leadership approach, how they motivate others, set expectations...",
                height=200,
                help="Document their leadership philosophy, management style, and team guidance approach"
            )
            
            team_dynamics = st.text_area(
                "👥 Team Dynamics Contribution",
                placeholder="How do they contribute to team collaboration, morale, and productivity...",
                height=200,
                help="Analyze their role in team settings and impact on group dynamics"
            )
            
            conflict_resolution = st.text_area(
                "⚔️ Conflict Resolution Approach",
                placeholder="Describe how they handle disagreements, tension, and seek resolution...",
                height=200,
                help="Document their conflict management style and resolution strategies"
            )
            
            customer_service_approach = st.text_area(
                "🤝 Customer Service Strategy",
                placeholder="How do they approach customer interactions and service delivery...",
                height=200,
                help="Analyze their customer service philosophy and client relationship management"
            )
        
        with col_right:
            decision_making_style = st.text_area(
                "🧠 Decision-Making Process",
                placeholder="Describe their decision-making approach, speed, and considerations...",
                height=200,
                help="Document how they analyze situations and make choices"
            )
            
            workplace_behavior = st.text_area(
                "💼 Workplace Behavior Patterns",
                placeholder="Detail their work habits, productivity patterns, and professional conduct...",
                height=200,
                help="Analyze their day-to-day work behavior and professional characteristics"
            )
            
            hiring_and_recruitment = st.text_area(
                "🎯 Hiring & Recruitment Fit",
                placeholder="What roles and environments are they best suited for...",
                height=200,
                help="Assess their ideal role fit and recruitment considerations"
            )
            
            coaching_and_development = st.text_area(
                "📈 Coaching & Development Plan",
                placeholder="Recommend coaching strategies and development opportunities...",
                height=200,
                help="Outline personalized growth and development recommendations"
            )
            
            # Additional fields
            timezone = st.text_input("🌍 Timezone", placeholder="America/New_York")
            source = st.text_input("📊 Source", placeholder="e.g., LinkedIn, Referral, Event")
        
        st.markdown("---")
        
        # Submit button
        col_submit1, col_submit2, col_submit3 = st.columns([1, 2, 1])
        
        with col_submit2:
            submitted = st.form_submit_button("➕ Add Contact to Live Google Sheet", use_container_width=True)
        
        if submitted:
            if not first_name or not last_name or not email:
                st.error("❌ First Name, Last Name, and Email are required fields.")
            else:
                new_id = str(uuid.uuid4())
                
                new_contact = {
                    'id': new_id,
                    'prefix': prefix,
                    'first_name': first_name,
                    'last_name': last_name,
                    'full_name': f"{first_name} {last_name}",
                    'email': email,
                    'phone': phone,
                    'timezone': timezone,
                    'address_line_1': address_line_1,
                    'address_line_2': address_line_2,
                    'city': city,
                    'state': state,
                    'postal_code': postal_code,
                    'country': country,
                    'ip': '',
                    'source': source,
                    'date_of_birth': str(date_of_birth) if date_of_birth else '',
                    'company_id': company_id,
                    'discprofile': discprofile,
                    'discsales': discsales,
                    'disc_communiction': disc_communiction,
                    'leadership_style': leadership_style,
                    'team_dynamics': team_dynamics,
                    'conflict_resolution': conflict_resolution,
                    'customer_service_approach': customer_service_approach,
                    'decision-making_style': decision_making_style,
                    'workplace_behavior': workplace_behavior,
                    'hiring_and_recruitment': hiring_and_recruitment,
                    '_coaching_and_development': coaching_and_development,
                }
                
                if save_new_row(st.session_state['worksheet'], new_contact):
                    st.success(f"✅ Contact '{new_contact['full_name']}' added successfully to the live Google Sheet!")
                    st.balloons()
                    st.session_state['page'] = 'Enhanced Dashboard'
                    st.rerun()

# --- Edit/Delete Contact Page ---

def show_edit_delete_contact():
    st.header("✏️ Edit or Delete Contact")
    df = st.session_state['df']

    if df.empty:
        st.info("No contacts to edit or delete.")
        return

    contact_options = df['full_name'].tolist()
    selected_name = st.selectbox("🔍 Select Contact to Edit/Delete", options=contact_options)

    if selected_name:
        selected_contact_row = df[df['full_name'] == selected_name].iloc[0]
        selected_id = selected_contact_row.name
        gsheet_row_index = selected_contact_row['gsheet_row']
        
        st.markdown(f"""
        <div style='background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 1rem; border-radius: 10px; color: white; margin-bottom: 2rem;'>
            <h3 style='margin: 0;'>Editing: {selected_name}</h3>
            <p style='margin: 0.5rem 0 0 0;'>Make changes below and click Update to save to Google Sheets</p>
        </div>
        """, unsafe_allow_html=True)

        with st.form("edit_contact_form"):
            # Personal Information
            st.markdown("### 👤 Personal Information")
            col1, col2, col3, col4 = st.columns([1, 2, 2, 2])
            
            prefix = col1.selectbox("Prefix", ["", "Mr.", "Mrs.", "Ms.", "Dr.", "Prof."], 
                                   index=["", "Mr.", "Mrs.", "Ms.", "Dr.", "Prof."].index(selected_contact_row.get('prefix', '')) if selected_contact_row.get('prefix', '') in ["", "Mr.", "Mrs.", "Ms.", "Dr.", "Prof."] else 0)
            first_name = col2.text_input("First Name *", value=selected_contact_row.get('first_name', ''))
            last_name = col3.text_input("Last Name *", value=selected_contact_row.get('last_name', ''))
            email = col4.text_input("Email *", value=selected_contact_row.get('email', ''))
            
            col5, col6 = st.columns(2)
            phone = col5.text_input("Phone", value=selected_contact_row.get('phone', ''))
            company_id = col6.text_input("Company", value=selected_contact_row.get('company_id', ''))
            
            st.markdown("### 🎯 DISC Profile")
            col_d1, col_d2 = st.columns(2)
            
            current_disc_index = DISC_PROFILES.index(selected_contact_row.get('discprofile', 'D')) if selected_contact_row.get('discprofile') in DISC_PROFILES else 0
            discprofile = col_d1.selectbox(
                "DISC Profile", 
                options=DISC_PROFILES, 
                index=current_disc_index, 
                format_func=lambda x: f"{x} - {DISC_ATTRIBUTES[x]['name']}"
            )
            discsales = col_d2.text_input("Sales Sub-Profile", value=selected_contact_row.get('discsales', ''))
            
            st.markdown("---")
            st.markdown("### 📝 Detailed DISC Analysis")
            
            col_left, col_right = st.columns(2)
            
            with col_left:
                disc_communiction = st.text_area("Communication Style", value=selected_contact_row.get('disc_communiction', ''), height=150)
                leadership_style = st.text_area("Leadership Style", value=selected_contact_row.get('leadership_style', ''), height=150)
                team_dynamics = st.text_area("Team Dynamics", value=selected_contact_row.get('team_dynamics', ''), height=150)
                conflict_resolution = st.text_area("Conflict Resolution", value=selected_contact_row.get('conflict_resolution', ''), height=150)
            
            with col_right:
                customer_service_approach = st.text_area("Customer Service Approach", value=selected_contact_row.get('customer_service_approach', ''), height=150)
                decision_making_style = st.text_area("Decision-Making Style", value=selected_contact_row.get('decision-making_style', ''), height=150)
                workplace_behavior = st.text_area("Workplace Behavior", value=selected_contact_row.get('workplace_behavior', ''), height=150)
                hiring_and_recruitment = st.text_area("Hiring & Recruitment", value=selected_contact_row.get('hiring_and_recruitment', ''), height=150)
                coaching_and_development = st.text_area("Coaching & Development", value=selected_contact_row.get('_coaching_and_development', ''), height=150)
            
            submitted = st.form_submit_button("💾 Update Contact in Live Sheet", use_container_width=True)
            
            if submitted:
                if not first_name or not last_name or not email:
                    st.error("First Name, Last Name, and Email are required fields.")
                else:
                    updated_contact = {
                        'id': selected_id,
                        'prefix': prefix,
                        'first_name': first_name,
                        'last_name': last_name,
                        'full_name': f"{first_name} {last_name}",
                        'email': email,
                        'phone': phone,
                        'discprofile': discprofile,
                        'discsales': discsales,
                        'disc_communiction': disc_communiction,
                        'leadership_style': leadership_style,
                        'team_dynamics': team_dynamics,
                        'conflict_resolution': conflict_resolution,
                        'customer_service_approach': customer_service_approach,
                        'decision-making_style': decision_making_style,
                        'workplace_behavior': workplace_behavior,
                        'hiring_and_recruitment': hiring_and_recruitment,
                        '_coaching_and_development': coaching_and_development,
                        **{col: selected_contact_row.get(col, '') for col in df.columns if col not in updated_contact}
                    }
                    
                    if update_existing_row(st.session_state['worksheet'], gsheet_row_index, updated_contact):
                        st.success(f"✅ Contact '{updated_contact['full_name']}' updated successfully!")
                        st.session_state['page'] = 'Enhanced Dashboard'
                        st.rerun()

        st.markdown("---")
        st.markdown("### 🗑️ Danger Zone")
        
        col_del1, col_del2, col_del3 = st.columns([1, 2, 1])
        
        with col_del2:
            if st.button(f"🗑️ Permanently Delete {selected_name}", use_container_width=True, help="This action cannot be undone!"):
                if delete_existing_row(st.session_state['worksheet'], gsheet_row_index):
                    st.warning(f"Contact '{selected_name}' has been deleted from the live Google Sheet.")
                    st.session_state['page'] = 'Enhanced Dashboard'
                    st.rerun()

# --- Reports & Export Page ---

def show_reports_export():
    st.header("📈 Reports & Data Export")
    df = st.session_state['df']
    
    if df.empty:
        st.info("No data available for export.")
        return
    
    st.markdown("### 📊 Generate Reports")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### 📄 Export Options")
        
        export_format = st.selectbox("Select Export Format", ["CSV", "Excel (XLSX)", "JSON"])
        
        if st.button("⬇️ Download Full Dataset", use_container_width=True):
            if export_format == "CSV":
                csv = df.to_csv(index=True)
                st.download_button(
                    label="Download CSV",
                    data=csv,
                    file_name=f"disc_crm_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            elif export_format == "Excel (XLSX)":
                st.info("Excel export requires additional setup. CSV format recommended.")
            elif export_format == "JSON":
                json_data = df.to_json(orient='records', indent=2)
                st.download_button(
                    label="Download JSON",
                    data=json_data,
                    file_name=f"disc_crm_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )
    
    with col2:
        st.markdown("#### 📋 Summary Report")
        
        st.metric("Total Contacts", len(df))
        st.metric("Data Completeness", f"{(df.notna().sum().sum() / (len(df) * len(df.columns)) * 100):.1f}%")
        st.metric("Last Updated", datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    
    st.markdown("---")
    
    # Summary statistics
    st.markdown("### 📊 Summary Statistics")
    
    tab1, tab2, tab3 = st.tabs(["DISC Distribution", "Field Analysis", "Data Quality"])
    
    with tab1:
        profile_counts = df['discprofile'].value_counts()
        st.bar_chart(profile_counts)
    
    with tab2:
        st.markdown("**Field Completion Rates:**")
        completion_rates = (df.notna().sum() / len(df) * 100).sort_values(ascending=False)
        
        for field, rate in completion_rates.items():
            st.progress(rate / 100, text=f"{field}: {rate:.1f}%")
    
    with tab3:
        st.markdown("**Data Quality Metrics:**")
        st.write(f"- **Complete Records:** {df.notna().all(axis=1).sum()} of {len(df)}")
        st.write(f"- **Missing Values:** {df.isna().sum().sum()} total")
        st.write(f"- **Duplicate Emails:** {df['email'].duplicated().sum() if 'email' in df.columns else 0}")

# --- Main App Router ---

if st.session_state['worksheet']:
    page = st.session_state['page']
    
    if page == 'Enhanced Dashboard':
        show_enhanced_dashboard()
    elif page == 'Advanced Analytics':
        show_advanced_analytics()
    elif page == 'Team Insights':
        show_team_insights()
    elif page == 'Profile Explorer':
        show_profile_explorer()
    elif page == 'Add New Contact':
        add_new_contact()
    elif page == 'Edit/Delete Contact':
        show_edit_delete_contact()
    elif page == 'Reports & Export':
        show_reports_export()
