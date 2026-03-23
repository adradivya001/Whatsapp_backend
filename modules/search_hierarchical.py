import asyncio
from typing import List, Dict, Any, Tuple

from supabase_client import async_supabase_rpc
from rag import async_generate_embedding

async def hierarchical_rag_query(user_question: str, match_threshold: float = 0.3, match_count: int = 4) -> Tuple[List[Dict[str, Any]], float]:
    """
    Performs a hierarchical search:
    1. Embeds the user question.
    2. Searches 'section_chunks' for matches (Hierarchical) -> Primary Source for Answer.
    3. Searches 'faq' table for matches (FAQ) -> Primary Source for YouTube Link.
    4. Merges and returns results.
    
    Returns:
        Tuple of (results_list, best_similarity_score)
    """
    print(f"Querying: {user_question}...")
    
    # 1. Embed user query
    query_vector = await async_generate_embedding(user_question)
    
    # 2. Parallel RAG Search
    # We run Document Search and FAQ Search at the same time to save latency
    params = {
        "query_embedding": query_vector,
        "match_threshold": match_threshold,
        "match_count": match_count
    }
    merged_results = []
    
    doc_task = async_supabase_rpc("hierarchical_search", params)
    
    faq_params = {
        "query_embedding": query_vector,
        "match_count": 1
    }
    faq_task = async_supabase_rpc("match_faq", faq_params)
    
    # Wait for both in parallel
    results = await asyncio.gather(doc_task, faq_task, return_exceptions=True)
    
    doc_results = results[0] if not isinstance(results[0], Exception) else []
    faq_results = results[1] if not isinstance(results[1], Exception) else []
    
    if isinstance(results[0], Exception):
        print(f"RAG search error (doc): {results[0]}")
    if isinstance(results[1], Exception):
        print(f"RAG search error (faq): {results[1]}")

    # Handle results
    if isinstance(doc_results, list):
        for item in doc_results:
            item["source_type"] = "DOCUMENT"
            merged_results.append(item)
            
    if isinstance(faq_results, list):
        for item in faq_results:
            # Only add if it has a YouTube link or if we have no other results
            if item.get("youtube_link") or not merged_results:
                item["source_type"] = "FAQ"
                if "infographic_url" not in item:
                    item["infographic_url"] = None 
                merged_results.append(item)
    
    # Calculate best similarity score for reward system
    best_similarity = max((r.get("similarity", 0) for r in merged_results), default=0.0)
    
    return merged_results, best_similarity

def format_hierarchical_context(results: List[Dict[str, Any]]) -> str:
    """
    Formats the raw results into a context string for the LLM.
    Prioritizes Document content for the answer.
    Appends YouTube link if found in FAQ results.
    """
    if not results:
        return "No relevant information found."

    doc_context = ""
    youtube_link_found = None

    for match in results:
        source_type = match.get("source_type", "UNKNOWN")
        
        if source_type == "FAQ":
            # Extract YouTube link if available
            link = match.get("youtube_link")
            if link:
                youtube_link_found = link
            
            # If we have no doc context yet, we might use the FAQ answer as fallback
            # But primarily we want the link.
            if not doc_context: 
                 doc_context += f"FAQ Answer: {match.get('answer', '')}\n"

        else:
            # Document source
            path = match.get("header_path", "Unknown Path")
            content = match.get("section_content", "")
            similarity = match.get("similarity", 0)
            
            doc_context += f"""
--- SOURCE: DOCUMENT (Relevance: {similarity:.2f}) ---
Path: {path}
Content: {content}
--------------------------------------------------
"""

    final_context = doc_context
    
    # ALWAYS append FAQ answer if found (it often contains specific pricing/locations)
    # Previously this was mutually exclusive, which hid the pricing info
    for match in results:
        if match.get("source_type") == "FAQ":
             faq_answer = match.get("answer", "")
             if faq_answer:
                 final_context += f"\n\n*** RELEVANT FAQ ***\nQuestion: {match.get('question', '')}\nAnswer: {faq_answer}\n"
    
    if youtube_link_found:
        final_context += f"\n\n*** RELEVANT VIDEO ***\nYouTube: {youtube_link_found}\n"
        
    return final_context

# --- TEST ---
if __name__ == "__main__":
    q = "How much does IVF cost?"
    results, best_sim = hierarchical_rag_query(q)
    context = format_hierarchical_context(results)
    
    with open("debug_output.txt", "w", encoding="utf-8") as f:
        f.write(context)
    print("Results written to debug_output.txt")
