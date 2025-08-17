import streamlit as st
import pickle
import pandas as pd
import requests
import bz2
import hashlib
import os
import random
from datetime import datetime

# ====== CONFIG ======
st.set_page_config(layout="wide", page_title="Movie Recommendation System ", page_icon="🎬")
TMDB_API_KEY = "00aa6edaaab30dca9f2b72e59f58e851"  # not used in this app but kept for future
OMDB_API_KEY = "a455bd9"
USER_FILE = "users.csv"
LOG_FILE = "logs.csv"

# ====== DATA LOAD ======
# Expecting movies.pkl and similarity.pkl.bz2 (or similarity.pkl as a fallback)
try:
    movies = pd.DataFrame(pickle.load(open('movies.pkl', 'rb')))
except Exception as e:
    st.error("Missing 'movies.pkl' or file is corrupted. Please place it in the app folder.")
    st.stop()

similarity = None
if os.path.exists('similarity.pkl.bz2'):
    try:
        with bz2.BZ2File('similarity.pkl.bz2', 'rb') as f:
            similarity = pickle.load(f)
    except Exception:
        st.error("Couldn't read 'similarity.pkl.bz2'. Ensure it's a valid pickle.bz2 file.")
        st.stop()
elif os.path.exists('similarity.pkl'):
    try:
        similarity = pickle.load(open('similarity.pkl', 'rb'))
    except Exception:
        st.error("Couldn't read 'similarity.pkl'.")
        st.stop()
else:
    st.error("Missing similarity file. Provide 'similarity.pkl.bz2' or 'similarity.pkl'.")
    st.stop()

# ====== QUOTES ======
QUOTES = [
    "May the Force be with you. – Star Wars",
    "I'm gonna make him an offer he can't refuse. – The Godfather",
    "Here's looking at you, kid. – Casablanca",
    "You talking to me? – Taxi Driver",
    "Just keep swimming. – Finding Nemo",
    "Why so serious? – The Dark Knight",
    "To infinity and beyond! – Toy Story",
    "I feel the need... the need for speed! – Top Gun",
    "Houston, we have a problem. – Apollo 13",
    "Life finds a way. – Jurassic Park"
]

# ====== UI HELPERS ======
def get_greeting(username: str) -> str:
    hour = datetime.now().hour
    if hour < 12:
        return f"🌅 Good Morning, {username}!"
    elif hour < 18:
        return f"☀️ Good Afternoon, {username}!"
    else:
        return f"🌙 Good Evening, {username}!"

def get_random_quote() -> str:
    return random.choice(QUOTES)

# ====== AUTH HELPERS ======
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def load_users() -> dict:
    if not os.path.exists(USER_FILE):
        return {}
    df = pd.read_csv(USER_FILE)
    return dict(zip(df['username'], df['password']))

def save_user(username: str, hashed_pw: str) -> None:
    new_user = pd.DataFrame([[username, hashed_pw]], columns=['username', 'password'])
    if os.path.exists(USER_FILE):
        new_user.to_csv(USER_FILE, mode='a', header=False, index=False)
    else:
        new_user.to_csv(USER_FILE, index=False)

def log_activity(username: str, movie: str) -> None:
    log_entry = pd.DataFrame([[username, movie, datetime.now().strftime("%Y-%m-%d %H:%M:%S")]],
                             columns=["username", "movie", "timestamp"])
    if os.path.exists(LOG_FILE):
        log_entry.to_csv(LOG_FILE, mode='a', header=False, index=False)
    else:
        log_entry.to_csv(LOG_FILE, index=False)

# ====== PAGES ======
def login_page():
    st.title("🔐 Login")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        users = load_users()
        if username in users and users[username] == hash_password(password):
            st.success("Login successful!")
            st.session_state.logged_in = True
            st.session_state.username = username
            st.session_state.is_admin = username == "admin"
            st.rerun(); return
        else:
            st.error("Invalid username or password")


def signup_page():
    st.title("📝 Sign Up")
    username = st.text_input("Choose a username")
    password = st.text_input("Choose a password", type="password")
    confirm = st.text_input("Confirm password", type="password")
    if st.button("Sign Up"):
        users = load_users()
        if username in users:
            st.warning("Username already exists.")
        elif password != confirm:
            st.warning("Passwords do not match.")
        elif not username or not password:
            st.warning("Fields cannot be empty.")
        else:
            save_user(username, hash_password(password))
            st.success("Account created! Please login.")
            st.session_state.page = "login"
            st.rerun(); return


def forgot_password_page():
    st.title("🔑 Forgot Password")
    username = st.text_input("Enter your username")
    new_password = st.text_input("New Password", type="password")
    confirm_password = st.text_input("Confirm New Password", type="password")
    if st.button("Reset Password"):
        users = load_users()
        if username not in users:
            st.error("Username does not exist.")
        elif not new_password or not confirm_password:
            st.warning("Please fill all fields.")
        elif new_password != confirm_password:
            st.warning("Passwords do not match.")
        else:
            df = pd.read_csv(USER_FILE)
            df.loc[df['username'] == username, 'password'] = hash_password(new_password)
            df.to_csv(USER_FILE, index=False)
            st.success("Password reset successful! Please login.")
            st.session_state.page = "login"
            st.rerun(); return


def admin_dashboard():
    st.title("🛠️ Admin Dashboard")

    st.subheader("👥 Registered Users")
    if os.path.exists(USER_FILE):
        df = pd.read_csv(USER_FILE)
        st.dataframe(df[['username']])
        st.markdown(f"**Total Users:** {len(df)}")
    else:
        st.warning("No users registered yet.")

    st.subheader("📊 Recommendation Logs")
    if os.path.exists(LOG_FILE):
        logs = pd.read_csv(LOG_FILE)
        st.dataframe(logs)
        st.markdown(f"**Total Logs:** {len(logs)}")
    else:
        st.info("No user activity logged yet.")

# ====== MOVIE FUNCTIONS ======
def fetch_movie_info(title: str):
    """Return (poster_url, imdb_rating, year)."""
    try:
        clean_title = title.split("(")[0].strip()
        url = f"http://www.omdbapi.com/?t={clean_title}&apikey={OMDB_API_KEY}"
        res = requests.get(url, timeout=10)
        if res.status_code == 200:
            data = res.json()
            poster = data.get('Poster') if data.get('Poster') != "N/A" else None
            rating = data.get('imdbRating', 'N/A')
            year = data.get('Year', 'N/A')
            return poster, rating, year
    except Exception:
        pass
    return None, 'N/A', 'N/A'


def fetch_trailer_link(title: str) -> str:
    search_query = title.replace(" ", "+") + "+official+trailer"
    return f"https://www.youtube.com/results?search_query={search_query}"


def recommend(movie: str):
    if movie not in movies['title'].values:
        return []
    idx = movies[movies['title'] == movie].index[0]
    distances = similarity[idx]
    movie_list = sorted(list(enumerate(distances)), reverse=True, key=lambda x: x[1])[1:11]
    return [(movies.iloc[i[0]].title, movies.iloc[i[0]].movie_id) for i in movie_list]

# ====== SESSION STATE ======
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'page' not in st.session_state:
    st.session_state.page = "login"

# ====== SIDEBAR (when logged out) ======
if not st.session_state.logged_in:
    choice = st.sidebar.selectbox("Choose Option", ["Login", "Sign Up", "Forgot Password"])
    if choice == "Login":
        login_page()
    elif choice == "Sign Up":
        signup_page()
    elif choice == "Forgot Password":
        forgot_password_page()
else:
    # ====== Logged-in Home ======
    st.title(f"🎬 Welcome, {st.session_state.username}!")

    # Top bar: Logout button on the right
    col_a, col_b = st.columns([6,1])
    with col_b:
        if st.button("Logout"):
            st.session_state.logged_in = False
            st.session_state.page = "login"
            st.rerun()

    # Greeting & Random Quote
    st.markdown(f"### {get_greeting(st.session_state.username)}")
    st.markdown(f"> 💬 *{get_random_quote()}*")

    # ====== 5 Random Movie Posters (on each login/refresh) ======
    st.subheader("🎞 What's your Mood Today ? ")
    random_movies = movies.sample(min(5, len(movies)))
    cols = st.columns(5)
    for idx, row in enumerate(random_movies.itertuples()):
        title = row.title
        poster, rating, year = fetch_movie_info(title)
        with cols[idx % 5]:
            if poster:
                st.image(poster, width=180)
            else:
                st.image("https://via.placeholder.com/180x270?text=No+Image", width=180)
            st.markdown(f"**{title}**")
            st.caption(f"📅 {year} · ⭐ {rating}")

    st.markdown("---")

    if st.session_state.get("is_admin", False):
        admin_dashboard()
    else:
        # ====== Recommendation Section ======
        selected_movie = st.selectbox("Select a movie:", movies['title'].values, index=0)

        if st.button("Get Recommendations"):
            with st.spinner("🎬 Finding recommendations..."):
                results = recommend(selected_movie)
            log_activity(st.session_state.username, selected_movie)

            if not results:
                st.error("No recommendations found.")
            else:
                st.success("Here are your movie recommendations:")
                for row_i in range(2):
                    cols = st.columns(5)
                    for col_i in range(5):
                        idx = row_i * 5 + col_i
                        if idx < len(results):
                            title, m_id = results[idx]
                            with cols[col_i]:
                                poster, rating, year = fetch_movie_info(title)
                                if poster:
                                    st.image(poster, width=220)
                                else:
                                    st.image("https://via.placeholder.com/220x330?text=No+Image", width=220)
                                st.markdown(f"**{title}**")
                                st.markdown(f"📅 **Year:** {year}")
                                st.markdown(f"⭐ **IMDb Rating:** {rating}")
                                trailer_link = fetch_trailer_link(title)
                                st.markdown(
                                    f"""
                                    <div style='text-align:center; margin-top:5px;'>
                                        <a href="{trailer_link}" target="_blank">
                                            <button style="padding:6px 14px; background-color:#2196F3; color:white; border:none; border-radius:6px; cursor:pointer;">
                                                ▶️ Watch Trailer
                                            </button>
                                        </a>
                                    </div>
                                    """,
                                    unsafe_allow_html=True
                                )

# ====== CSS (Wallpaper + polish) ======
st.markdown("""
<style>
    /* Full-page cinematic wallpaper */
    .stApp {
        background: url('https://images.unsplash.com/photo-1524985069026-dd778a71c7b4?auto=format&fit=crop&w=1920&q=80') no-repeat center center fixed;
        background-size: cover;
    }

    /* Dimmed container look for readability */
    .stApp .block-container {
        background: rgba(0,0,0,0.55);
        padding: 2rem 2rem 3rem 2rem;
        border-radius: 16px;
        box-shadow: 0 10px 30px rgba(0,0,0,0.35);
    }

    /* Poster polish */
    .stImage img {
        border-radius: 12px;
        transition: transform 0.3s ease;
        box-shadow: 0 6px 12px rgba(0,0,0,0.35);
        margin-bottom: 8px;
    }
    .stImage img:hover {
        transform: scale(1.05);
        box-shadow: 0 10px 18px rgba(0,0,0,0.45);
    }

    /* Buttons */
    .stButton>button {
        background-color: #E50914 !important;
        color: white !important;
        font-weight: 600;
        padding: 10px 18px;
        border-radius: 10px;
        font-size: 16px;
        border: none;
        box-shadow: 0 6px 12px rgba(0,0,0,0.25);
        transition: transform 0.15s ease, box-shadow 0.2s ease;
    }
    .stButton>button:hover {
        transform: translateY(-1px);
        box-shadow: 0 10px 18px rgba(0,0,0,0.35);
        background-color: #F6121D !important;
    }

    /* Headings */
    h1, h2, h3, h4 {
        color: #FFD54A !important;
    }

    /* Sidebar transparency for aesthetics */
    [data-testid="stSidebar"] { 
        background: rgba(0,0,0,0.65) !important; 
    }
</style>
""", unsafe_allow_html=True)
