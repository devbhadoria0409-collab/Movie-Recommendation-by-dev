import pandas as pd
import numpy as np
import ast
import pickle
import bz2
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# === Load Data ===
movies = pd.read_csv("tmdb_5000_movies.csv")
credits = pd.read_csv("tmdb_5000_credits.csv")

# === Merge on 'title' ===
movies = movies.merge(credits, on='title')

# === Keep relevant columns ===
movies = movies[['movie_id', 'title', 'overview', 'genres', 'keywords', 'cast', 'crew']]

# === Helper functions ===
def parse_names(obj):
    try:
        return [d['name'] for d in ast.literal_eval(obj)]
    except:
        return []

def get_director(obj):
    try:
        for d in ast.literal_eval(obj):
            if d['job'] == 'Director':
                return d['name']
        return ''
    except:
        return ''

# === Apply transformations ===
movies['genres'] = movies['genres'].apply(parse_names)
movies['keywords'] = movies['keywords'].apply(parse_names)
movies['cast'] = movies['cast'].apply(lambda x: parse_names(x)[:5])
movies['crew'] = movies['crew'].apply(get_director)

# === Combine into tags ===
movies['tags'] = (
    movies['overview'].fillna('') + ' ' +
    movies['genres'].apply(lambda x: ' '.join(x)) + ' ' +
    movies['keywords'].apply(lambda x: ' '.join(x)) + ' ' +
    movies['cast'].apply(lambda x: ' '.join(x)) + ' ' +
    movies['crew']
)

# === Lowercase all tags ===
movies['tags'] = movies['tags'].apply(lambda x: x.lower())

# === Vectorization using TF-IDF ===
tfidf = TfidfVectorizer(stop_words='english')
vector = tfidf.fit_transform(movies['tags'])

# === Compute cosine similarity ===
similarity = cosine_similarity(vector)

# === Save files ===
final_movies = movies[['movie_id', 'title']]
final_movies['tags'] = movies['tags']

# Save cleaned movie metadata
with open("movies.pkl", "wb") as f:
    pickle.dump(final_movies, f)

# Save similarity matrix (compressed)
with bz2.BZ2File("similarity.pkl.bz2", "wb") as f:
    pickle.dump(similarity, f)

print("✅ Saved: movies.pkl and similarity.pkl.bz2")
