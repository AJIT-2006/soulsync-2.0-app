import os
import streamlit as st
from database import (
    setup_database, register_user, login_user, save_entry, get_entries,
    get_user_theme, save_user_theme, export_user_data
)

st.set_page_config(page_title="SoulSync 2.0", page_icon="🧠", layout="wide")
setup_database()

def get_secret(name, default=""):
    try:
        return str(st.secrets.get(name, os.getenv(name, default)))
    except Exception:
        return os.getenv(name, default)

@st.cache_resource
def load_emotion_model():
    import json
    import joblib

    model_dir = os.path.join(os.path.dirname(__file__), "models")

    classifier = joblib.load(os.path.join(model_dir, "emotion_classifier.pkl"))
    vectorizer = joblib.load(os.path.join(model_dir, "tfidf_vectorizer.pkl"))
    labels = joblib.load(os.path.join(model_dir, "emotion_labels.pkl"))

    with open(os.path.join(model_dir, "class_thresholds.json"), "r", encoding="utf-8") as f:
        thresholds = json.load(f)

    return classifier, vectorizer, labels, thresholds


def analyze_emotion(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Please enter some text.")

    classifier, vectorizer, labels, thresholds = load_emotion_model()

    probabilities = classifier.predict_proba(
        vectorizer.transform([text.strip()])
    )[0]

    detected = []

    for label, probability in zip(labels, probabilities):
        label = str(label)
        threshold = float(thresholds.get(label, 0.20))
        score = float(probability)

        if score >= threshold:
            detected.append({
                "emotion": label,
                "confidence": round(score, 4),
                "threshold": threshold,
                "detected": True
            })

    detected.sort(key=lambda item: item["confidence"], reverse=True)

    return {"detected_emotions": detected}
EMOTION_SUPPORT = {
    "sadness": ["Give yourself permission to feel what you are feeling.", "Talk to someone you trust instead of isolating yourself.", "Try a short walk or a small activity you usually enjoy."],
    "grief": ["Don't rush yourself to feel better.", "Share memories with someone you trust if that feels helpful.", "Take care of basic needs like food, water and rest."],
    "anger": ["Pause before responding.", "Take a few slow breaths and step away if possible.", "Write down what triggered the anger and what you need."],
    "fear": ["Identify what is within your control.", "Break the situation into smaller steps.", "Talk through your concerns with someone you trust."],
    "nervousness": ["Try slow breathing for a couple of minutes.", "Focus on one manageable task at a time.", "Prepare for the situation rather than imagining every outcome."],
    "loneliness": ["Reach out to one person, even with a simple message.", "Spend some time in a shared or social environment.", "Consider joining an activity around an interest you enjoy."],
    "disappointment": ["Give yourself time to process what happened.", "Separate what you expected from what actually happened.", "Choose one small action you can take next."],
    "confusion": ["Write down what is confusing you.", "Separate facts from assumptions.", "Focus on the next decision instead of solving everything."],
    "joy": ["Notice what contributed to this positive feeling.", "Share your happiness with someone you care about.", "Make time for activities that bring you joy."],
    "gratitude": ["Write down three things you appreciate today.", "Consider expressing appreciation to someone.", "Remember what helped create this positive moment."],
    "excitement": ["Capture your ideas.", "Turn your excitement into one achievable action.", "Enjoy the moment without unnecessary pressure."],
    "neutral": ["Check in with yourself.", "Notice your energy, thoughts and physical needs.", "Choose one small activity that supports your wellbeing."]
}
DEFAULT_SUPPORT = ["Take a moment to understand what you need right now.", "Write down what happened and how it made you feel.", "Consider talking with someone you trust."]

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "username" not in st.session_state:
    st.session_state.username = ""

def apply_style(theme):
    if theme == "light":
        bg, fg = "#f4f5fa", "#20243a"
    else:
        bg, fg = "linear-gradient(135deg,#090d1c,#15102a)", "white"
    st.markdown(f"""
    <style>
    .stApp {{ background: {bg}; color: {fg}; }}
    h1,h2,h3 {{ color: #e8c878 !important; }}
    .stButton button {{ background: linear-gradient(90deg,#b78b35,#e8c878); color:#111; border-radius:10px; border:0; font-weight:bold; }}
    </style>
    """, unsafe_allow_html=True)

if not st.session_state.logged_in:
    apply_style("dark")
    st.title("🧠 SoulSync 2.0")
    st.caption("Understand your emotions. Understand yourself.")
    login_tab, signup_tab = st.tabs(["Login", "Create Account"])
    with login_tab:
        u = st.text_input("Username", key="login_username")
        p = st.text_input("Password", type="password", key="login_password")
        if st.button("Login", key="login_btn"):
            if login_user(u, p):
                st.session_state.logged_in = True
                st.session_state.username = u.strip()
                st.session_state.theme = get_user_theme(u.strip())
                st.rerun()
            else:
                st.error("Incorrect username or password.")
    with signup_tab:
        nu = st.text_input("Choose username", key="new_username")
        np = st.text_input("Choose password", type="password", key="new_password")
        cp = st.text_input("Confirm password", type="password", key="confirm_password")
        if st.button("Create Account", key="signup_btn"):
            if np != cp:
                st.error("Passwords do not match.")
            else:
                ok, msg = register_user(nu, np)
                (st.success if ok else st.error)(msg)
    st.stop()

username = st.session_state.username
theme = st.session_state.get("theme", get_user_theme(username))
apply_style(theme)

with st.sidebar:
    st.title("SoulSync 2.0")
    st.write(f"Welcome, {username}")
    theme_choice = st.selectbox("App Theme", ["Dark", "Light"], index=0 if theme == "dark" else 1)
    if theme_choice.lower() != theme:
        save_user_theme(username, theme_choice.lower())
        st.session_state.theme = theme_choice.lower()
        st.rerun()
    st.download_button(
        "Download My Data",
        data=export_user_data(username),
        file_name="soulsync_my_data.csv",
        mime="text/csv"
    )
    page = st.radio("Navigation", ["Dashboard", "Emotion Analysis", "Mood Tracker", "My Journal", "Insights"])
    if st.button("Logout"):
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.pop("theme", None)
        st.rerun()

if page == "Dashboard":
    st.title("Your Emotional Space")
    entries = get_entries(username)
    c1, c2 = st.columns(2)
    c1.metric("Total reflections", len(entries))
    c2.metric("Journal entries", len(get_entries(username, "journal")))
    st.subheader("Recent activity")
    if entries:
        for content, result, created in entries[:5]:
            with st.container(border=True):
                st.caption(created)
                st.write(content[:250])
                if result:
                    st.write(result)
    else:
        st.info("Your journey starts with your first reflection.")

elif page == "Emotion Analysis":
    st.title("Emotion Analysis")
    st.write("Write what is on your mind. There are no right or wrong answers.")
    text = st.text_area("How are you feeling?", height=180, placeholder="Tell SoulSync what happened and how you feel...")
    if st.button("Understand My Emotions"):
        if len(text.strip()) < 5:
            st.warning("Please write a little more.")
        else:
            try:
                with st.spinner("Understanding your text..."):
                    predictions = analyze_emotion(text)
                if not predictions:
                    st.info("The model could not identify a strong emotion with its current thresholds.")
                    result_text = "No emotion passed the model thresholds."
                else:
                    st.subheader("Detected emotional signals")
                    for item in predictions[:5]:
                        emotion = str(item.get("emotion", "unknown"))
                        score = float(item.get("confidence", item.get("score", 0)))
                        st.write(f"**{emotion.title()}**")
                        st.progress(max(0.0, min(1.0, score)))
                    result_text = ", ".join(str(x.get("emotion", "")) for x in predictions)
                st.subheader("Your SoulSync Recommendations")
                if predictions:
                    for item in predictions[:3]:
                        emotion = str(item.get("emotion", "")).lower()
                        st.markdown(f"### {emotion.title()}")
                        for advice in EMOTION_SUPPORT.get(emotion, DEFAULT_SUPPORT):
                            st.write("• " + advice)
                else:
                    st.info("No strong emotion detected. Try writing more.")
                st.caption("General wellbeing suggestions, not medical advice.")
                save_entry(username, "analysis", text, result_text)
                st.caption("Experimental text-model predictions, not a diagnosis or a complete understanding of your feelings.")
            except Exception as exc:
                st.error("Emotion analysis service is not available.")
                st.code(str(exc))

elif page == "Mood Tracker":
    st.title("Mood Tracker")
    mood = st.selectbox("Choose your mood", ["Happy", "Calm", "Excited", "Sad", "Anxious", "Angry", "Lonely", "Confused", "Tired", "Neutral"])
    note = st.text_area("Anything you want to add?")
    if st.button("Save Mood"):
        save_entry(username, "mood", mood + (": " + note if note else ""))
        st.success("Your mood entry has been saved.")
    st.subheader("Mood history")
    for content, _, created in get_entries(username, "mood", 20):
        st.write(f"**{content}**")
        st.caption(created)

elif page == "My Journal":
    st.title("My Journal")
    journal_text = st.text_area("Your thoughts", height=220)
    if st.button("Save Journal Entry"):
        if journal_text.strip():
            save_entry(username, "journal", journal_text)
            st.success("Journal entry saved.")
        else:
            st.warning("Write something before saving.")
    st.subheader("Previous entries")
    for content, _, created in get_entries(username, "journal"):
        with st.expander(created):
            st.write(content)

elif page == "Insights":
    st.title("Your Insights")
    entries = get_entries(username, "mood", 30)
    if not entries:
        st.info("Add mood entries to start seeing your history.")
    else:
        st.subheader("Your recent moods")
        for content, _, created in entries:
            st.write(f"• {content}")
            st.caption(created)

st.divider()
st.caption("SoulSync 2.0 | Experimental emotional wellness tool. Not a substitute for professional mental-health care.")
