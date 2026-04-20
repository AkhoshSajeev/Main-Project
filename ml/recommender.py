from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def recommend_ideas(ideas, company_interest, top_n=5):
    if not ideas or not company_interest.strip():
        return []

    documents = [idea.description for idea in ideas] + [company_interest]

    vectorizer = TfidfVectorizer(stop_words='english')
    tfidf_matrix = vectorizer.fit_transform(documents)

    similarity_scores = cosine_similarity(
        tfidf_matrix[-1], tfidf_matrix[:-1]
    )[0]

    ranked_indices = similarity_scores.argsort()[::-1][:top_n]

    # Return (idea, score%)
    results = []
    for i in ranked_indices:
        score_percent = round(similarity_scores[i] * 100, 2)
        if score_percent > 0: 
         results.append((ideas[i], score_percent))

    return results
